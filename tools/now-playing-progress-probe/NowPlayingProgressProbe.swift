// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.
import OSLog
import SwiftUI
import WatchKit

@main
struct NowPlayingProgressProbe: App {
    var body: some Scene {
        WindowGroup {
            if ProcessInfo.processInfo.arguments.contains("--trace-progress") {
                TracedProgressView()
            } else {
                NowPlayingView()
            }
        }
    }
}

private struct TracedProgressView: View {
    @Environment(\.scenePhase) private var phase
    @Environment(\.isLuminanceReduced) private var dimmed
    private let signposter = OSSignposter(
        subsystem: "net.qays.TeachingTimer.NowPlayingProgressProbe", category: "Progress"
    )

    var body: some View {
        NowPlayingView()
            .onAppear {
                signposter.emitEvent("Appear", "phase=\(String(describing: phase), privacy: .public) dimmed=\(dimmed)")
            }
            .onDisappear { signposter.emitEvent("Disappear") }
            .onChange(of: phase) { _, value in
                signposter.emitEvent("Scene", "phase=\(String(describing: value), privacy: .public)")
            }
            .onChange(of: dimmed) { _, value in
                signposter.emitEvent("Luminance", "dimmed=\(value)")
            }
    }
}
