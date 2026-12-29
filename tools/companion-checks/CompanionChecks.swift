// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import XCTest

@MainActor
final class CompanionChecks: XCTestCase {
    private let app = XCUIApplication(bundleIdentifier: "net.qays.TeachingTimer")

    private func launch() {
        continueAfterFailure = false
        app.launch()
        XCTAssertTrue(app.buttons["guide-before-class"].waitForExistence(timeout: 10))
    }

    // The runner seeds a report or changes appearance and text size between
    // cases. Finish with the app stopped before it changes the Simulator.
    private func stopForNextCase() {
        app.terminate()
        XCTAssertTrue(app.wait(for: .notRunning, timeout: 5))
    }

    private func capture(_ label: String) {
        let image = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        image.name = label
        image.lifetime = .keepAlways
        add(image)
    }

    private func reveal(_ element: XCUIElement) {
        for _ in 0..<5 {
            if element.exists && element.isHittable { return }
            app.swipeUp()
        }
        XCTAssertTrue(element.isHittable, "Couldn't reach \(element)")
    }

    private func checkText(_ phrase: String) {
        let text = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] %@", phrase)).firstMatch
        XCTAssertTrue(text.waitForExistence(timeout: 5), "Missing \(phrase)")
    }

    private func open(_ id: String, showing phrase: String, capture label: String) {
        let button = app.buttons[id]
        reveal(button)
        button.tap()
        checkText(phrase)
        capture(label)
    }

    private func back() {
        app.navigationBars.buttons.firstMatch.tap()
    }

    private func checkMailFallback(_ phrase: String) {
        let alert = app.alerts["Support"]
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        XCTAssertTrue(alert.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", phrase)).firstMatch.exists)
        capture("Mail fallback")
        alert.buttons["OK"].tap()
        XCTAssertTrue(alert.waitForNonExistence(timeout: 5))
    }

    private func checkSongCountdown(large: Bool = false) {
        let link = app.buttons["song-countdown-settings"]
        reveal(link)
        XCTAssertTrue(link.label.contains("Off"))
        link.tap()
        let enabled = app.switches["song-countdown-enabled"].firstMatch
        XCTAssertTrue(enabled.waitForExistence(timeout: 5))
        XCTAssertFalse(enabled.isEnabled)
        XCTAssertEqual(enabled.value as? String, "0")
        checkText("requires a paired iPhone")
        if large {
            reveal(app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'Turn off Show on Watch'")).firstMatch)
        } else {
            checkText("15 seconds")
        }
        capture(large ? "Song countdown large" : "Song countdown off")
        back()
    }

    func testGuides() {
        launch()
        capture("Home")
        open("guide-before-class", showing: "Check the display", capture: "Before class")
        open("guide-first-class", showing: "Check the start and finish", capture: "First class")
        back()
        back()
        open("guide-first-class", showing: "Read the clock", capture: "First class directly")
        back()
        open("guide-music", showing: "Test from your teaching spot", capture: "Music")
        back()
        open("guide-teaching-face", showing: "Top left", capture: "Utility")
        back()
        checkSongCountdown()
        open("support-diagnostics", showing: "Include", capture: "Diagnostics")
        XCTAssertFalse(app.buttons["Get diagnostics from Watch"].isEnabled)
        XCTAssertFalse(app.buttons["Email support"].exists)
        app.buttons["Connection details"].tap()
        checkText("Connection checked")
        capture("Connection details")
        back()
        open("About & privacy", showing: "No account", capture: "Privacy")
        back()
        reveal(app.buttons["Contact support"])
        app.buttons["Contact support"].tap()
        checkMailFallback("teachingtimer@qays.net")
        stopForNextCase()
    }

    func testSavedReport() {
        launch()
        let home = app.buttons["support-diagnostics"]
        XCTAssertTrue(home.waitForExistence(timeout: 5))
        XCTAssertTrue(home.label.contains("Saved report"))
        capture("Report on Home")
        home.tap()
        // The runner seeds a synthetic build that can never be a shipping version.
        checkText("Watch build UI-FIXTURE")
        checkText("4 events")
        let mail = app.buttons["Email support"]
        XCTAssertTrue(mail.waitForExistence(timeout: 5))
        capture("Report")
        mail.tap()
        checkMailFallback("share the saved report")
        // Hit the center of the row, where tapping outside the label used to fail.
        app.buttons["Report options"].coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        let delete = app.buttons["Delete received report"]
        XCTAssertTrue(delete.waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Export received report'")).firstMatch.exists)
        capture("Report options")
        delete.tap()
        app.buttons["Delete report"].firstMatch.tap()
        XCTAssertTrue(mail.waitForNonExistence(timeout: 5))
        back()
        XCTAssertTrue(home.waitForExistence(timeout: 5))
        XCTAssertFalse(home.label.contains("Saved report"))
        stopForNextCase()
    }

    func testLargeType() {
        launch()
        capture("Home large")
        open("guide-teaching-face", showing: "Utility", capture: "Utility large")
        reveal(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Bottom'")).firstMatch)
        capture("Slots large")
        back()
        checkSongCountdown(large: true)
        let diagnostics = app.buttons["support-diagnostics"]
        reveal(diagnostics)
        diagnostics.tap()
        XCTAssertTrue(app.navigationBars["Diagnostics"].waitForExistence(timeout: 5))
        capture("Diagnostics large")
    }
}
