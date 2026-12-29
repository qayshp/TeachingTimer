// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import AVFoundation
import MediaPlayer
import OSLog
import SwiftUI

private let trackTitle = "Silent Watch PCM"
private let trackID = "watch-local-silent-pcm-180"

private enum ProgressArm: String {
    case baseline, single, seek
    #if targetEnvironment(simulator)
    case queue, half, fast

    var changesSpeed: Bool { self == .half || self == .fast }
    #endif

    static func selected(from arguments: [String]) -> ProgressArm? {
        let indices = arguments.indices.filter { arguments[$0] == "--progress-arm" }
        guard let index = indices.first else { return .baseline }
        guard indices.count == 1, arguments.indices.contains(index + 1) else { return nil }
        return ProgressArm(rawValue: arguments[index + 1])
    }
}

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
    private let arm = ProgressArm.selected(from: ProcessInfo.processInfo.arguments)
    private let signposter = ProcessInfo.processInfo.arguments.contains("--trace-progress")
        ? OSSignposter(subsystem: "net.qays.TeachingTimer.WatchAudioProbe", category: "Progress") : nil
    private var metadata: [String: Any] = [:]
    private var actionDue: TimeInterval?
    private var lastOutputIDs: [String]?
    private var routeGeneration = 0
    private var playbackRoute: Int?
    private var sequence = 0
    #if targetEnvironment(simulator)
    private let explicitState = ProcessInfo.processInfo.arguments.contains("--explicit-playback-state")
    private var lastWrittenState: MPNowPlayingPlaybackState?
    private var stateWriteCount = 0
    #endif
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

    private var seekTarget: TimeInterval? {
        #if targetEnvironment(simulator)
        let args = ProcessInfo.processInfo.arguments
        let flags = args.indices.filter { args[$0] == "--seek-target-seconds" }
        if let index = flags.first {
            guard arm == .seek, flags.count == 1, args.indices.contains(index + 1),
                  let seconds = Double(args[index + 1]), [10, 60, 120].contains(seconds) else { return nil }
            return seconds
        }
        #endif
        return 120
    }

    func setUp() {
        guard player == nil else { return }
        guard arm != nil, seekTarget != nil else {
            record("invalid_progress_arm")
            return
        }
        do {
            guard let url = Bundle.main.url(forResource: "silence", withExtension: "wav") else {
                record("missing_audio")
                return
            }
            try session.setCategory(.playback, mode: .default, policy: .longFormAudio, options: [])
            let audio = try AVAudioPlayer(contentsOf: url)
            audio.delegate = self
            audio.numberOfLoops = 0
            #if targetEnvironment(simulator)
            if arm?.changesSpeed == true { audio.enableRate = true }
            #endif
            player = audio
            configureRemoteCommands()
            record("ready")
            if ProcessInfo.processInfo.arguments.contains("--autoplay") {
                #if targetEnvironment(simulator)
                if ProcessInfo.processInfo.arguments.contains("--defer-play") {
                    deferLaunchPlay()
                    return
                }
                #endif
                play("launch_play")
            }
        } catch {
            record("setup_error", ["error": error.localizedDescription])
        }
    }

    #if targetEnvironment(simulator)
    private func deferLaunchPlay() {
        let start = ProcessInfo.processInfo.systemUptime
        record("deferred_play_scheduled", ["delaySeconds": 8])
        // Allow ordinary suspension. Never start late when the fixture is reopened.
        Task { @MainActor [weak self] in
            do { try await Task.sleep(for: .seconds(8)) } catch { return }
            guard let self else { return }
            let elapsed = ProcessInfo.processInfo.systemUptime - start
            guard elapsed <= 10, self.publishCount == 0, !self.activationPending else {
                self.record("deferred_play_skipped", ["delaySeconds": elapsed])
                return
            }
            self.record("deferred_play_attempt", ["delaySeconds": elapsed])
            self.play("launch_play")
        }
    }
    #endif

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
        actionDue = nil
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
        let now = ProcessInfo.processInfo.systemUptime
        if let deadline, now >= deadline {
            pause("playback_limit_reached")
            deactivate()
        } else {
            // The heartbeat itself never publishes. Retain the pre-event sample even on a seek.
            record("heartbeat")
            guard let actionDue, now >= actionDue else { return }
            self.actionDue = nil
            guard publishCount == 1, playing, playbackRoute == routeGeneration,
                  now - actionDue <= 2, abs(position - 30) <= 2 else {
                record("scheduled_action_skipped")
                return
            }
            switch arm {
            case .single:
                publishTransition("scheduled_republish")
            case .seek:
                if let seekTarget { seek(to: seekTarget, source: "scheduled_seek") }
            #if targetEnvironment(simulator)
            case .half, .fast:
                // Change the actual player's speed without a seek, pause or item change.
                player?.rate = arm == .half ? 0.5 : 1.5
                publishTransition(arm == .half ? "scheduled_half" : "scheduled_fast")
            case .queue:
                publishTransition("scheduled_queue")
            #endif
            case .baseline, nil:
                break
            }
        }
    }

    private func publishTransition(_ event: String) {
        guard let player else { return }
        // Preserve the actual values submitted, separately from later player samples.
        let elapsed = player.currentTime
        #if targetEnvironment(simulator)
        let speed = arm?.changesSpeed == true ? Double(player.rate) : 1.0
        #else
        let speed = 1.0
        #endif
        let rate = player.isPlaying ? speed : 0.0
        let duration = player.duration
        let uptime = ProcessInfo.processInfo.systemUptime
        let timestamp = Date().timeIntervalSince1970
        publishCount += 1
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: trackTitle,
            MPMediaItemPropertyArtist: "Local Watch fixture",
            MPMediaItemPropertyAlbumTitle: "Transition metadata only",
            MPMediaItemPropertyPlaybackDuration: duration,
            MPNowPlayingInfoPropertyElapsedPlaybackTime: elapsed,
            MPNowPlayingInfoPropertyPlaybackRate: rate,
            MPNowPlayingInfoPropertyDefaultPlaybackRate: 1.0,
            MPNowPlayingInfoPropertyIsLiveStream: false,
            MPMediaItemPropertyMediaType: MPNowPlayingInfoMediaType.audio.rawValue,
            MPNowPlayingInfoPropertyExternalContentIdentifier: trackID
        ]
        #if targetEnvironment(simulator)
        // An ordinary accurate republish can be coalesced. In a separate arm
        // also identify the real singleton queue, without changing items.
        if event == "scheduled_queue" {
            info[MPNowPlayingInfoPropertyPlaybackQueueCount] = 1
            info[MPNowPlayingInfoPropertyPlaybackQueueIndex] = 0
        }
        #endif
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
        #if targetEnvironment(simulator)
        // Apple's documentation limits this to macOS. This opt-in Simulator
        // comparison tests observed behavior and makes no hardware assumption.
        // Never add a state write to the single update or the positive control.
        if explicitState, !event.hasPrefix("scheduled_") {
            let state: MPNowPlayingPlaybackState = rate > 0 ? .playing : .paused
            if lastWrittenState != state {
                MPNowPlayingInfoCenter.default().playbackState = state
                lastWrittenState = state
                stateWriteCount += 1
            }
        }
        #endif
        metadata = [
            "lastMetadataPosition": elapsed, "lastMetadataRate": rate, "duration": duration,
            "lastMetadataUptime": uptime, "lastMetadataTimestampUnix": timestamp,
            "lastMetadataEvent": event, "trackID": trackID
        ]
        #if targetEnvironment(simulator)
        metadata["lastQueueCount"] = info[MPNowPlayingInfoPropertyPlaybackQueueCount]
        metadata["lastQueueIndex"] = info[MPNowPlayingInfoPropertyPlaybackQueueIndex]
        #endif
        signposter?.emitEvent("Published", "run=\(self.runID, privacy: .public) event=\(event, privacy: .public) elapsed=\(elapsed)")
        record(event)
        // At most one intervention per process, during uninterrupted playback only.
        if arm != .baseline, publishCount == 1, rate == 1, event == "launch_play" || event == "ui_play" {
            playbackRoute = routeGeneration
            actionDue = uptime + 30
        } else {
            actionDue = nil
        }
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

    private func seek(to target: TimeInterval, source: String = "remote_seek") {
        guard let player else { return }
        player.currentTime = min(player.duration, max(0, target))
        publishTransition(source)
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
        signposter?.emitEvent("Audio scene", "phase=\(String(describing: phase), privacy: .public)")
        record("scene", ["phase": String(describing: phase)])
    }

    private func record(_ event: String, _ extra: [String: Any] = [:]) {
        let uptime = ProcessInfo.processInfo.systemUptime
        let now = Date()
        position = player?.currentTime ?? 0
        playing = player?.isPlaying ?? false
        if event != "heartbeat" && event != "scene" { status = event }
        let outputs = session.currentRoute.outputs
        // Detect changes between sampled endpoints without retaining device identifiers.
        let outputIDs = outputs.map(\.uid)
        if let lastOutputIDs, lastOutputIDs != outputIDs { routeGeneration += 1 }
        lastOutputIDs = outputIDs
        sequence += 1
        var row: [String: Any] = [
            "timestamp": timestampFormatter.string(from: now),
            "timestampUnix": now.timeIntervalSince1970,
            "uptime": uptime,
            "runID": runID,
            "eventSequence": sequence,
            "progressArm": arm?.rawValue ?? "invalid",
            "event": event,
            "playing": playing,
            "playerCurrentTime": position,
            "metadataPublishCount": publishCount,
            "route": outputs.map { $0.portType.rawValue },
            "routeGeneration": routeGeneration
        ]
        #if targetEnvironment(simulator)
        row["explicitPlaybackState"] = explicitState
        row["playbackStateWriteCount"] = stateWriteCount
        if arm?.changesSpeed == true { row["playerRate"] = player?.rate }
        if arm == .seek { row["seekTargetSeconds"] = seekTarget }
        if explicitState, stateWriteCount > 0 {
            row["reportedPlayingState"] = MPNowPlayingInfoCenter.default().playbackState == .playing
        }
        #endif
        row.merge(metadata) { _, replacement in replacement }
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
