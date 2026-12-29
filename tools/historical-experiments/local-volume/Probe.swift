// SPDX-License-Identifier: MPL-2.0
import SwiftUI
import WatchKit
import AVFoundation
import MediaPlayer
import OSLog

final class Journal {
    static let shared = Journal()
    private let start = ProcessInfo.processInfo.systemUptime
    private let log = Logger(subsystem: "com.qayshp.WatchLocalVolumeProbe", category: "probe")
    private let file: URL
    init() {
        file = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("probe.jsonl")
    }
    func record(_ event: String, _ fields: [String: Any] = [:]) {
        var row = fields
        row["event"] = event
        row["timestamp"] = ISO8601DateFormatter().string(from: Date())
        row["uptime"] = ProcessInfo.processInfo.systemUptime
        row["elapsed"] = ProcessInfo.processInfo.systemUptime - start
        guard var data = try? JSONSerialization.data(withJSONObject: row, options: [.sortedKeys]) else { return }
        log.info("\(String(decoding: data, as: UTF8.self), privacy: .public)")
        data.append(10)
        if !FileManager.default.fileExists(atPath: file.path) { FileManager.default.createFile(atPath: file.path, contents: nil) }
        if let handle = try? FileHandle(forWritingTo: file) {
            defer { try? handle.close() }
            try? handle.seekToEnd()
            try? handle.write(contentsOf: data)
        }
    }
}

@MainActor final class AudioProbe: ObservableObject {
    @Published var status = "Ready"
    @Published var outputVolume: Float = 0
    @Published var playing = false
    private let session = AVAudioSession.sharedInstance()
    private var player: AVAudioPlayer?
    private var observation: NSKeyValueObservation?
    private var timer: Timer?
    private var started = false
    private var notifications: [NSObjectProtocol] = []

    func start() {
        guard !started else { return }
        started = true
        outputVolume = session.outputVolume
        observation = session.observe(\.outputVolume, options: [.initial, .new]) { _, value in
            let volume = value.newValue ?? -1
            Task { @MainActor [weak self] in
                self?.outputVolume = volume
                Journal.shared.record("output_volume_observed", ["volume": volume])
            }
        }
        for name in [AVAudioSession.routeChangeNotification, AVAudioSession.interruptionNotification] {
            notifications.append(NotificationCenter.default.addObserver(forName: name, object: session, queue: .main) { note in
                Journal.shared.record("audio_notification", ["name": note.name.rawValue, "details": String(describing: note.userInfo)])
            })
        }
        do {
            try session.setCategory(.playback, mode: .default, policy: .longFormAudio, options: [])
            player = try AVAudioPlayer(contentsOf: Bundle.main.url(forResource: "tone", withExtension: "wav")!)
            player?.numberOfLoops = -1
            player?.prepareToPlay()
            status = "Activating…"
            Journal.shared.record("activation_requested", ["policy": "longFormAudio", "category": "playback"])
            session.activate(options: []) { activated, error in
                Task { @MainActor [weak self] in
                    guard let self else { return }
                    Journal.shared.record("activation_result", ["activated": activated, "error": error.map(String.init(describing:)) ?? "none"])
                    guard activated, error == nil else { self.status = "Activation failed"; return }
                    self.playing = self.player?.play() == true
                    self.status = self.playing ? "Playing tone" : "Play failed"
                    MPNowPlayingInfoCenter.default().nowPlayingInfo = [
                        MPMediaItemPropertyTitle: "Watch local tone",
                        MPMediaItemPropertyArtist: "Isolated diagnostic fixture",
                        MPNowPlayingInfoPropertyPlaybackRate: self.playing ? 1.0 : 0.0,
                        MPNowPlayingInfoPropertyIsLiveStream: true
                    ]
                    MPRemoteCommandCenter.shared().pauseCommand.addTarget { _ in
                        Task { @MainActor in self.stop() }
                        return .success
                    }
                    self.snapshot("play_result")
                    self.timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in
                        Task { @MainActor in self.snapshot("heartbeat") }
                    }
                }
            }
        } catch {
            status = "Setup failed"
            Journal.shared.record("setup_error", ["error": String(describing: error)])
        }
    }

    func snapshot(_ event: String) {
        outputVolume = session.outputVolume
        Journal.shared.record(event, [
            "outputVolume": outputVolume,
            "playing": player?.isPlaying ?? false,
            "playerTime": player?.currentTime ?? -1,
            "playerGain": player?.volume ?? -1,
            "route": session.currentRoute.outputs.map { "\($0.portType.rawValue):\($0.portName)" }.joined(separator: ",")
        ])
    }

    func stop() {
        player?.stop()
        playing = false
        status = "Stopped"
        timer?.invalidate()
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
        try? session.setActive(false)
        snapshot("stopped")
    }
}

struct LocalVolume: WKInterfaceObjectRepresentable {
    let active: Bool
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeWKInterfaceObject(context: Context) -> WKInterfaceVolumeControl {
        Journal.shared.record("volume_created", ["origin": "local"])
        return WKInterfaceVolumeControl(origin: .local)
    }
    func updateWKInterfaceObject(_ control: WKInterfaceVolumeControl, context: Context) {
        guard context.coordinator.focused != active else { return }
        context.coordinator.focused = active
        DispatchQueue.main.async {
            if active { control.focus() } else { control.resignFocus() }
            Journal.shared.record("volume_focus_returned", ["focused": active])
        }
    }
    static func dismantleWKInterfaceObject(_ control: WKInterfaceVolumeControl, coordinator: Coordinator) {
        control.resignFocus()
        Journal.shared.record("volume_removed")
    }
    final class Coordinator { var focused = false }
}

@main struct WatchLocalVolumeProbe: App {
    @StateObject private var probe = AudioProbe()
    @State private var page = 0
    @Environment(\.scenePhase) private var phase
    var body: some Scene {
        WindowGroup {
            TabView(selection: $page) {
                VStack(spacing: 5) {
                    Text("Local audio probe").font(.caption2)
                    LocalVolume(active: page == 0 && phase == .active).frame(width: 80, height: 52)
                    Text(String(format: "Volume %.2f", probe.outputVolume)).font(.caption.monospacedDigit())
                    Text(probe.status).font(.caption2)
                    Button("Stop tone") { probe.stop() }.font(.caption)
                }.tag(0)
                NowPlayingView().tag(1)
            }
            .tabViewStyle(.page)
            .onAppear { probe.start() }
            .onChange(of: phase) { _, new in Journal.shared.record("scene", ["phase": String(describing: new)]) }
            .onChange(of: page) { _, new in Journal.shared.record("page", ["page": new]) }
        }
    }
}
