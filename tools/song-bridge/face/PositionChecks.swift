// SPDX-License-Identifier: MPL-2.0

import Foundation

@main
private enum PositionChecks {
    static func main() {
        // Round-trip jitter must never turn 10 amber into 11 mint on the clock.
        func estimate(_ ms: Int) -> SongClock.Estimate? { FaceReplay.estimate(at: ms, lateReply: true) }
        precondition(estimate(1_499) == nil && estimate(1_500)?.seconds == 11)
        precondition(estimate(2_500)?.seconds == 10 && estimate(2_750)?.seconds == 10)
        precondition(estimate(2_500)?.lastTen == true && estimate(2_750)?.lastTen == true)
        for ms in [3_800, 3_950, 4_250, 5_124, 12_500] { precondition(estimate(ms) == nil) }
        precondition(estimate(5_125)?.seconds == 8 && estimate(5_125)?.lastTen == true)
        // The uninterrupted case covers every 10 ms around the same end point.
        var previous = Int.max
        for ms in stride(from: 1_500, through: 12_490, by: 10) {
            let value = FaceReplay.estimate(at: ms, lateReply: false)
            if let value {
                precondition((1...previous).contains(value.seconds))
                precondition(value.lastTen == (ms >= 2_500))
                previous = value.seconds
            } else {
                // The final sample was taken 125 ms into the 250 ms round trip.
                precondition(ms >= 12_375)
            }
        }
        precondition(previous == 1)
        precondition(estimate(12_374)?.seconds == 1 && estimate(12_375) == nil)
        let sizes = [(162, 197), (176, 215), (184, 224), (187, 223),
                     (198, 242), (208, 248), (205, 251), (211, 257)]
        for (width, height) in sizes {
            let layout = TimerFaceLayout(size: CGSize(width: width, height: height))
            let position = SongPosition(layout: layout)
            let choices = position.candidates
            let gear = CGRect(x: layout.classControlCenter.x - 22, y: layout.classControlCenter.y - 22,
                              width: 44, height: 44)
            for rect in choices {
                precondition(rect.width >= 38 && rect.height >= 14)
                precondition(![gear, layout.actionFrame, layout.systemTimeTickRegion,
                               layout.volumeRefreshFrame].contains(where: rect.intersects))
                // All prominent class markers and ordinary ticks stay inside a 21 pt border.
                precondition(layout.dialFrame.insetBy(dx: 21, dy: 21).contains(rect))
                for sample in 0..<720 {
                    let dot = layout.landmarkPoint(angle: Double(sample) * .pi / 360)
                    precondition(!rect.insetBy(dx: -3.5, dy: -3.5).contains(dot))
                }
            }
            for value in [nil, -1, 0, 3600] as [Int?] {
                precondition(position.frame(secondOfHour: 0, remaining: value) == nil)
            }

            // Independent check by sampling the actual hand segments every half point.
            let available = (0..<3600).map { second in
                choices.filter { rect in
                    for (period, length, radius) in [(3600, Double(width) * 0.29, 5.7),
                                                      (60, Double(height), 3.0)] {
                        let angle = Double(second) * 2 * .pi / Double(period)
                        let padded = rect.insetBy(dx: -radius, dy: -radius)
                        let dx = sin(angle), dy = cos(angle)
                        for step in 0...Int(length * 2) {
                            let point = CGPoint(x: layout.dialCenter.x + dx * Double(step) / 2,
                                                y: layout.dialCenter.y - dy * Double(step) / 2)
                            if padded.contains(point) { return false }
                        }
                    }
                    return true
                }
            }
            var normal = 0
            var amber = 0
            for second in 0..<3600 {
                let regular = position.frame(secondOfHour: second, remaining: 83)!
                precondition(available[second].contains(regular))
                if regular == choices[0] { normal += 1 }
                let ending = position.frame(secondOfHour: second, remaining: 10)!
                if ending == choices[0] { amber += 1 }
                for offset in 0..<10 {
                    let instant = (second + offset) % 3600
                    precondition(available[instant].contains(ending))
                    precondition(position.frame(secondOfHour: instant, remaining: 10 - offset) == ending)
                }
            }
            print("\(width) × \(height) · header in \(normal)/3600 ordinary frames and \(amber)/3600 endings")
        }
    }
}
