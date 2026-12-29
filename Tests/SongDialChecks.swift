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

    static func main() throws {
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
        print("Song dial consent, request routing, freshness and polling budgets passed.")
    }
}
