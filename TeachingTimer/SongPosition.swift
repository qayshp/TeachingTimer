// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import CoreGraphics
import Foundation

/// Candidate rectangles for a noninteractive note and estimate on SharedClockPage.
struct SongPosition {
    let layout: TimerFaceLayout

    var candidates: [CGRect] {
        let scale = layout.scale
        let gapStart = layout.classControlCenter.x + 22
        let gapEnd = layout.systemTimeTickRegion.minX
        let headerWidth = min(42 * scale, gapEnd - gapStart - 2)
        // The prominent class marker can extend 21 pt from the top. Keep the Count dot clear too.
        let headerTop = max(22, 17.5 * scale)
        let header = CGRect(x: (gapStart + gapEnd - headerWidth) / 2, y: headerTop,
                            width: headerWidth, height: min(16 * scale, layout.trackFrame.minY - 4 - headerTop))
        let left = CGRect(x: layout.trackFrame.minX + 7 * scale,
                          y: layout.actionFrame.minY - 21.5 * scale,
                          width: 46 * scale, height: 17 * scale)
        let right = left.offsetBy(dx: layout.size.width - left.maxX - left.minX, dy: 0)
        return [header, left, right]
    }

    func frame(secondOfHour second: Int, remaining: Int?) -> CGRect? {
        guard let remaining, (1...3599).contains(remaining) else { return nil }
        // Select once for all ten amber frames, assuming an uninterrupted 1x countdown.
        let start = remaining <= 10 ? second + remaining - 10 : second
        let end = remaining <= 10 ? start + 9 : start
        return candidates.first { rect in
            rect.width >= 38 && (start...end).allSatisfy { clearsHands(rect, second: $0) }
        }
    }

    private func clearsHands(_ rect: CGRect, second: Int) -> Bool {
        let minuteAngle = Double(second) * .pi / 1800
        let secondAngle = Double(second) * .pi / 30
        let short = min(layout.size.width, layout.size.height) * 0.29
        let long = hypot(layout.size.width, layout.size.height)
        // Include the square tips of the minute hand's 8 pt black outline.
        return !hits(rect.insetBy(dx: -6, dy: -6), angle: minuteAngle, length: short) &&
            !hits(rect.insetBy(dx: -3.5, dy: -3.5), angle: secondAngle, length: long)
    }

    /// A ray visits each axis's interval. An overlap inside the hand length means a collision.
    private func hits(_ rect: CGRect, angle: Double, length: CGFloat) -> Bool {
        var near: CGFloat = 0
        var far = length
        func crosses(_ low: CGFloat, _ high: CGFloat, _ origin: CGFloat, _ delta: CGFloat) -> Bool {
            if abs(delta) < 1e-8 { return (low...high).contains(origin) }
            let a = (low - origin) / delta
            let b = (high - origin) / delta
            near = max(near, min(a, b))
            far = min(far, max(a, b))
            return near <= far
        }
        return crosses(rect.minX, rect.maxX, layout.dialCenter.x, sin(angle)) &&
            crosses(rect.minY, rect.maxY, layout.dialCenter.y, -cos(angle))
    }
}
