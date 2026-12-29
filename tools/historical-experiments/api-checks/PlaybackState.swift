// SPDX-License-Identifier: MPL-2.0
import MediaPlayer
func inspectPublicPlaybackState() {
    let center = MPNowPlayingInfoCenter.default()
    center.playbackState = .playing
    _ = center.playbackState
}
