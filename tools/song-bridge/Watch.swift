// SPDX-License-Identifier: MPL-2.0

import SwiftUI
import WatchConnectivity

@MainActor @Observable
final class Face {
    private(set) var model = SongClock()
    private(set) var remaining = 90

    func reset() {
        model.clear(.offline)
    }

    func start() {
        reset()
        remaining = 90
    }

    func request(on bridge: Bridge, session: WCSession) {
        let now = bridge.clock.now
        if let pending = model.pending, now - pending.sent >= SongClock.replyLimit {
            bridge.record(Event(kind: "timeout", sequence: pending.request.sequence))
        }
        guard let request = model.begin(at: now),
              let data = try? JSONEncoder().encode(request) else { return }
        bridge.record(Event(kind: "send", sequence: request.sequence))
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

    private func finish(_ request: Request, sample: Sample?, on bridge: Bridge, error: Int? = nil) {
        bridge.refresh()
        guard let pending = model.pending, pending.request == request, bridge.connected,
              bridge.stage == .active else {
            bridge.record(Event(kind: "retired", sequence: request.sequence, code: error))
            return
        }
        let now = bridge.clock.now
        if error != nil { reset() }
        else { model.receive(sample, for: request, at: now) }
        let estimate = model.estimate(at: now)
        let silent = estimate?.source == .silent
        bridge.record(Event(kind: error == nil ? "reply" : "failure", sequence: request.sequence,
                            source: sample?.source, status: sample?.status, reason: model.reason,
                            roundTrip: now - pending.sent, age: estimate?.ageBound,
                            seconds: silent ? estimate?.seconds : nil,
                            lastTen: silent ? estimate?.lastTen : nil, code: error, peerPhase: sample?.stage))
    }

    func run(on bridge: Bridge) async {
        guard bridge.stage == .active else { return }
        start()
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
                    Text(estimate.source == .silent ? "SILENT TEST" : "MUSIC EST.")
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
        .task(id: "\(bridge.stage.rawValue)-\(cycle)") { await face.run(on: bridge) }
    }
}
