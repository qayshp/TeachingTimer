// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

/// The report builder, Watch requests, and iPhone inbox share the same limits
/// and window identifiers. The raw values are part of the report format.
enum DiagnosticReportFormat {
    static let maximumBytes = 2 * 1024 * 1024

    enum Source: String, CaseIterable, Codable, Sendable {
        case runtime, interface, landmarks
    }

    struct Event: Codable, Equatable, Sendable {
        let timestamp: Date
        let event: String
        let details: [String: String]
    }

    static func eventCountText(_ count: Int) -> String {
        count == 1 ? "1 event" : "\(count.formatted()) events"
    }

    enum Window: String, CaseIterable, Codable, Identifiable, Sendable {
        case lastTwoHours, lastDay, allRetained

        var id: String { rawValue }

        var title: String {
            switch self {
            case .lastTwoHours: "Last 2 hours"
            case .lastDay: "Last 24 hours"
            case .allRetained: "All retained events"
            }
        }

        func start(before cutoff: Date) -> Date? {
            switch self {
            case .lastTwoHours: cutoff.addingTimeInterval(-7_200)
            case .lastDay: cutoff.addingTimeInterval(-86_400)
            case .allRetained: nil
            }
        }
    }

    static func decoder() -> JSONDecoder {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let string = try decoder.singleValueContainer().decode(String.self)
            guard let date = parseDate(string) else {
                throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath,
                    debugDescription: "Invalid diagnostic date"))
            }
            return date
        }
        return decoder
    }

    static func validDate(_ value: Date) -> Bool {
        // Avoid nonfinite or unrepresentable ISO-8601 values without assuming
        // a correct wall clock. Dates from 0001 through 9999 are representable.
        (-62_135_596_800...253_402_300_799).contains(value.timeIntervalSince1970)
    }

    static func parseDate(_ value: String) -> Date? {
        guard value.utf8.count <= 40 else { return nil }
        let wholeSeconds = Date.ISO8601FormatStyle()
        let fractionalSeconds = Date.ISO8601FormatStyle(includingFractionalSeconds: true)
        guard let date = value.wholeMatch(of: wholeSeconds)?.output ?? value.wholeMatch(of: fractionalSeconds)?.output,
              validDate(date) else { return nil }
        return date
    }
}
