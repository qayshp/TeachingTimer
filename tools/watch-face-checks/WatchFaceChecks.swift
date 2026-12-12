// SPDX-License-Identifier: MPL-2.0
import XCTest

@MainActor
final class WatchFaceChecks: XCTestCase {
    private let app = XCUIApplication(bundleIdentifier: "com.qayshp.TeachingTimer")

    private var count: XCUIElement { app.buttons["metronome-toggle"] }
    private var session: XCUIElement { app.buttons["runtime-toggle"] }

    private func launch(_ arguments: [String] = []) {
        app.launchArguments = ["-countVibrationsEnabled", "NO", "-showRemainingMinutes", "NO"] + arguments
        app.launch()
        XCTAssertTrue(count.waitForExistence(timeout: 10), "Seed a saved class with a stopped session before running.")
    }

    private func checkCount(label: String, value: String) {
        XCTAssertTrue(count.wait(for: \.label, toEqual: label, timeout: 5))
        XCTAssertEqual(count.value as? String, value)
        XCTAssertTrue(count.isHittable)
        XCTAssertTrue(session.isHittable)
        XCTAssertEqual(session.label, "Start session")
        XCTAssertFalse(count.frame.intersects(session.frame), "The adjacent actions must be independently tappable.")
    }

    func testAccessibleActions() {
        continueAfterFailure = false
        for arguments in [[], ["--maximum-text"]] {
            launch(arguments)
            checkCount(label: "Start one-minute count", value: "Ready")
            count.tap()
            checkCount(label: "Stop count", value: "Visual count")
            let volume = app.buttons["iPhone playback volume"]
            let volumeReady = XCTNSPredicateExpectation(
                predicate: NSPredicate(format: "exists == true AND hittable == true AND value != %@",
                                       "Preparing volume control"),
                object: volume
            )
            wait(for: [volumeReady], timeout: 5)
            volume.tap()
            let refreshRequested = XCTNSPredicateExpectation(
                predicate: NSPredicate(format: "value == %@", "Refresh requested"),
                object: volume
            )
            wait(for: [refreshRequested], timeout: 5)
            checkCount(label: "Stop count", value: "Visual count")
            count.tap()
            checkCount(label: "Start one-minute count", value: "Ready")
            app.terminate()
        }
    }

    // Runs only on the visual comparison copy prepared by compare.py.
    func testHandPositions() {
        continueAfterFailure = false
        for variant in ["original", "two-line"] {
            for (position, second) in [("clear", 50), ("across-count", 34), ("across-session", 26)] {
                launch(["--maximum-text", "--face-layout-" + variant, "--face-hands-" + position])
                let seconds = app.descendants(matching: .any).matching(
                    NSPredicate(format: "label == %@ AND value == %@", "Seconds hand", "\(second) seconds")
                ).firstMatch
                XCTAssertTrue(seconds.waitForExistence(timeout: 5), "The visual clock must match the requested pose.")
                checkCount(label: "Start one-minute count", value: "Ready")
                attach("\(variant)-\(position)-ready")
                count.tap()
                checkCount(label: "Stop count", value: "Visual count")
                attach("\(variant)-\(position)-counting")
                count.tap()
                app.terminate()
            }
        }
    }

    private func attach(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
