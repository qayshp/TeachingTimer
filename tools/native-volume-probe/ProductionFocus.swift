// SPDX-License-Identifier: MPL-2.0
import XCTest

#if !targetEnvironment(simulator)
#error("The Class and swipe test is Simulator only.")
#endif

@MainActor
final class MediaSnapshots: XCTestCase {
    private let app = XCUIApplication(bundleIdentifier: "com.qayshp.TeachingTimer")
    private var options: XCUIElement { app.buttons["class-options"] }
    private var volume: XCUIElement { app.buttons["iPhone playback volume"] }

    private func requireTimer() {
        XCTAssertEqual(app.state, .runningForeground)
        XCTAssertTrue(options.waitForExistence(timeout: 5))
        XCTAssertTrue(options.wait(for: \.isHittable, toEqual: true, timeout: 5))
        XCTAssertTrue(app.buttons["class-start"].isHittable)
        XCTAssertTrue(volume.isHittable)
    }

    private func dismissDraft() {
        options.tap()
        let cancel = app.buttons["Cancel"]
        XCTAssertTrue(cancel.waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons["confirm-class"].exists)
        cancel.tap()
        requireTimer()
    }

    private func roundTrip() {
        app.swipeLeft()
        XCTAssertTrue(options.wait(for: \.isHittable, toEqual: false, timeout: 5))
        XCTAssertEqual(app.state, .runningForeground)
        app.swipeRight()
        requireTimer()
    }

    func testClassAndSwipes() async throws {
        continueAfterFailure = false
        app.launchArguments = ["--show-progress"]
        app.launch()
        defer { app.terminate() }
        requireTimer()
        let ready = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "value != %@", "Preparing volume control"), object: volume
        )
        await fulfillment(of: [ready], timeout: 6)
        dismissDraft()
        for _ in 0..<3 { roundTrip() }
        volume.tap()
        for _ in 0..<3 { roundTrip() }
        dismissDraft()
        try await Task.sleep(for: .seconds(1))
    }
}
