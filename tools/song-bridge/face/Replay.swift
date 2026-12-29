// SPDX-License-Identifier: MPL-2.0

import Foundation

/// Rebuild the same short synthetic message history for a specific frame. The fixture's
/// requested date can move in either direction. Never start a session or retain prior state.
enum FaceReplay {
    static func estimate(at milliseconds: Int, lateReply: Bool) -> SongClock.Estimate? {
        guard (0..<13_000).contains(milliseconds) else { return nil }
        var clock = SongClock()
        let now = Double(milliseconds) / 1_000
        for index in 0...(milliseconds / 1_000) {
            let sent = Double(index)
            // Two forward delays, then one return delay. The source advances at a perfect 1×.
            let delay: Double
            switch index {
            case 0, 1: delay = 0.5
            case 2: delay = 0.75
            case 3 where lateReply: delay = 0.95
            default: delay = index.isMultiple(of: 2) ? 0.25 : 0.125
            }
            let received = sent + delay
            let sampleTime = sent + (index < 2 ? delay : index == 2 ? 0 : delay / 2)
            guard let request = clock.begin(at: sent) else { return nil }
            guard received <= now else { break }
            let sample = Sample(request: request, stage: .active, source: .silent, sampledAt: sampleTime,
                                status: .playing, timing: Timing(duration: 24, position: 11.5 + sampleTime, rate: 1))
            clock.expire(at: received)
            clock.receive(sample, for: request, at: received)
        }
        clock.expire(at: now)
        return clock.estimate(at: now)
    }
}
