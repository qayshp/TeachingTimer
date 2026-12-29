// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import WatchKit

@main
struct FocusedVolumeApp: App {
    var body: some Scene { WindowGroup { VolumePages() } }
}

struct VolumePages: View {
    enum Page: Hashable { case timer, media }
    @Environment(\.scenePhase) private var phase
    @State private var page = Page.timer
    @State private var backgroundRevision = 0
    @State private var mediaGeneration = 0
    @State private var preparedRevision: Int?
    @State private var generation = 0

    private struct Setup: Equatable {
        let revision: Int
        let active: Bool
        let selected: Bool
    }

    var body: some View {
        let setup = Setup(revision: backgroundRevision, active: phase == .active, selected: page == .timer)
        TabView(selection: $page) {
            TimelineView(.periodic(from: Date(timeIntervalSince1970: 0), by: 1)) { tick in
                VStack(spacing: 18) {
                    if let preparedRevision {
                        CompanionVolumeControl(
                            isFocused: setup.selected && preparedRevision == setup.revision,
                            focusGeneration: generation,
                            diagnosticSnapshot: [:],
                            recordDiagnostic: { event, details in print(event, details) },
                            focusCallReturned: {}
                        )
                        .frame(width: 64, height: 28)
                        .contentShape(Rectangle())
                        .onTapGesture {
                            if setup.selected && preparedRevision == setup.revision { generation += 1 }
                        }
                    } else {
                        ProgressView()
                    }
                    Text(tick.date, format: .dateTime.hour().minute().second()).monospacedDigit()
                }
            }
            .tag(Page.timer)

            NowPlayingView()
                .id(mediaGeneration)
                .tag(Page.media)
        }
        .tabViewStyle(.page(indexDisplayMode: .automatic))
        .onChange(of: page) { _, new in
            if new == .media { mediaGeneration += 1 }
        }
        .onChange(of: phase) { _, new in
            if new == .background { backgroundRevision += 1 }
        }
        .task(id: setup) {
            guard setup.active, setup.selected, preparedRevision != setup.revision else { return }
            do { try await Task.sleep(for: .seconds(1)) }
            catch { return }
            guard !Task.isCancelled else { return }
            preparedRevision = setup.revision
            generation += 1
        }
    }
}
