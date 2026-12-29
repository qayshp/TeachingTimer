// SPDX-License-Identifier: MPL-2.0

import SwiftUI
import WatchConnectivity

@MainActor @Observable
final class Face {
    private(set) var model = SongClock()
    private(set) var remaining = 90

    #if targetEnvironment(simulator)
    static let preview = ProcessInfo.processInfo.arguments.contains("--preview-silent")
    private var previewClock = Fixture(start: 0, duration: 16)

    /// Exercises the same estimate and view with a local stopwatch. Never touches WCSession.
    func previewTick(on bridge: Bridge) {
        let now = bridge.clock.now
        guard let request = model.begin(at: now) else { return }
        let (status, timing) = previewClock.read(at: now)
        let sample = Sample(request: request, stage: .active, source: .silent,
                            sampledAt: now, status: status, timing: timing)
        if request.sequence == 4, ProcessInfo.processInfo.arguments.contains("--preview-delay") {
            bridge.record(Event(kind: "previewDelay", sequence: request.sequence))
            Task {
                try? await Task.sleep(for: .seconds(2))
                model.receive(sample, for: request, at: bridge.clock.now)
                bridge.record(Event(kind: "previewRetired", sequence: request.sequence,
                                    reason: model.reason, roundTrip: bridge.clock.now - now))
            }
            return
        }
        model.receive(sample, for: request, at: now)
        let estimate = model.estimate(at: now)
        bridge.record(Event(kind: "previewTick", sequence: request.sequence, source: .silent,
                            status: status, reason: model.reason, seconds: estimate?.seconds,
                            lastTen: estimate?.lastTen))
    }
    #else
    static let preview = false
    #endif

    func reset() {
        model.clear(.offline)
    }

    func start() {
        reset()
        remaining = 90
    }

    func request(on bridge: Bridge, session: WCSession) {
        let now = bridge.clock.now
        let request: Request
        let event: Event
        expire(on: bridge, at: now)
        if let normal = model.begin(at: now) {
            request = normal
            event = Event(kind: "send", sequence: request.sequence)
        } else if ProcessInfo.processInfo.arguments.contains("--retry-first"),
                  let test = model.beginLinkTest(at: now) {
            request = test.request
            event = Event(kind: "retrySend", sequence: request.sequence, age: test.age)
        } else { return }
        guard let data = try? JSONEncoder().encode(request) else {
            if model.finishLinkTest(request) == nil {
                model.receive(nil, for: request, at: bridge.clock.now)
            }
            return
        }
        bridge.record(event)
        session.sendMessageData(data, replyHandler: { data in
            let sample = data.count <= 1024 ? try? JSONDecoder().decode(Sample.self, from: data) : nil
            Task { @MainActor in
                self.finish(request, sample: sample, on: bridge)
            }
        }, errorHandler: { error in
            let code = (error as NSError).code
            Task { @MainActor in
                self.finish(request, sample: nil, on: bridge, error: code)
            }
        })
    }

    /// An independent deadline can hide the estimate between one-second display ticks.
    func waitForExpiry(on bridge: Bridge) async {
        guard let deadline = model.deadline else { return }
        do {
            try await Task.sleep(for: .seconds(max(0, deadline - bridge.clock.now)),
                                 tolerance: .milliseconds(5))
        } catch { return }
        guard !Task.isCancelled, model.deadline == deadline else { return }
        expire(on: bridge, at: bridge.clock.now)
    }

    private func expire(on bridge: Bridge, at now: Double) {
        let pending = model.pending
        model.expire(at: now)
        if let pending, model.pending == nil {
            bridge.record(Event(kind: Self.preview ? "previewTimeout" : "timeout",
                                sequence: pending.request.sequence, roundTrip: now - pending.sent))
        }
    }

    private func finish(_ request: Request, sample: Sample?, on bridge: Bridge, error: Int? = nil) {
        bridge.refresh()
        let now = bridge.clock.now
        expire(on: bridge, at: now)
        if let sent = model.finishLinkTest(request) {
            let reply = sample?.request == request ? sample : nil
            bridge.record(Event(kind: "retryResult", sequence: request.sequence, source: reply?.source,
                                status: reply?.status, roundTrip: now - sent, code: error,
                                peerPhase: reply?.stage))
            return
        }
        guard let pending = model.outstanding, pending.request == request else { return }
        guard model.pending != nil, bridge.connected, bridge.stage == .active else {
            let reply = sample?.request == request ? sample : nil
            model.receive(nil, for: request, at: now)
            bridge.record(Event(kind: "retired", sequence: request.sequence, source: reply?.source,
                                status: reply?.status, roundTrip: now - pending.sent,
                                code: error, peerPhase: reply?.stage))
            return
        }
        // Never attribute a response from another launch to this request.
        let reply = sample?.request == request ? sample : nil
        model.receive(reply, for: request, at: now)
        if error != nil { reset() }
        bridge.record(.response(request, sample: reply, reason: model.reason, roundTrip: now - pending.sent,
                                estimate: model.estimate(at: now), error: error))
    }

    func run(on bridge: Bridge) async {
        guard bridge.stage == .active else { return }
        start()
        // Compare early sends with a short quiet period on the same binary.
        // This never bypasses reachability or frees an outstanding request.
        if ProcessInfo.processInfo.arguments.contains("--settle-link") {
            bridge.record(Event(kind: "settling"))
            do { try await Task.sleep(for: .seconds(2)) }
            catch { return }
            guard !Task.isCancelled, bridge.stage == .active else { return }
            remaining -= 2
        }
        #if targetEnvironment(simulator)
        if Self.preview { previewClock = Fixture(start: bridge.clock.now, duration: 16) }
        #endif
        while remaining > 0, !Task.isCancelled, bridge.stage == .active {
            bridge.poll()
            do { try await Task.sleep(for: .seconds(1)) }
            catch { return }
            remaining -= 1
        }
        reset()
        bridge.record(Event(kind: "stop"))
    }
}

struct WatchScreen: View {
    let bridge: Bridge
    @State private var cycle = 0

    var body: some View {
        let face = bridge.face
        TimelineView(.periodic(from: .now, by: 1)) { context in
            let estimate = bridge.stage == .active && bridge.connected
                ? face.model.estimate(at: bridge.clock.now) : nil
            VStack(spacing: 3) {
                Text(context.date, format: .dateTime.hour(.twoDigits(amPM: .omitted)).minute().second())
                    .font(.system(size: 31, weight: .semibold, design: .rounded))
                    .monospacedDigit()
                if face.remaining == 0 {
                    Button("Run 90 s") { cycle += 1 }
                } else if let estimate {
                    Text(Face.preview ? "LOCAL PREVIEW" : estimate.source == .silent ? "SILENT TEST" : "MUSIC EST.")
                        .font(.caption2.bold()).foregroundStyle(.secondary)
                    Text(String(format: "~%d:%02d", estimate.seconds / 60, estimate.seconds % 60))
                        .font(.system(size: 33, weight: .bold, design: .rounded))
                        .monospacedDigit()
                        .foregroundStyle(estimate.lastTen ? .orange : .mint)
                        .accessibilityLabel("About \(estimate.seconds) seconds left")
                    Text(estimate.lastTen ? "Last 10 s" : "Time left")
                        .font(.caption.bold())
                        .foregroundStyle(estimate.lastTen ? .orange : .secondary)
                } else {
                    Text(bridge.link).font(.headline).foregroundStyle(.secondary)
                    Text(bridge.connected ? face.model.reason.rawValue.capitalized : "No estimate")
                        .font(.caption)
                }
                if !bridge.logging { Text("Log stopped").font(.caption2).foregroundStyle(.red) }
            }
            .lineLimit(1)
            .minimumScaleFactor(0.65)
            .padding(.horizontal, 6)
        }
        .task(id: face.model.deadline) { await face.waitForExpiry(on: bridge) }
        .task(id: "\(bridge.stage.rawValue)-\(cycle)") { await face.run(on: bridge) }
    }
}
