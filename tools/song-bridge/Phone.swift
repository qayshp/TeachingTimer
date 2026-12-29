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
    var clock = PhoneSource()
    var observeVolume = ProcessInfo.processInfo.arguments.contains("--observe-volume")
    var volume: Volume?
    private(set) var answers = 0
    var source: Source { clock.selected }
    private(set) var access = MusicAccess.off
    private let signal = QueueSignal()
    @ObservationIgnored private var changes: AnyCancellable?

    func useFixture(on bridge: Bridge) {
        changes = nil
        access = .off
        clock.restart(at: bridge.clock.now)
        bridge.record(Event(kind: "source", source: source))
    }

    func optIn(on bridge: Bridge) async {
        guard access.begin(in: bridge.stage) else { return }
        clock.optIn()
        let permission = await MusicAuthorization.request()
        access.resolve(granted: permission == .authorized)
        prepareMusic(on: bridge)
    }

    func foreground(on bridge: Bridge) {
        clock.foreground(at: bridge.clock.now)
        if source == .music { prepareMusic(on: bridge) }
    }

    private func prepareMusic(on bridge: Bridge) {
        guard bridge.stage == .active else { return }
        guard access.permits(.active, authorized: MusicAuthorization.currentStatus == .authorized) else {
            if access == .denied {
                changes = nil
                bridge.record(Event(kind: "source", source: .music, status: .denied))
            }
            return
        }
        signal.mark()
        changes = SystemMusicPlayer.shared.queue.objectWillChange.sink { @Sendable [signal] _ in signal.mark() }
        bridge.record(Event(kind: "source", source: .music))
    }

    private func songDuration(_ player: SystemMusicPlayer) -> Double? {
        guard player.state.playbackStatus == .playing, player.state.playbackRate == 1,
              let entry = player.queue.currentEntry, !entry.isTransient,
              case let .song(song)? = entry.item, let duration = song.duration,
              (entry.startTime ?? 0) == 0, (entry.endTime ?? duration) == duration else { return nil }
        return duration
    }

    private func readMusic(in stage: Stage) -> (Status, Timing?) {
        guard access.permits(stage, authorized: MusicAuthorization.currentStatus == .authorized),
              changes != nil else {
            if access == .denied { changes = nil }
            return (access == .denied ? .denied : .unknown, nil)
        }
        guard !signal.consume() else { return (.changed, nil) }
        let player = SystemMusicPlayer.shared
        guard let duration = songDuration(player) else {
            return (player.state.playbackStatus == .paused ? .paused : .unknown, nil)
        }
        let timing = Timing(duration: duration, position: player.playbackTime,
                            rate: Double(player.state.playbackRate))
        guard songDuration(player) == duration, !signal.consume() else { return (.changed, nil) }
        guard access.permits(stage, authorized: MusicAuthorization.currentStatus == .authorized) else {
            changes = nil
            return (.denied, nil)
        }
        return timing.valid ? (.playing, timing) : (.unknown, nil)
    }

    func read(_ request: Request, on bridge: Bridge) -> Sample {
        let now = bridge.clock.now
        let (status, timing) = clock.read(at: now) { readMusic(in: bridge.stage) }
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
                            let remaining = phone.clock.fixture.duration - phone.clock.fixture.position(at: bridge.clock.now)
                            LabeledContent(phone.clock.fixture.mode.rawValue.capitalized,
                                           value: "\(Int(ceil(remaining))) s left")
                                .monospacedDigit()
                        }
                        Button("Seek to final 12 s") {
                            phone.clock.fixture.set(.playing, at: bridge.clock.now, position: 33)
                        }
                        Button(phone.clock.fixture.mode == .playing ? "Pause" : "Resume") {
                            phone.clock.fixture.set(phone.clock.fixture.mode == .playing ? .paused : .playing,
                                              at: bridge.clock.now)
                        }
                        Button("Simulate unknown player") {
                            phone.clock.fixture.set(.unknown, at: bridge.clock.now)
                        }
                    }
                }
                .disabled(phone.access == .requesting)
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
                        switch phone.access {
                        case .ready: Text("Apple Music timing enabled")
                        case .denied: Text("Music unavailable. Check permission in Settings.")
                        default: Text("Waiting for permission or foreground…")
                        }
                    } else {
                        Button("Allow Apple Music timing") {
                            Task { await phone.optIn(on: bridge) }
                        }
                    }
                    #endif
                } footer: {
                    Text("Optional. Shares Apple Music timing with the Watch until a new silent test or quit. An estimate may be wrong if another player takes over.")
                }
            }
            .navigationTitle("Song Bridge")
            .task(id: "\(bridge.stage.rawValue)-\(phone.observeVolume)") {
                await phone.observe(on: bridge)
            }
        }
    }
}

#if targetEnvironment(simulator)
/// No WCSession or player access. The same phone stopwatch and Watch model run in one process.
struct PhoneChecks: View {
    private enum Fault: String, CaseIterable {
        case freeze, wake
        var title: String { self == .freeze ? "Frozen position" : "Delayed wake" }
    }

    private static let arguments = ProcessInfo.processInfo.arguments
    private static let automatic = Fault.allCases.first { arguments.contains("--check-" + $0.rawValue) }
    static let enabled = automatic != nil || arguments.contains("--phone-checks")
    @Environment(\.scenePhase) private var phase
    @State private var test = automatic
    @State private var message = "Choose a check."
    @State private var detail = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Local phone checks").font(.headline)
                Text(message).font(.title3.bold())
                Text(detail).foregroundStyle(.secondary)
                ForEach(Fault.allCases, id: \.self) { fault in
                    Button(fault.title) { test = fault }
                        .buttonStyle(.bordered)
                        .disabled(test != nil)
                }
                Text("Silent simulation only. No Watch, player or actual device lock.")
                    .font(.footnote)
            }
            .padding()
        }
        .task(id: test) {
            guard let test else { return }
            do { try await run(test) }
            catch { message = "Interrupted" }
            self.test = nil
        }
        .onChange(of: phase) { _, next in
            if next == .background { test = nil }
        }
    }

    private func run(_ fault: Fault) async throws {
        let clock = ElapsedClock()
        var phone = PhoneSource()
        var watch = SongClock()
        var previous: Timing?
        var trace: [String] = []
        let cold = phone.read(at: clock.now) { (.denied, nil) }
        guard cold.0 == .unknown && cold.1 == nil else { message = "Cold launch failed"; return }
        phone.foreground(at: clock.now)
        message = fault.title
        detail = "Starting…"
        for index in 0...4 {
            if index > 0 { try await Task.sleep(for: .seconds(1)) }
            guard let request = watch.begin(at: clock.now) else { message = "Request failed"; return }
            if index == 2, fault == .wake {
                // Delay before sampling. A fresh reading can still arrive beyond the request deadline.
                try await Task.sleep(for: .milliseconds(900))
                watch.expire(at: clock.now)
                detail = "Waiting for late sample"
                try await Task.sleep(for: .milliseconds(1100))
            }
            let now = clock.now
            let (status, timing) = phone.read(at: now) { (.denied, nil) }
            let sample = Sample(request: request, stage: .active, source: .silent, sampledAt: now,
                                status: status, timing: fault == .freeze && index == 2 ? previous : timing)
            previous = timing
            watch.receive(sample, for: request, at: clock.now)
            let visible = watch.estimate(at: clock.now) != nil
            let event = visible ? "visible" : watch.reason.rawValue
            trace.append(event)
            detail = visible ? "Estimate shown" : "Hidden · " + event
            FileHandle.standardOutput.write(Data("PhoneCheck \(fault.rawValue) \(index) \(event)\n".utf8))
        }
        let expected = fault == .freeze ? ["waiting", "visible", "changed", "changed", "visible"] :
            ["waiting", "visible", "timeout", "waiting", "visible"]
        let pass = trace == expected
        message = fault.title + (pass ? " passed" : " failed")
        detail = pass ? "Hidden during the fault. Restored after two fresh readings." : trace.joined(separator: " · ")
        FileHandle.standardOutput.write(Data("PhoneCheck \(message)\n".utf8))
    }
}
#endif
