// SPDX-License-Identifier: MPL-2.0

import AVFAudio
import Combine
import MusicKit
import SwiftUI

struct Volume {
    let readAt: Double
    let level: Float
    let route: String

    /// Coarse port classes only. Never inspect route names or unique IDs.
    static func currentRoute(_ session: AVAudioSession) -> String {
        let outputs = session.currentRoute.outputs
        guard outputs.count == 1, let port = outputs.first else {
            return outputs.isEmpty ? "unknown" : "multiple"
        }
        switch port.portType {
        case .airPlay: return "AirPlay"
        case .usbAudio: return "USB"
        case .builtInSpeaker: return "speaker"
        case .builtInReceiver: return "receiver"
        case .headphones: return "headphones"
        case .bluetoothA2DP, .bluetoothHFP, .bluetoothLE: return "Bluetooth"
        default: return "other"
        }
    }
}

@MainActor @Observable
final class Phone {
    var fixture = Fixture(start: 0)
    var observeVolume = ProcessInfo.processInfo.arguments.contains("--observe-volume")
    var volume: Volume?
    private(set) var answers = 0
    private(set) var source = Source.silent
    private(set) var requesting = false
    private var queueChanged = false
    @ObservationIgnored private var changes: AnyCancellable?

    func useFixture(on bridge: Bridge) {
        changes = nil
        source = .silent
        fixture.set(.playing, at: bridge.clock.now, position: 0)
        bridge.record(Event(kind: "source", source: source))
    }

    func optIn(on bridge: Bridge) async {
        guard !requesting, bridge.stage == .active else { return }
        requesting = true
        source = .music
        defer { requesting = false }
        let permission = await MusicAuthorization.request()
        guard permission == .authorized else {
            bridge.record(Event(kind: "source", source: .music, status: .denied))
            return
        }
        // Invalidate on any queue notification without retaining an entry or reading its ID.
        queueChanged = true
        changes = SystemMusicPlayer.shared.queue.objectWillChange.sink { [weak self] _ in
            Task { @MainActor in self?.queueChanged = true }
        }
        bridge.record(Event(kind: "source", source: .music))
    }

    private func readMusic() -> (Status, Timing?) {
        guard !requesting, changes != nil, MusicAuthorization.currentStatus == .authorized else {
            return (.denied, nil)
        }
        guard !queueChanged else {
            queueChanged = false
            return (.changed, nil)
        }
        let player = SystemMusicPlayer.shared
        guard player.state.playbackStatus == .playing else {
            return (player.state.playbackStatus == .paused ? .paused : .unknown, nil)
        }
        guard let entry = player.queue.currentEntry, !entry.isTransient,
              case let .song(song)? = entry.item, let duration = song.duration,
              (entry.startTime ?? 0) == 0, (entry.endTime ?? duration) == duration else {
            return (.unknown, nil)
        }
        let timing = Timing(duration: duration, position: player.playbackTime,
                            rate: Double(player.state.playbackRate))
        return timing.valid ? (.playing, timing) : (.unknown, nil)
    }

    func read(_ request: Request, on bridge: Bridge) -> Sample {
        let now = bridge.clock.now
        let (status, timing) = source == .music ? readMusic() : fixture.read(at: now)
        answers += 1
        return Sample(request: request, stage: bridge.stage, source: source,
                      sampledAt: now, status: status, timing: timing)
    }

    func observe(on bridge: Bridge) async {
        volume = nil
        guard observeVolume, bridge.stage == .active else { return }
        let session = AVAudioSession.sharedInstance()
        while observeVolume, bridge.stage == .active, !Task.isCancelled {
            let now = bridge.clock.now
            let route = Volume.currentRoute(session)
            let level = session.outputVolume
            if (0...1).contains(level), route == Volume.currentRoute(session) {
                volume = Volume(readAt: now, level: level, route: route)
                bridge.record(Event(kind: "volume", age: bridge.clock.now - now,
                                    route: route, level: level))
            } else {
                volume = nil
                bridge.record(Event(kind: "volumeUnavailable"))
            }
            do { try await Task.sleep(for: .seconds(1)) }
            catch { return }
        }
    }
}

struct PhoneScreen: View {
    let bridge: Bridge

    var body: some View {
        @Bindable var phone = bridge.phone
        NavigationStack {
            Form {
                Section("Watch link") {
                    LabeledContent("Session", value: bridge.link)
                    LabeledContent("Requests answered", value: String(phone.answers))
                    if !bridge.logging { Text("Local log stopped").foregroundStyle(.red) }
                }
                Section("Silent stopwatch") {
                    Button("New 45 s test") { phone.useFixture(on: bridge) }
                    if phone.source == .silent {
                        TimelineView(.periodic(from: .now, by: 1)) { _ in
                            let remaining = phone.fixture.duration - phone.fixture.position(at: bridge.clock.now)
                            LabeledContent(phone.fixture.mode.rawValue.capitalized,
                                           value: "\(Int(ceil(remaining))) s left")
                                .monospacedDigit()
                        }
                        Button("Seek to final 12 s") {
                            phone.fixture.set(.playing, at: bridge.clock.now, position: 33)
                        }
                        Button(phone.fixture.mode == .playing ? "Pause" : "Resume") {
                            phone.fixture.set(phone.fixture.mode == .playing ? .paused : .playing,
                                              at: bridge.clock.now)
                        }
                        Button("Simulate unknown player") {
                            phone.fixture.set(.unknown, at: bridge.clock.now)
                        }
                    }
                }
                .disabled(phone.requesting)
                Section {
                    Toggle("Observe phone volume", isOn: $phone.observeVolume)
                    if let sample = phone.volume, phone.observeVolume, bridge.stage == .active {
                        TimelineView(.periodic(from: .now, by: 0.5)) { _ in
                            let age = bridge.clock.now - sample.readAt
                            let label = String(format: "%.3f · %.1f s ago", sample.level, age)
                            LabeledContent(sample.route, value: age < 2 ? label : "Stale")
                                .monospacedDigit()
                        }
                    }
                } footer: {
                    Text("Foreground only. Logs phone readings locally. This cannot verify the level at the speaker.")
                }
                Section {
                    #if targetEnvironment(simulator)
                    Text("Music is disabled in Simulator.")
                    #else
                    if phone.source == .music {
                        Text(phone.requesting ? "Requesting permission…" :
                            MusicAuthorization.currentStatus == .authorized ?
                            "Reading Apple Music timing" : "Music access unavailable")
                    } else {
                        Button("Allow Apple Music timing") {
                            Task { await phone.optIn(on: bridge) }
                        }
                    }
                    #endif
                } footer: {
                    Text("Optional. Sends song timing to this Watch until you start a new silent test or quit. No playback commands.")
                }
            }
            .navigationTitle("Song Bridge")
            .task(id: "\(bridge.stage.rawValue)-\(phone.observeVolume)") {
                await phone.observe(on: bridge)
            }
        }
    }
}
