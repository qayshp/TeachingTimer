// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import OSLog
import SwiftUI

struct Experiment {
    enum Lifetime: String { case retain, fresh = "fresh-per-class", replace }
    var lifetime: Lifetime = .retain
    var timeline = false
    var setupFirst = false
    var staged = false
    var delay = 0.25
    var synthetic = false
    var runID = UUID()

    static func launch(_ args: [String]) -> Experiment? {
        var experiment = Experiment()
        let modes = [Lifetime.retain, .fresh, .replace].filter { args.contains("--\($0.rawValue)") }
        guard modes.count <= 1,
              !(args.contains("--timeline") && args.contains("--isolated")),
              !(args.contains("--class-first") && args.contains("--setup-first")) else { return nil }
        experiment.lifetime = modes.first ?? .retain
        experiment.timeline = args.contains("--timeline")
        experiment.setupFirst = args.contains("--setup-first")
        experiment.staged = args.contains("--staged")
        experiment.delay = args.contains("--immediate") ? 0 : 0.25
        if args.contains("--synthetic") {
            #if targetEnvironment(simulator)
            guard !experiment.staged, experiment.delay > 0, experiment.lifetime != .replace,
                  let index = args.firstIndex(of: "--run-id"), index + 1 < args.count,
                  let id = UUID(uuidString: args[index + 1]) else { return nil }
            experiment.synthetic = true
            experiment.runID = id
            #else
            return nil
            #endif
        }
        return experiment
    }

    var label: String {
        switch lifetime {
        case .retain: return "Retain"
        case .fresh: return "Fresh"
        case .replace: return "Replace"
        }
    }
}

/// The setup marker is a user's annotation. This app has no route or volume observer.
@MainActor final class Probe: ObservableObject {
    let experiment: Experiment
    @Published var page = 0 {
        didSet {
            if oldValue != page {
                record("page_changed", ["previous": String(oldValue), "selected": String(page)])
            }
        }
    }
    @Published private(set) var classNumber = 0
    @Published private(set) var setups = 0
    @Published private(set) var mounted = false
    @Published private(set) var generation = 0
    @Published private(set) var requestRevision = 0
    private var pending: Task<Void, Never>?
    private var seenBackground = false
    private var launched = false
    private var clockSamples = 0
    private var sequence = 0
    private struct Event: Codable, Sendable {
        let runID: UUID
        let sequence: Int
        let timestamp: String
        let uptime: Double
        let event: String
        let details: [String: String]
    }
    private var events: [Event] = []
    private let writer = DispatchQueue(label: "net.qays.TeachingTimer.VolumeProbe.journal", qos: .utility)
    private let logger: Logger
    private let signposter: OSSignposter

    init(_ experiment: Experiment) {
        self.experiment = experiment
        let subsystem = Bundle.main.bundleIdentifier ?? "net.qays.TeachingTimer.VolumeProbe"
        logger = Logger(subsystem: subsystem, category: "Lifecycle")
        signposter = OSSignposter(subsystem: subsystem, category: .pointsOfInterest)
    }

    func record(_ event: String, _ details: [String: String] = [:]) {
        let now = Date.now
        let uptime = ProcessInfo.processInfo.systemUptime
        sequence += 1
        let fields = details.merging([
            "mode": experiment.lifetime.rawValue,
            "host": experiment.timeline ? "timeline" : "isolated",
            "order": experiment.setupFirst ? "setup-first" : "class-first",
            "synthetic": String(experiment.synthetic),
            "class": String(classNumber), "setups": String(setups),
            "page": String(page), "generation": String(generation),
            "revision": String(requestRevision), "actualFocus": "unobserved",
            "phoneVolume": "unobserved", "output": "unobserved"
        ]) { value, _ in value }
        let item = Event(runID: experiment.runID, sequence: sequence,
                         timestamp: now.ISO8601Format(.init(includingFractionalSeconds: true)),
                         uptime: uptime, event: event, details: fields)
        events.append(item)
        if events.count > 1_000 { events.removeFirst() }
        signposter.emitEvent("VolumeProbe", "\(event, privacy: .public) seq=\(item.sequence) class=\(self.classNumber) generation=\(self.generation)")
        logger.notice("\(event, privacy: .public) sequence=\(item.sequence) class=\(self.classNumber) generation=\(self.generation)")
        let snapshot = events
        let logger = logger
        writer.async {
            do {
                let data = try JSONEncoder().encode(snapshot)
                try data.write(to: URL.documentsDirectory.appendingPathComponent("VolumeProbe.json"), options: .atomic)
            } catch {
                logger.error("Probe journal write failed: \(error.localizedDescription, privacy: .private)")
            }
        }
    }

    var nextIsSetup: Bool { experiment.setupFirst ? setups == classNumber : setups < classNumber }
    var nextLabel: String { nextIsSetup ? "Mark setup \(setups + 1)" : "Start class \(classNumber + 1)" }

    func advance(_ source: String) {
        if nextIsSetup {
            setups += 1
            record("setup_marked", ["source": source])
        } else {
            classNumber += 1
            if classNumber == 1 || experiment.lifetime == .fresh { generation += 1 }
            record("class_started", ["source": source])
            if classNumber == 1 { prepare("startup") }
        }
    }

    func launch(scene: ScenePhase, dimmed: Bool) {
        guard !launched else { return }
        launched = true
        record("launched", ["state": String(describing: scene), "dimmed": String(dimmed),
                            "staged": String(experiment.staged), "delay": String(experiment.delay)])
        if !experiment.setupFirst { advance("launch") }
        #if targetEnvironment(simulator)
        if experiment.synthetic { Task { await syntheticSequence() } }
        #endif
    }

    func refresh(_ source: String) {
        guard mounted else { return }
        if experiment.lifetime == .replace { generation += 1 }
        requestRevision += 1
        record("refresh_requested", ["source": source])
    }

    private func prepare(_ source: String) {
        guard classNumber > 0 else { return }
        pending?.cancel()
        pending = Task { [weak self] in
            guard let self else { return }
            if experiment.staged {
                do { try await Task.sleep(for: .seconds(1)) } catch { return }
            }
            guard !Task.isCancelled else { return }
            if mounted {
                refresh(source)
            } else {
                mounted = true
                record("mount_requested", ["source": source])
            }
        }
    }

    func scene(_ value: ScenePhase) {
        record("scene", ["state": String(describing: value)])
        if value == .background {
            seenBackground = true
            pending?.cancel()
        }
        if value == .active && seenBackground {
            seenBackground = false
            prepare("background_return")
        }
    }

    func sampleClock(_ date: Date) {
        guard mounted, experiment.synthetic, clockSamples < 4 else { return }
        clockSamples += 1
        record("timeline_sample", ["frameEpoch": String(date.timeIntervalSince1970)])
    }

    #if targetEnvironment(simulator)
    /// Two classes only, no user input, route changes or Crown events. Exercise
    /// the same refresh path as a background return without inventing a scene.
    private func syntheticSequence() async {
        do {
            for number in 1...2 {
                if experiment.setupFirst {
                    advance("synthetic")
                    try await Task.sleep(for: .milliseconds(250))
                }
                if classNumber < number { advance("synthetic") }
                try await Task.sleep(for: .milliseconds(800))
                if !experiment.setupFirst { advance("synthetic") }
                refresh("synthetic")
                try await Task.sleep(for: .milliseconds(650))
                page = 1
                try await Task.sleep(for: .milliseconds(600))
                page = 0
                try await Task.sleep(for: .milliseconds(600))
                prepare("simulated_background_return")
                try await Task.sleep(for: .milliseconds(650))
            }
            record("synthetic_finished")
        } catch {
            record("synthetic_cancelled")
        }
    }
    #endif
}
