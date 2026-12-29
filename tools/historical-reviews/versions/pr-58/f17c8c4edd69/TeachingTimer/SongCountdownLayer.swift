// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import WatchConnectivity

/// Keep all observations inside this noninteractive layer. A timing reply
/// must never rebuild the volume control or drive the Now Playing page.
struct SongCountdownLayer: View {
    let date: Date
    let selected: Bool
    @Environment(\.scenePhase) private var phase
    @Environment(\.isLuminanceReduced) private var dimmed
    @ObservedObject private var countdown = SongCountdown.shared

    var body: some View {
        let visible = selected && phase == .active && !dimmed
        let value = visible ? countdown.estimate(for: date) : nil
        SongLabel(date: date, remaining: value?.seconds, lastTen: value?.lastTen == true)
            .onChange(of: visible, initial: true) { _, active in countdown.present(active) }
            .onDisappear { countdown.present(false) }
            .allowsHitTesting(false)
    }
}

@MainActor
final class SongCountdown: ObservableObject {
    static let shared = SongCountdown()
    private let elapsed = ElapsedClock()
    private var dial = SongDial()
    private var timer: Task<Void, Never>?
    private var mode = SongMode.off
    private var session: WCSession?
    private var visible = false

    private init() {
#if SONG_DIAL_TRIAL
        if let journal = SongTrialJournal() { dial.record = { journal.append($0) } }
#endif
    }

    func present(_ active: Bool) {
        guard active != visible else { return }
        visible = active
        reconcile()
    }

    func update(_ transport: WCSession) {
        guard transport.activationState == .activated, transport.isCompanionAppInstalled else {
            mode = .off
            session = nil
            reconcile()
            return
        }
        session = transport
        mode = SongMode.received(transport.receivedApplicationContext)
        reconcile()
    }

    private func reconcile() {
        let wanted: SongMode? = !visible ? nil : mode == .off ? .off : session?.isReachable == true ? mode : nil
        guard wanted != dial.trial?.mode else { return }
        dial.show(wanted, at: elapsed.now)
        drive()
    }

    private func drive() {
        timer?.cancel()
        timer = nil
        if let request = dial.poll(at: elapsed.now) {
            guard let session, session.activationState == .activated, session.isReachable,
                  session.isCompanionAppInstalled, let data = try? JSONEncoder().encode(request) else {
                _ = dial.finish(request, answer: nil, at: elapsed.now)
                dial.show(nil, at: elapsed.now)
                objectWillChange.send()
                return
            }
            // Never enqueue playback reads for later delivery.
            session.sendMessageData(data, replyHandler: { [weak self] response in
                let answer = SongAnswer.decode(response, for: request)
                Task { @MainActor in self?.receive(request, answer: answer) }
            }, errorHandler: { [weak self] _ in
                Task { @MainActor in self?.receive(request, answer: nil) }
            })
        }
        objectWillChange.send()
        guard let wake = dial.nextWake else { return }
        timer = Task { [weak self, elapsed] in
            do { try await Task.sleep(for: .seconds(max(0, wake - elapsed.now))) }
            catch { return }
            if !Task.isCancelled { self?.drive() }
        }
    }

    private func receive(_ request: Request, answer: SongAnswer?) {
        if dial.finish(request, answer: answer, at: elapsed.now) {
            mode = .off
            reconcile()
        } else {
            drive()
        }
    }

    func estimate(for date: Date) -> SongClock.Estimate? {
        // A pre-rendered frame may outlive the sample. Never paint an old
        // reading onto a future Watch timeline frame past its validity.
        dial.estimate(at: elapsed.now + max(0, date.timeIntervalSinceNow))
    }
}

#if SONG_DIAL_TRIAL
/// Private, single-launch development telemetry. Never included in support reports.
@MainActor
private final class SongTrialJournal {
    private let file: FileHandle
    private var count = 0

    init?() {
        guard let url = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)
            .first?.appendingPathComponent("SongDial.jsonl"),
              (try? Data().write(to: url, options: .atomic)) != nil,
              let stream = try? FileHandle(forWritingTo: url) else { return nil }
        file = stream
    }

    func append(_ entry: SongDial.Entry) {
        guard count < 4096, var data = try? JSONEncoder().encode(entry) else { return }
        data.append(10)
        do {
            try file.write(contentsOf: data)
            count += 1
        } catch { count = 4096 }
    }
}
#endif
