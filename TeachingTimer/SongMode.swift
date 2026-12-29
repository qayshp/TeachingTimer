// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

/// The phone owns consent. The only durable Watch Connectivity value is this setting.
enum SongMode: String, Codable, CaseIterable, Sendable {
    case off, onDemand, continuous

    static let contextKey = "song-mode-v1"
    static func received(_ context: [String: Any]) -> Self {
        (context[contextKey] as? String).flatMap(Self.init(rawValue:)) ?? .off
    }
}

struct SongAnswer: Codable {
    let mode: SongMode
    let sample: Sample

    static func decode(_ data: Data, for request: Request) -> Self? {
        guard data.count <= 1024,
              let answer = try? JSONDecoder().decode(Self.self, from: data),
              answer.sample.request == request, answer.sample.source == .music else { return nil }
        return answer
    }
}
