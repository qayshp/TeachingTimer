// SPDX-License-Identifier: MPL-2.0
import XCTest

final class AXWatch: XCTestCase {
    @MainActor func testControls() throws {
        let app = XCUIApplication(bundleIdentifier: "com.qayshp.TeachingTimer")
        app.launch()
        let count = app.buttons["metronome-toggle"]
        XCTAssertTrue(count.waitForExistence(timeout: 20))
        print("CONTROL", count.label, count.value ?? "none", count.isHittable)
        XCTAssertEqual(count.label, "Start one-minute count")
        XCTAssertEqual(count.value as? String, "Ready")
        let start = app.buttons["runtime-toggle"]
        XCTAssertEqual(start.label, "Start session")
        count.tap()
        let stopped = app.buttons["metronome-toggle"]
        XCTAssertTrue(stopped.wait(for: \.label, toEqual: "Stop count", timeout: 5))
        print("COUNTING", stopped.label, stopped.value ?? "none")
        XCTAssertEqual(stopped.value as? String, "Visual count")
        stopped.tap()
        XCTAssertTrue(count.wait(for: \.label, toEqual: "Start one-minute count", timeout: 5))
    }
}
