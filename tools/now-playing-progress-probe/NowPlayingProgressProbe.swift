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
#if targetEnvironment(simulator)
                let arguments = ProcessInfo.processInfo.arguments
                if arguments.contains("--lab-tick") || arguments.contains("--lab-remount") {
                    HostLab(renew: arguments.contains("--lab-remount"))
                } else {
                    NowPlayingView()
                }
#else
                NowPlayingView()
#endif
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

#if targetEnvironment(simulator)
/// Compare an unrelated, continuous host update with a single, intentional change of identity.
/// Keep the tick visible and out of the measured ring. No playback or fake progress input.
private struct HostLab: View {
    let renew: Bool
    @State private var revision = 0

    var body: some View {
        NowPlayingView()
            .id(renew ? revision : 0)
            .overlay(alignment: .topLeading) {
                Circle()
                    .fill(revision.isMultiple(of: 2) ? Color.yellow : Color.cyan)
                    .frame(width: 5, height: 5)
                    .padding(.leading, 20)
                    .allowsHitTesting(false)
                    .accessibilityHidden(true)
            }
            .task {
                do {
                    if renew {
                        try await Task.sleep(for: .seconds(28))
                        revision = 1
                    } else {
                        for _ in 0..<60 {
                            try await Task.sleep(for: .seconds(1))
                            revision += 1
                        }
                    }
                } catch {
                    // SwiftUI cancelled the task on exit.
                }
            }
    }
}
#endif
