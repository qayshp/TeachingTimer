// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI

struct SongLabel: View {
    let date: Date
    let remaining: Int?
    let lastTen: Bool

    var body: some View {
        GeometryReader { geometry in
            let layout = TimerFaceLayout(size: geometry.size)
            let time = WallClockDisplay.components(at: date)
            let second = (time.minute ?? 0) * 60 + (time.second ?? 0)
            if let remaining,
               let frame = SongPosition(layout: layout).frame(secondOfHour: second, remaining: remaining) {
                HStack(spacing: 1.5 * layout.scale) {
                    Image(systemName: "music.note").font(.system(size: 9 * layout.scale, weight: .bold))
                    Text(String(format: "%d:%02d", remaining / 60, remaining % 60))
                        .font(.system(size: 13 * layout.scale, weight: .semibold, design: .rounded))
                        .monospacedDigit()
                        .lineLimit(1)
                        .minimumScaleFactor(0.75)
                }
                .foregroundStyle(lastTen ? Color(red: 1, green: 0.66, blue: 0.12) : .mint)
                .frame(width: frame.width, height: frame.height)
                .clipped()
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("About \(remaining) seconds left in song")
                .position(x: frame.midX, y: frame.midY)
            }
        }
        .ignoresSafeArea()
        .allowsHitTesting(false)
    }
}
