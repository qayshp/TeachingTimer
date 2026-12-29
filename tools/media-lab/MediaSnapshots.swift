// SPDX-License-Identifier: MPL-2.0
import XCTest

#if !targetEnvironment(simulator)
#error("These tests may only launch disposable Watch Simulator probes.")
#endif

@MainActor
final class MediaSnapshots: XCTestCase {
    private struct Row: Encodable {
        let type: UInt
        let rect: [Double]
        let label: String?
        let numericValue: String?
        let hasOtherValue: Bool
    }

    private struct Capture: Encodable {
        let index: Int
        let started: Double
        let read: Double
        let ended: Double
        let rows: [Row]
    }

    private func capture(_ app: XCUIApplication, index: Int) throws {
        XCTAssertEqual(app.state, .runningForeground)
        let start = Date().timeIntervalSince1970
        let tree = try app.snapshot()
        let read = Date().timeIntervalSince1970
        let screenshot = XCUIScreen.main.screenshot()
        let end = Date().timeIntervalSince1970
        var rows: [Row] = []
        func visit(_ node: any XCUIElementSnapshot) {
            let frame = node.frame
            // Only categorical control names and numeric values belong in the summary.
            let labels = ["play", "pause", "volume", "elapsed time", "remaining time", "progress"]
            let raw = (node.value as? String) ?? (node.value as? NSNumber)?.stringValue
            let value = raw.flatMap { s -> String? in
                let valid = CharacterSet(charactersIn: "0123456789.:,% +-−")
                return s.count <= 24 && s.unicodeScalars.allSatisfy(valid.contains) ? s : nil
            }
            let xywh = [frame.minX, frame.minY, frame.width, frame.height].map { Double($0) }
            rows.append(Row(type: node.elementType.rawValue, rect: xywh.allSatisfy(\.isFinite) ? xywh : [],
                            label: labels.first { $0 == node.label.lowercased() },
                            numericValue: value, hasOtherValue: value == nil && node.value != nil))
            node.children.forEach { visit($0) }
        }
        visit(tree)
        let sample = Capture(index: index, started: start, read: read, ended: end, rows: rows)
        let json = XCTAttachment(data: try JSONEncoder().encode(sample), uniformTypeIdentifier: "public.json")
        let png = XCTAttachment(screenshot: screenshot)
        for attachment in [json, png] {
            attachment.name = "sample-\(index)-" + (attachment === json ? "values" : "screen")
            attachment.lifetime = .keepAlways
            add(attachment)
        }
    }

    private func observe(_ app: XCUIApplication, at offsets: [Double]) async throws {
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 10))
        let start = ProcessInfo.processInfo.systemUptime
        for (index, offset) in offsets.enumerated() {
            let delay = start + offset - ProcessInfo.processInfo.systemUptime
            if delay > 0 { try await Task.sleep(for: .seconds(delay)) }
            try capture(app, index: index)
        }
    }

    func testVolume() async throws {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "net.qays.TeachingTimer.VolumeProbe")
        app.launchArguments = ["--retain", "--isolated", "--class-first"]
        try await observe(app, at: [1, 11, 21])
    }

    func testBareControls() async throws { try await controls("net.qays.TeachingTimer.NowPlayingProgressProbe") }
    func testSystemControls() async throws { try await controls("com.apple.NanoNowPlaying") }
    func testTeachingControls() async throws { try await controls("com.qayshp.TeachingTimer") }

    func testDelayedControls() async throws {
        try await controls("net.qays.TeachingTimer.NowPlayingProgressProbe", delay: 14)
    }
    func testLongerControls() async throws {
        try await controls("net.qays.TeachingTimer.NowPlayingProgressProbe", delay: 14, hold: 8)
    }
    func testLongerReference() async throws {
        try await controls("com.apple.NanoNowPlaying", delay: 14, hold: 8)
    }

    private func controls(_ host: String, delay: Double = 0, hold: Double = 1) async throws {
        continueAfterFailure = false
        let audio = XCUIApplication(bundleIdentifier: "net.qays.TeachingTimer.WatchAudioProbe")
        audio.launchArguments = ["--autoplay", "--progress-arm", "baseline", "--playback-limit-seconds",
                                 "65", "--explicit-playback-state"]
        audio.launch()
        defer { audio.terminate() }
        if delay > 0 { try await Task.sleep(for: .seconds(delay)) }
        let app = XCUIApplication(bundleIdentifier: host)
        if host == "com.qayshp.TeachingTimer" { app.launchArguments = ["--show-now-playing"] }
        try await observe(app, at: [1, 12, 23])

        func tap(_ label: String) throws {
            // Affect only the known synthetic player's foreground transport on a lab Watch.
            let title = NSPredicate(format: "label CONTAINS %@", "Silent Watch PCM")
            let candidates = app.buttons.matching(NSPredicate(format: "label == %@", label))
            guard app.state == .runningForeground, candidates.count == 1,
                  app.descendants(matching: .any).matching(title).firstMatch.exists,
                  candidates.firstMatch.isHittable else {
                XCTFail("Missing the known fixture or its unique transport button")
                return
            }
            candidates.firstMatch.tap()
        }
        try await Task.sleep(for: .seconds(2))
        try tap("Pause")
        try await Task.sleep(for: .seconds(2))
        try capture(app, index: 3)
        try await Task.sleep(for: .seconds(hold))
        try tap("Play")
        for (index, delay) in [2, 11, 11].enumerated() {
            try await Task.sleep(for: .seconds(delay))
            try capture(app, index: index + 4)
        }
        try await Task.sleep(for: .seconds(2))
    }

    func testBareSeek() async throws { try await playback("seek", explicit: false) }
    func testBarePlaying() async throws { try await playback("baseline") }
    func testBarePlayingSeek() async throws { try await playback("seek") }
    func testBarePlayingUpdate() async throws { try await playback("single") }
    func testHostTick() async throws { try await playback("baseline", arguments: ["--lab-tick"]) }
    func testHostRemount() async throws { try await playback("baseline", arguments: ["--lab-remount"]) }
    func testHostTrace() async throws { try await playback("baseline", arguments: ["--trace-progress"]) }
    func testTeaching() async throws {
        try await playback("baseline", teaching: true, arguments: ["--show-now-playing"])
    }
    func testBareHalf() async throws { try await playback("half") }
    func testSystemHalf() async throws { try await playback("half", system: true) }
    func testBareLateHalf() async throws { try await playback("half", delay: 14) }
    func testBareLateFast() async throws { try await playback("fast", delay: 14) }
    func testSystemLateFast() async throws { try await playback("fast", system: true, delay: 14) }
    func testTeachingLateFast() async throws {
        try await playback("fast", delay: 14, teaching: true, arguments: ["--show-now-playing"])
    }
    func testBareLateSeek() async throws { try await playback("seek", delay: 14) }
    func testSystemLateSeek() async throws { try await playback("seek", system: true, delay: 14) }
    func testSystemPlaying() async throws { try await playback("baseline", system: true) }
    func testSystemPlayingSeek() async throws { try await playback("seek", system: true) }

    private func playback(_ arm: String, explicit: Bool = true, system: Bool = false,
                          delay: Double = 0, teaching: Bool = false,
                          arguments: [String] = []) async throws {
        continueAfterFailure = false
        let audio = XCUIApplication(bundleIdentifier: "net.qays.TeachingTimer.WatchAudioProbe")
        audio.launchArguments = ["--autoplay", "--progress-arm", arm, "--playback-limit-seconds", "65"]
        if explicit { audio.launchArguments.append("--explicit-playback-state") }
        audio.launch()
        defer { audio.terminate() }
        let host = system ? "com.apple.NanoNowPlaying" : "net.qays.TeachingTimer.NowPlayingProgressProbe"
        if delay > 0 { try await Task.sleep(for: .seconds(delay)) }
        let offsets: [Double] = delay > 0 ? [1, 5, 9, 18, 29, 40] : [1, 12, 23, 32, 43, 54]
        let app = XCUIApplication(bundleIdentifier: teaching ? "com.qayshp.TeachingTimer" : host)
        app.launchArguments = arguments
        try await observe(app, at: offsets)
        // Leave a player heartbeat after the final screenshot to bound its position.
        try await Task.sleep(for: .seconds(2))
    }
}
