// SPDX-License-Identifier: MPL-2.0

#if !os(watchOS) || !targetEnvironment(simulator)
#error("The teaching face experiment is only for watchOS Simulator.")
#endif

import SwiftUI

/// Fixed inputs exercise the product view without a runtime session, haptics or playback.
private enum Scenario {
    static let arguments = ProcessInfo.processInfo.arguments

    static func value(_ flag: String) -> Int? {
        guard let index = arguments.firstIndex(of: flag), index + 1 < arguments.count else { return nil }
        return Int(arguments[index + 1])
    }

    static let start = Date()
    static let pose = Calendar.current.date(bySettingHour: 10, minute: value("--minute") ?? 12,
                                           second: value("--second") ?? 37, of: start) ?? start
    static let seconds = value("--left")
}

@MainActor
final class ExtendedRuntimeController: ObservableObject {
    enum Phase { case starting, running, expiring }
    let phase = Phase.running
    let isActive = !Scenario.arguments.contains("--stopped")
    let statusText = ""
    func actionTitle(hasClass: Bool) -> String { "Start session" }
    func start() {}
    func recordInterfaceEvent(_ event: String, details: [String: String]) {
        // Count native control creation and focus calls, without logging diagnostic identifiers.
        if ["volume_control_created", "volume_focus_call_returned", "volume_control_dismantled"].contains(event) {
            FileHandle.standardOutput.write(Data("FacePreview \(event)\n".utf8))
        }
    }
}

@MainActor
final class LandmarkController: ObservableObject {
    struct Configuration { let hapticsEnabled: Bool }
    let configuration = Configuration(hapticsEnabled: false)
    let isActive = Scenario.arguments.contains("--count")
    let startAngle = 0.75 * Double.pi
    func frame(at date: Date) -> (isVisible: Bool, progress: Double) { (isActive, 0.54) }
    func start(configuration: Configuration) {}
    func cancel() {}
}

struct ClassControlsView: View {
    let session: ExtendedRuntimeController
    let classStore: ClassStore
    let landmarks: LandmarkController
    let retireOldClass: () -> Bool
    var body: some View { Text("Visual fixture only") }
}

private struct SongLabel: View {
    let date: Date
    let remaining: Int?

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
                .foregroundStyle(remaining <= 10 ? Color(red: 1, green: 0.66, blue: 0.12) : .mint)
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

@main
struct FacePreview: App {
    @State private var page = 0
    @StateObject private var runtime = ExtendedRuntimeController()
    @StateObject private var count = LandmarkController()
    @StateObject private var classes: ClassStore

    init() {
        UserDefaults.standard.register(defaults: ["showRemainingMinutes": true])
        let store = ClassStore()
        _ = store.begin(at: Scenario.pose, scheduledStart: Scenario.pose.addingTimeInterval(-2400),
                        durationMinutes: 60)
        _classes = StateObject(wrappedValue: store)
    }

    var body: some Scene {
        WindowGroup {
            TabView(selection: $page) {
                TimelineView(.periodic(from: Scenario.start, by: 1)) { frame in
                    let tick = Scenario.arguments.contains("--run")
                        ? max(0, Int(frame.date.timeIntervalSince(Scenario.start))) : 0
                    let date = Scenario.pose.addingTimeInterval(Double(tick))
                    SharedClockPage(date: date, session: runtime, classStore: classes, landmarks: count,
                                    retireOldClass: { false }, crownIsActive: page == 0, volumeBackgroundRevision: 0)
                        .overlay {
                            SongLabel(date: date, remaining: Scenario.seconds.map { $0 - tick })
                        }
                }
                .tag(0)
                Text("Visual fixture only").tag(1)
            }
            .tabViewStyle(.page(indexDisplayMode: .automatic))
            .transformEnvironment(\.dynamicTypeSize) { size in
                if Scenario.arguments.contains("--maximum-text") { size = .accessibility5 }
            }
        }
    }
}
