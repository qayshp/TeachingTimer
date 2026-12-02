// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import AVFoundation
import MediaPlayer
import OSLog
import SwiftUI

private let trackTitle = "Silent Watch PCM"

@MainActor
private final class AudioProbe: NSObject, ObservableObject, AVAudioPlayerDelegate {
    @Published private(set) var status = "Preparing silent audio"
    @Published private(set) var position: TimeInterval = 0
    @Published private(set) var playing = false
    @Published private(set) var publishCount = 0

    private let session = AVAudioSession.sharedInstance()
    private let runID = UUID().uuidString
    private let journal = URL.documentsDirectory.appendingPathComponent("WatchAudioProbe.jsonl")
    private let logger = Logger(subsystem: "net.qays.TeachingTimer.WatchAudioProbe", category: "AudioProbe")
    private let timestampFormatter = ISO8601DateFormatter()
    private var player: AVAudioPlayer?
    private var heartbeat: Timer?
    private var deadline: TimeInterval?
    private var activationPending = false
    private var wantsPlayback = false

    private var playbackLimit: TimeInterval {
        let args = ProcessInfo.processInfo.arguments
        guard let index = args.firstIndex(of: "--playback-limit-seconds"),
              args.indices.contains(index + 1),
              let seconds = Double(args[index + 1]), seconds.isFinite else { return 180 }
        return min(180, max(1, seconds))
    }

    func setUp() {
        guard player == nil else { return }
        do {
            guard let url = Bundle.main.url(forResource: "silence", withExtension: "wav") else {
                record("missing_audio")
                return
            }
            try session.setCategory(.playback, mode: .default, policy: .longFormAudio, options: [])
            let audio = try AVAudioPlayer(contentsOf: url)
            audio.delegate = self
            audio.numberOfLoops = 0
            player = audio
            configureRemoteCommands()
            record("ready")
            if ProcessInfo.processInfo.arguments.contains("--autoplay") {
                play("launch_play")
            }
        } catch {
            record("setup_error", ["error": error.localizedDescription])
        }
    }

    func play(_ source: String = "ui_play") {
        guard player != nil else { return }
        wantsPlayback = true
        guard !activationPending else { return }
        activationPending = true
        record("activation_requested", ["source": source])
        session.activate(options: []) { [weak self] activated, error in
            let detail = error?.localizedDescription
            Task { @MainActor in
                guard let self else { return }
                self.activationPending = false
                self.record("activation_result", ["activated": activated, "error": detail ?? "none"])
                guard activated, detail == nil, let player = self.player else { return }
                guard self.wantsPlayback else {
                    self.deactivate()
                    return
                }
                if player.currentTime >= player.duration {
                    player.currentTime = 0
                }
                // A physical Watch can reject preparation before the audio route activates.
                let prepared = player.prepareToPlay()
                self.record("prepare_after_activation", ["prepared": prepared])
                guard player.play() else {
                    self.record("play_failed_returned_false", ["prepared": prepared])
                    self.deactivate()
                    return
                }
                self.deadline = ProcessInfo.processInfo.systemUptime + self.playbackLimit
                self.heartbeat?.invalidate()
                self.heartbeat = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
                    Task { @MainActor in self?.samplePlayback() }
                }
                self.publishTransition(source)
            }
        }
    }

    func pause(_ source: String = "ui_pause") {
        wantsPlayback = false
        player?.pause()
        stopSampling()
        publishTransition(source)
    }

    func stop(_ source: String = "ui_stop") {
        wantsPlayback = false
        player?.stop()
        player?.currentTime = 0
        stopSampling()
        publishTransition(source)
        deactivate()
    }

    private func stopSampling() {
        deadline = nil
        heartbeat?.invalidate()
        heartbeat = nil
    }

    private func deactivate() {
        do {
            try session.setActive(false, options: .notifyOthersOnDeactivation)
        } catch {
            record("deactivation_error", ["error": error.localizedDescription])
        }
    }

    private func samplePlayback() {
        if let deadline, ProcessInfo.processInfo.systemUptime >= deadline {
            pause("playback_limit_reached")
            deactivate()
        } else {
            // Diagnostics only. Continual metadata publication would mask a stale native ring.
            record("heartbeat")
        }
    }

    private func publishTransition(_ event: String) {
        guard let player else { return }
        publishCount += 1
        MPNowPlayingInfoCenter.default().nowPlayingInfo = [
            MPMediaItemPropertyTitle: trackTitle,
            MPMediaItemPropertyArtist: "Local Watch fixture",
            MPMediaItemPropertyAlbumTitle: "Transition metadata only",
            MPMediaItemPropertyPlaybackDuration: player.duration,
            MPNowPlayingInfoPropertyElapsedPlaybackTime: player.currentTime,
            MPNowPlayingInfoPropertyPlaybackRate: player.isPlaying ? 1.0 : 0.0,
            MPNowPlayingInfoPropertyDefaultPlaybackRate: 1.0,
            MPNowPlayingInfoPropertyIsLiveStream: false,
            MPMediaItemPropertyMediaType: MPNowPlayingInfoMediaType.audio.rawValue,
            MPNowPlayingInfoPropertyExternalContentIdentifier: "watch-local-silent-pcm-180"
        ]
        record(event)
    }

    private func configureRemoteCommands() {
        let center = MPRemoteCommandCenter.shared()
        let actions: [(MPRemoteCommand, @MainActor @Sendable (AudioProbe) -> Void)] = [
            (center.playCommand, { $0.play("remote_play") }),
            (center.pauseCommand, { $0.pause("remote_pause") }),
            (center.stopCommand, { $0.stop("remote_stop") }),
            (center.togglePlayPauseCommand, {
                if $0.playing { $0.pause("remote_toggle_pause") }
                else { $0.play("remote_toggle_play") }
            })
        ]
        for (command, action) in actions {
            command.isEnabled = true
            command.addTarget { [weak self] _ in
                Task { @MainActor in
                    if let self { action(self) }
                }
                return .success
            }
        }
        center.changePlaybackPositionCommand.isEnabled = true
        center.changePlaybackPositionCommand.addTarget { [weak self] event in
            guard let event = event as? MPChangePlaybackPositionCommandEvent,
                  event.positionTime.isFinite else { return .commandFailed }
            let target = event.positionTime
            Task { @MainActor in self?.seek(to: target) }
            return .success
        }
    }

    private func seek(to target: TimeInterval) {
        guard let player else { return }
        player.currentTime = min(player.duration, max(0, target))
        publishTransition("remote_seek")
    }

    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor [weak self] in
            guard let self else { return }
            self.wantsPlayback = false
            self.stopSampling()
            self.publishTransition(flag ? "player_finished" : "player_failed")
            self.deactivate()
        }
    }

    nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: Error?) {
        let detail = error?.localizedDescription ?? "unknown"
        Task { @MainActor [weak self] in
            self?.stop("decode_error")
            self?.record("decode_error_detail", ["error": detail])
        }
    }

    func sceneChanged(_ phase: ScenePhase) {
        record("scene", ["phase": String(describing: phase)])
    }

    private func record(_ event: String, _ extra: [String: Any] = [:]) {
        position = player?.currentTime ?? 0
        playing = player?.isPlaying ?? false
        if event != "heartbeat" && event != "scene" { status = event }
        let now = Date()
        var row: [String: Any] = [
            "timestamp": timestampFormatter.string(from: now),
            "timestampUnix": now.timeIntervalSince1970,
            "uptime": ProcessInfo.processInfo.systemUptime,
            "runID": runID,
            "event": event,
            "playing": playing,
            "playerCurrentTime": position,
            "metadataPublishCount": publishCount,
            "route": session.currentRoute.outputs.map { $0.portType.rawValue }
        ]
        row.merge(extra) { _, replacement in replacement }
        do {
            var data = try JSONSerialization.data(withJSONObject: row, options: [.sortedKeys])
            data.append(10)
            if !FileManager.default.fileExists(atPath: journal.path) {
                try data.write(to: journal)
            } else {
                let file = try FileHandle(forWritingTo: journal)
                defer { try? file.close() }
                try file.seekToEnd()
                try file.write(contentsOf: data)
            }
        } catch {
            logger.error("Journal write failed: \(error.localizedDescription)")
        }
    }
}

@main
private struct WatchAudioProbeApp: App {
    @StateObject private var audio = AudioProbe()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            ScrollView {
                VStack(spacing: 8) {
                    Text("Silent Watch audio").font(.headline)
                    Text("\(audio.position, specifier: "%.1f") / 180s")
                        .font(.caption.monospacedDigit())
                    Button(audio.playing ? "Pause" : "Play") {
                        if audio.playing { audio.pause() } else { audio.play() }
                    }
                    Button("Stop") { audio.stop() }
                    Text("Publishes: \(audio.publishCount)").font(.caption2)
                    Text(audio.status).font(.caption2)
                }
            }
            .onAppear { audio.setUp() }
            .onChange(of: phase) { _, value in audio.sceneChanged(value) }
        }
    }
}
