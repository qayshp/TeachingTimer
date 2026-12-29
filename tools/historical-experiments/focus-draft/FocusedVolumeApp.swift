// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import WatchKit

// Only the size and tap geometry used by the volume control.
struct TimerFaceLayout {
    let size: CGSize
    var scale: CGFloat { min(1.25, max(1, min(size.width / 162, size.height / 197))) }
    var volumeSize: CGSize { CGSize(width: 64 * scale, height: 28) }
    var volumeCenter: CGPoint { CGPoint(x: size.width / 2, y: 67 * scale) }
    var volumeRefreshFrame: CGRect {
        CGRect(x: volumeCenter.x - volumeSize.width / 2, y: volumeCenter.y - 22 * scale,
               width: volumeSize.width, height: 44 * scale)
    }
}

@main
struct FocusedVolumeApp: App {
    var body: some Scene { WindowGroup { VolumePages() } }
}

struct VolumePages: View {
    enum Page: Hashable { case timer, media }
    @State private var page = Page.timer
    @State private var backgroundRevision = 0
    @State private var mediaGeneration = 0
    @State private var reload = MediaReloadPolicy()
    @Environment(\.scenePhase) private var phase
    @Environment(\.isLuminanceReduced) private var dimmed

    var body: some View {
        TabView(selection: $page) {
            TimelineView(.periodic(from: Date(timeIntervalSince1970: 0), by: 1)) { tick in
                GeometryReader { geometry in
                    let layout = TimerFaceLayout(size: geometry.size)
                    ZStack {
                        RefreshableCompanionVolumeControl(
                            layout: layout, isFocused: page == .timer,
                            backgroundRevision: backgroundRevision,
                            diagnosticSnapshot: [:],
                            recordDiagnostic: { event, details in
                                print(event, details["call"] ?? "", details["controlID"] ?? "")
                            }
                        )
                        .position(layout.volumeCenter)
                        Text(tick.date, format: .dateTime.hour().minute().second())
                            .monospacedDigit()
                            .position(x: geometry.size.width / 2, y: geometry.size.height * 0.68)
                            .allowsHitTesting(false)
                    }
                }
                .ignoresSafeArea()
                .containerBackground(.black, for: .tabView)
            }
            .tag(Page.timer)
            NowPlayingView()
                .id(mediaGeneration)
                .containerBackground(.black, for: .tabView)
                .tag(Page.media)
        }
        .tabViewStyle(.page(indexDisplayMode: .automatic))
        .onAppear { checkWake() }
        .onChange(of: page) { _, new in
            if new == .media, reload.didSelectMedia() != nil { mediaGeneration &+= 1 }
        }
        .onChange(of: dimmed) { _, _ in checkWake() }
        .onChange(of: phase) { _, new in
            print("Scene", new)
            if new == .background {
                reload.didEnterBackground()
                backgroundRevision &+= 1
            }
            if new == .active, reload.didBecomeActive(mediaIsSelected: page == .media) != nil {
                mediaGeneration &+= 1
            }
            checkWake()
        }
    }

    private func checkWake() {
        if reload.displayChanged(isActive: phase == .active, isDimmed: dimmed,
                                 mediaIsSelected: page == .media) != nil {
            mediaGeneration &+= 1
        }
    }
}
