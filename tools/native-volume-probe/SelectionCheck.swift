// SPDX-License-Identifier: MPL-2.0
// Separate timeline host using the unchanged Watch page and adapter.
// The sequence only changes selection. It never starts a class, Count or runtime.
#if !targetEnvironment(simulator)
#error("Simulator only")
#endif
import SwiftUI
import WatchKit

struct SelectionView: View {
    enum Page: String, Hashable { case classProgress, nowPlaying }
    @ObservedObject var session: ExtendedRuntimeController
    @StateObject private var classStore = ClassStore()
    @StateObject private var landmarks = LandmarkController()
    @State private var page: Page = .classProgress
    @State private var mediaViewGeneration = 0
    @State private var mediaReloadPolicy = MediaReloadPolicy()
    @Environment(\.scenePhase) private var phase
    private static let clockTimelineAnchor = Date(timeIntervalSince1970: 0)

    func record(_ event: String, _ details: [String: String] = [:]) {
        var fields = details
        fields["selectedPage"] = page.rawValue
        fields["scenePhase"] = String(describing: phase)
        fields["mediaGeneration"] = String(mediaViewGeneration)
        fields["wallEpoch"] = String(Date.now.timeIntervalSince1970)
        session.recordInterfaceEvent(event, details: fields)
    }

    var body: some View {
        TabView(selection: $page) {
            TimelineView(.periodic(from: Self.clockTimelineAnchor, by: 1)) { context in
                SharedClockPage(date: context.date, session: session,
                                classStore: classStore, landmarks: landmarks,
                                retireOldClass: { false },
                                crownIsActive: page == .classProgress, volumeBackgroundRevision: 0)
            }
            .onAppear { record("page_appeared", ["observedPage": "classProgress"]) }
            .onDisappear { record("page_disappeared", ["observedPage": "classProgress"]) }
            .tag(Page.classProgress)
            NowPlayingView()
                .id(mediaViewGeneration)
                .containerBackground(.black, for: .tabView)
                .onAppear { record("page_appeared", ["observedPage": "nowPlaying"]) }
                .onDisappear { record("page_disappeared", ["observedPage": "nowPlaying"]) }
                .tag(Page.nowPlaying)
        }
        .tabViewStyle(.page(indexDisplayMode: .automatic))
        .onChange(of: page) { old, new in
            record("page_selection_changed", ["previousPage": old.rawValue])
            if new == .nowPlaying, let reason = mediaReloadPolicy.didSelectMedia() {
                mediaViewGeneration &+= 1
                record("media_reload_requested", ["source": reason.rawValue])
            }
        }
        .task {
            let arguments = ProcessInfo.processInfo.arguments
            guard let index = arguments.firstIndex(of: "--trial"), index + 1 < arguments.count,
                  let id = UUID(uuidString: arguments[index + 1]) else { return }
            let serial = id.uuidString
            record("selection_test_begin", ["serial": serial])
            do {
                try await Task.sleep(for: .seconds(2))
                let dwell = [600, 200, 1_200, 100, 200, 600, 100, 1_200, 1_200, 100, 600, 200]
                for (i, delay) in dwell.enumerated() {
                    record("synthetic_media", ["trial": String(i + 1), "dwellMS": String(delay)])
                    page = .nowPlaying
                    try await Task.sleep(for: .milliseconds(delay))
                    record("synthetic_timer", ["trial": String(i + 1)])
                    page = .classProgress
                    try await Task.sleep(for: .milliseconds(450 + (i % 3) * 110))
                }
                record("selection_test_finished", ["serial": serial])
            } catch {
                record("selection_test_cancelled", ["serial": serial])
            }
        }
    }
}

@main struct SelectionCheckApp: App {
    @StateObject private var session = ExtendedRuntimeController()
    var body: some Scene { WindowGroup { SelectionView(session: session) } }
}
