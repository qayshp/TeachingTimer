// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

@main
struct SongDialChecks {
    static func answer(_ request: Request, _ mode: SongMode, _ at: Double,
                       source: Source = .music) -> SongAnswer {
        let sample = Sample(request: request, stage: .background, source: source, sampledAt: at,
                            status: .playing, timing: Timing(duration: 100, position: at, rate: 1))
        return SongAnswer(mode: mode, sample: sample)
    }

    // Replay the slow return on December 29. The send times are from the
    // Watch. Phone sample times and positions are synthetic and independent.
    static func checkInterruptedGlance() {
        var dial = SongDial()
        dial.show(.onDemand, at: 0)
        func reply(_ sent: Double, _ received: Double) {
            let request = dial.poll(at: sent)!
            precondition(!dial.finish(request, answer: answer(request, .onDemand, sent), at: received))
        }
        reply(0, 0.074)
        reply(1.017, 1.129)
        reply(2.045, 2.670)
        precondition(dial.estimate(at: 2.67) != nil)
        let slow = dial.poll(at: 3.079)!
        precondition(dial.poll(at: 3.876) == nil && dial.estimate(at: 3.876) == nil)
        precondition(dial.poll(at: 3.881) == nil && dial.nextWake == 15)
        precondition(dial.poll(at: 8.70) == nil)
        precondition(!dial.finish(slow, answer: answer(slow, .onDemand, 3.079), at: 8.733))
        reply(8.734, 9.428)
        precondition(dial.estimate(at: 9.428) == nil)
        reply(9.739, 9.976)
        precondition(dial.estimate(at: 9.976) != nil)
        precondition(dial.poll(at: 15.005) == nil && dial.nextWake == nil)
    }

    static func main() throws {
        checkInterruptedGlance()
        precondition(SongMode.received([:]) == .off)
        precondition(SongMode.received([SongMode.contextKey: "unreviewed"]) == .off)
        precondition(SongMode.received([SongMode.contextKey: true]) == .off)
        var events: [SongDial.Entry] = []
        var dial = SongDial()
        dial.record = { events.append($0) }
        for mode in SongMode.allCases {
            precondition(SongMode.received([SongMode.contextKey: mode.rawValue]) == mode)
            let start = Double(events.count) * 40
            dial.show(mode, at: start)
            for tick in 0...29 {
                let now = start + Double(tick)
                // Identical UI updates must not reset an on-demand window.
                dial.show(mode, at: now)
                let request = dial.poll(at: now)
                let active = mode == .continuous || (mode == .onDemand && tick < 15)
                precondition((request != nil) == active)
                if let request {
                    let result = answer(request, mode, Double(tick))
                    let wire = try JSONEncoder().encode(result)
                    let decoded = SongAnswer.decode(wire, for: request)
                    precondition(decoded?.mode == mode)
                    precondition(!dial.finish(request, answer: decoded, at: now + 0.2))
                    precondition(dial.poll(at: now + 0.25) == nil)
                }
                precondition((dial.estimate(at: now + 0.21) != nil) == (active && tick > 0))
                if !active { precondition(dial.nextWake == nil) }
            }
            dial.show(nil, at: start + 31)
            precondition(dial.nextWake == nil && dial.estimate(at: start + 31) == nil)
            precondition(dial.poll(at: start + 32) == nil)
        }
        precondition(events.filter { $0.event == .idle }.count == 1)
        precondition(events.filter { $0.event == .send }.count == 45)
        if CommandLine.arguments.contains("--emit") {
            for entry in events { print(String(decoding: try JSONEncoder().encode(entry), as: UTF8.self)) }
            return
        }
        // A live request cannot outlast its presentation, mode or deadline.
        dial.show(.continuous, at: 5000)
        let stale = dial.poll(at: 5000)!
        dial.show(.onDemand, at: 5000.2)
        precondition(dial.poll(at: 5000.3) == nil)
        precondition(!dial.finish(stale, answer: answer(stale, .continuous, 2), at: 5000.4))
        precondition(events.last?.event == .retired && events.last?.mode == .continuous)
        let request = dial.poll(at: 5000.5)!
        let wrongSource = try JSONEncoder().encode(answer(request, .onDemand, 3, source: .silent))
        precondition(SongAnswer.decode(wrongSource, for: request) == nil)
        let wrongRequest = try JSONEncoder().encode(answer(stale, .onDemand, 3))
        precondition(SongAnswer.decode(wrongRequest, for: request) == nil)
        precondition(SongAnswer.decode(Data(repeating: 0, count: 1025), for: request) == nil)
        precondition(dial.poll(at: 5001.5) == nil)
        precondition(events.last?.event == .timeout && dial.nextWake == 5015.2)
        precondition(!dial.finish(request, answer: answer(request, .onDemand, 3), at: 5002))
        precondition(events.last?.event == .retired)
        let last = dial.poll(at: 5015)!
        precondition(!dial.finish(last, answer: answer(last, .onDemand, 4), at: 5015.3))
        precondition(events.last?.event == .retired && dial.nextWake == nil)
        dial.show(nil, at: 5016)
        dial.show(.onDemand, at: 5017)
        let afterReturn = dial.poll(at: 5017)!
        precondition(dial.finish(afterReturn, answer: answer(afterReturn, .off, 6), at: 5017.1))
        dial.show(.off, at: 5017.1)
        precondition(dial.nextWake == nil && dial.estimate(at: 5017.1) == nil)
        // An unavailable phone doesn't keep the Watch awake. The time limit
        // belongs to the original glance, even across link changes and a late callback.
        dial.show(.onDemand, reachable: false, at: 6000)
        let glance = dial.trial
        precondition(dial.poll(at: 6003) == nil && dial.nextWake == 6015)
        precondition(dial.show(.onDemand, reachable: true, at: 6004))
        let beforeLoss = dial.poll(at: 6004)!
        dial.show(.onDemand, reachable: false, at: 6004.1)
        precondition(!dial.finish(beforeLoss, answer: answer(beforeLoss, .onDemand, 4), at: 6004.2))
        precondition(events.last?.event == .retired)
        dial.show(.onDemand, reachable: true, at: 6004.3)
        precondition(dial.poll(at: 6004.4) == nil)
        for tick in 5...6 {
            let t = 6000 + Double(tick)
            let sample = dial.poll(at: t)!
            precondition(!dial.finish(sample, answer: answer(sample, .onDemand, Double(tick)), at: t + 0.1))
        }
        precondition(dial.estimate(at: 6006.2) != nil)
        dial.show(.onDemand, reachable: false, at: 6006.3)
        precondition(dial.estimate(at: 6006.3) == nil && dial.nextWake == 6015)
        dial.show(.onDemand, reachable: true, at: 6016)
        precondition(dial.trial == glance && events.last?.event == .idle)
        precondition(dial.poll(at: 6016) == nil && dial.nextWake == nil)
        dial.show(.onDemand, reachable: false, at: 6017)
        dial.show(.onDemand, reachable: true, at: 6018)
        precondition(dial.trial == glance && dial.poll(at: 6018) == nil)
        dial.show(.continuous, reachable: false, at: 6020)
        precondition(dial.nextWake == nil && dial.poll(at: 6040) == nil)
        dial.show(.continuous, at: 6041)
        precondition(dial.poll(at: 6041) != nil)
        print("Song dial consent, request routing, freshness and polling budgets passed.")
    }
}
