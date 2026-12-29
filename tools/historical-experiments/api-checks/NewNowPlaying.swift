// SPDX-License-Identifier: MPL-2.0
import Foundation
import Observation
import NowPlaying

@available(watchOS 27.0, *)
@Observable @MainActor final class PublicLocalModel: MediaSessionRepresentable {
    let id = "local-silent-pcm-diagnostic"
    var playbackSnapshot: MediaPlaybackSnapshot? = .init(state: .playing(rate: 1), elapsedTime: 0, timestamp: Date())
    var content: (any MediaContentRepresentable)? {
        GenericContent(id: id, title: "Actual silent PCM player", type: .audio, duration: .finite(180), artwork: nil)
    }
    var commands: [MediaCommand] { [] }
}

@available(watchOS 27.0, *)
@MainActor func checkPublicLocalSession() async throws {
    let session = MediaSession(PublicLocalModel())
    try await session.requestToBecomeApplicationPrimary()
    _ = session.isApplicationPrimary
    _ = session.canBecomeApplicationPrimary
}
