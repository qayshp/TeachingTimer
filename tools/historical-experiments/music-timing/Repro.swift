// SPDX-License-Identifier: MPL-2.0
import Foundation
@main struct Repro {
    static func main() {
        var clock = SongClock()
        for (sent, sampled, received, position) in [(0.0,0.5,0.5,12.0), (1,1.5,1.5,13), (2,2,2.75,13.5)] {
            let req = clock.begin(at: sent)!
            if sent == 2 { print("2.50 before", clock.estimate(at: 2.50) as Any) }
            let sample = Sample(request: req, stage: .active, source: .silent, sampledAt: sampled, status: .playing,
                                timing: Timing(duration:24, position:position, rate:1))
            clock.receive(sample, for:req, at: received)
            if sent == 2 { print("2.75 after", clock.estimate(at: 2.75) as Any) }
        }
    }
}
