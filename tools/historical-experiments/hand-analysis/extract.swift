// SPDX-License-Identifier: MPL-2.0
import Foundation
import AVFoundation
import ImageIO
import UniformTypeIdentifiers
let asset = AVURLAsset(url: URL(fileURLWithPath: CommandLine.arguments[1]))
let generator = AVAssetImageGenerator(asset: asset)
generator.requestedTimeToleranceBefore = .zero
generator.requestedTimeToleranceAfter = .zero
for value in CommandLine.arguments.dropFirst(2) {
    let time = CMTime(seconds: Double(value)!, preferredTimescale: 600)
    let (image, actual) = try await generator.image(at: time)
    let out = URL(fileURLWithPath: CommandLine.arguments[1] + "-" + value + ".png")
    let dest = CGImageDestinationCreateWithURL(out as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dest,image,nil);CGImageDestinationFinalize(dest)
    print(out.path,CMTimeGetSeconds(actual))
}
