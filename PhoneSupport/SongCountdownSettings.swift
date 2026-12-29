// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Combine
import MusicKit
import SwiftUI
import UIKit

/// Music access alone never opts someone in. Only the chosen mode survives launch.
@MainActor
final class SongCountdownSettings: ObservableObject {
    static let shared = SongCountdownSettings()
    private static let modeKey = "songCountdownMode"
    @Published private(set) var mode: SongMode = .off
    @Published private(set) var authorization: MusicAuthorization.Status = .notDetermined
    @Published private(set) var requesting = false
    var publish: ((SongMode) -> Void)?

    private let clock = ElapsedClock()
    private let signal = QueueSignal()
    private var changes: AnyCancellable?

    private init() {
#if !targetEnvironment(simulator)
        if let raw = UserDefaults.standard.string(forKey: Self.modeKey),
           let saved = SongMode(rawValue: raw), saved != .off {
            mode = saved
            refreshAuthorization()
        }
#endif
    }

    func refreshAuthorization() {
#if !targetEnvironment(simulator)
        let current = MusicAuthorization.currentStatus
        if authorization != current { authorization = current }
        if current != .authorized { apply(.off) }
#endif
    }

    private func apply(_ choice: SongMode) {
        guard mode != choice else { return }
        if choice == .off {
            changes = nil
            signal.mark()
            UserDefaults.standard.removeObject(forKey: Self.modeKey)
        } else {
            guard authorization == .authorized else { return }
            UserDefaults.standard.set(choice.rawValue, forKey: Self.modeKey)
        }
        mode = choice
        publish?(choice)
    }

    fileprivate func setEnabled(_ enabled: Bool) {
        guard enabled else {
            requesting = false
            apply(.off)
            return
        }
#if !targetEnvironment(simulator)
        guard !requesting, mode == .off, UIApplication.shared.applicationState == .active else { return }
        refreshAuthorization()
        if authorization == .authorized {
            apply(.onDemand)
        } else if authorization == .notDetermined {
            requesting = true
            Task {
                let decision = await MusicAuthorization.request()
                guard requesting else { return }
                requesting = false
                refreshAuthorization()
                if decision == .authorized { apply(.onDemand) }
            }
        }
#endif
    }

    fileprivate func select(_ choice: SongMode) {
        refreshAuthorization()
        guard mode != .off else { return }
        apply(choice)
    }

    private var stage: Stage {
        switch UIApplication.shared.applicationState {
        case .active: .active
        case .background: .background
        default: .inactive
        }
    }

    func read(_ request: Request) -> Sample {
        let phase = stage
        var sampledAt = clock.now
        var result: (Status, Timing?) = (.denied, nil)
#if !targetEnvironment(simulator)
        if mode != .off { refreshAuthorization() }
        if mode != .off {
            result = phase == .inactive ? (.unknown, nil) : readMusic(sampledAt: &sampledAt)
            refreshAuthorization()
            if mode == .off { result = (.denied, nil) }
            else if phase != stage { result = (.unknown, nil) }
        }
#endif
        return Sample(request: request, stage: phase, source: .music, sampledAt: sampledAt,
                      status: result.0, timing: result.1)
    }

#if !targetEnvironment(simulator)
    private func readMusic(sampledAt: inout Double) -> (Status, Timing?) {
        // Subscribe only on a live request. Queue changes invalidate a read even
        // when two successive songs have the same duration.
        let player = SystemMusicPlayer.shared
        if changes == nil {
            changes = player.queue.objectWillChange.sink { @Sendable [signal] _ in signal.mark() }
        }
        guard !signal.consume() else { return (.changed, nil) }
        let result = PhoneRead.music(song: { song(player) }, now: { clock.now },
                                     position: { player.playbackTime }, sampledAt: &sampledAt)
        guard !signal.consume() else { return (.changed, nil) }
        return result ?? (player.state.playbackStatus == .paused ? .paused : .unknown, nil)
    }

    private func song(_ player: SystemMusicPlayer) -> PhoneRead.Song? {
        guard player.state.playbackStatus == .playing, player.state.playbackRate == 1,
              let entry = player.queue.currentEntry, !entry.isTransient,
              case let .song(song)? = entry.item, let duration = song.duration,
              (entry.startTime ?? 0) == 0, (entry.endTime ?? duration) == duration else { return nil }
        return (entry.id, duration)
    }
#endif
}

struct SongCountdownLink: View {
    @ObservedObject private var settings = SongCountdownSettings.shared

    var body: some View {
        NavigationLink {
            SongCountdownView(settings: settings)
        } label: {
            Label {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Song countdown")
                    Text(summary).font(.subheadline).foregroundStyle(.secondary)
                }
            } icon: {
                Image(systemName: "music.note.list")
            }
        }
        .accessibilityIdentifier("song-countdown-settings")
    }

    private var summary: String {
        switch settings.mode {
        case .off: settings.authorization == .denied || settings.authorization == .restricted
            ? "Off · Music access unavailable" : "Off"
        case .onDemand: "On demand"
        case .continuous: "Continuous"
        }
    }
}

private struct SongCountdownView: View {
    @ObservedObject var settings: SongCountdownSettings

    var body: some View {
        Form {
            Section {
                Toggle("Show on Watch", isOn: Binding(
                    get: { settings.mode != .off || settings.requesting },
                    set: { settings.setEnabled($0) }))
                    .accessibilityIdentifier("song-countdown-enabled")
                    .disabled(!canEnable || settings.requesting)
                if settings.requesting {
                    ProgressView("Waiting for Apple Music access…")
                }
#if targetEnvironment(simulator)
                Text("Song timing requires a paired iPhone and Apple Watch.")
#else
                if settings.authorization == .denied {
                    Text("Song countdown is off. Allow Apple Music access in Settings, then turn it on here.")
                    if let url = URL(string: UIApplication.openSettingsURLString) {
                        Link("Open Settings", destination: url)
                    }
                } else if settings.authorization == .restricted {
                    Text("Song countdown is off. This iPhone restricts Apple Music access.")
                }
#endif
            } footer: {
                Text("Estimate time left in a song playing in the Music app on this iPhone. Other players aren’t supported. The estimate disappears if timing updates stop.")
            }

            Section {
                Picker("When to show the estimate", selection: Binding(
                    get: { settings.mode == .off ? .onDemand : settings.mode },
                    set: { settings.select($0) })) {
                    Text("On demand").tag(SongMode.onDemand)
                    Text("Continuous").tag(SongMode.continuous)
                }
                .pickerStyle(.inline)
                .accessibilityIdentifier("song-countdown-mode")
                .disabled(settings.mode == .off)
            } footer: {
                Text("On demand shows the estimate for up to 15 seconds when you open, wake or return to the dial. Continuous updates while the dial is bright and active. It may use more battery.")
            }
            Section("Privacy") {
                Text("When enabled, this iPhone shares playback timing and status with your Watch on request, even in the background. Turn off Show on Watch to stop sharing.")
            }
        }
        .navigationTitle("Song countdown")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { settings.refreshAuthorization() }
    }

    private var canEnable: Bool {
#if targetEnvironment(simulator)
        false
#else
        settings.authorization == .authorized || settings.authorization == .notDetermined
#endif
    }
}
