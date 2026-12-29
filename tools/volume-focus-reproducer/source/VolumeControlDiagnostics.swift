// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

// Same supersession guard as the original. Omit journal storage and timing.
@MainActor
final class VolumeControlDiagnostics {
    struct Request {
        let id = UUID()
        let focused: Bool
    }

    var lastViewSnapshot: [String: String] = [:]
    private var latest: UUID?
    private var dismantled = false
    private let record: (String, [String: String]) -> Void

    init(record: @escaping (String, [String: String]) -> Void) { self.record = record }
    func created() { record("created", [:]) }
    func removed() {
        dismantled = true
        record("removed", [:])
    }
    func requested(_ focused: Bool, source: String, settlingSeconds: Double = 0) -> Request {
        let request = Request(focused: focused)
        latest = request.id
        record(source, ["delay": String(settlingSeconds)])
        return request
    }
    func canInvoke(_ request: Request) -> Bool { !dismantled && latest == request.id }
    func willInvoke(_ request: Request) { record(request.focused ? "focus" : "resignFocus", [:]) }
    func didReturn(_ request: Request) { record("returned", [:]) }
    func skipped(_ request: Request) { record("skipped", [:]) }
}
