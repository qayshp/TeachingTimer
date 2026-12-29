// SPDX-License-Identifier: MPL-2.0
import AVFoundation
func inspectPublicPlayer(_ url: URL) {
    let player = AVPlayer(url: url)
    player.play()
    _ = player.rate
    _ = player.timeControlStatus
    _ = player.currentTime()
}
