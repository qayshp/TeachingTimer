// SPDX-License-Identifier: MPL-2.0
import MediaPlayer
import AVFoundation
func inspectPublicNowPlayingSession(_ player: AVPlayer) {
    let session = MPNowPlayingSession(players: [player])
    session.automaticallyPublishesNowPlayingInfo = true
}
