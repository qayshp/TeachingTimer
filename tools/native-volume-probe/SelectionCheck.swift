// SPDX-License-Identifier: MPL-2.0
// Separate timeline host using the unchanged Watch page and adapter.
// The host changes page selection and optionally the background revision. It never starts a class, Count or runtime.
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
    @State private var backgroundRevision = 0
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

    // Wait for the real delayed request, not an estimate from the setup timer.
    // The ordinary journal snapshot includes events still pending a disk flush.
    @MainActor
    private func awaitRefocus(serial: String, generation: Int) async throws {
        try await Task.sleep(for: .seconds(1))
        for _ in 0..<50 {
            let events = await session.diagnosticSnapshots().runtime.events
            if let start = events.lastIndex(where: {
                $0.event == "selection_test_begin" && $0.details["serial"] == serial
            }), events[start...].contains(where: {
                $0.event == "volume_focus_requested" && $0.details["source"] == "refocus" &&
                $0.details["requestedFocus"] == "true" &&
                $0.details["volumeRequestGeneration"] == String(generation)
            }) { return }
            try await Task.sleep(for: .milliseconds(10))
        }
        throw CancellationError()
    }

    var body: some View {
        TabView(selection: $page) {
            TimelineView(.periodic(from: Self.clockTimelineAnchor, by: 1)) { context in
                SharedClockPage(date: context.date, session: session,
                                classStore: classStore, landmarks: landmarks,
                                retireOldClass: { false },
                                crownIsActive: page == .classProgress, volumeBackgroundRevision: backgroundRevision)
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
            let cancellation = arguments.contains("--cancel-refocus")
            record("selection_test_begin", ["serial": serial, "cancellation": String(cancellation)])
            do {
                try await Task.sleep(for: .seconds(2))
                let dwell = cancellation ? [100, 400, 400, 100] :
                    [600, 200, 1_200, 100, 200, 600, 100, 1_200, 1_200, 100, 600, 200]
                for (i, delay) in dwell.enumerated() {
                    if cancellation {
                        record("synthetic_revision", ["trial": String(i + 1)])
                        backgroundRevision += 1
                        try await awaitRefocus(serial: serial, generation: i + 2)
                    }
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
