// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import CoreGraphics
import Foundation
import ImageIO

/// Upper-left pixel coordinates. A profile never rescales or searches for a ring.
struct Profile {
    let width, height: Int
    let x, y, scale: Double
    let timer: Bool

    static let profiles = [
        "timer40": Profile(width: 324, height: 394, x: 162, y: 134, scale: 1, timer: true),
        "hubTimer40": Profile(width: 482, height: 678, x: 241, y: 280.7, scale: 0.926, timer: true),
        "hubProbe40": Profile(width: 600, height: 600, x: 300, y: 298, scale: 0.926, timer: false),
        "hubProbe40Compact": Profile(width: 482, height: 678, x: 241, y: 325, scale: 0.926, timer: false),
        "probe44": Profile(width: 368, height: 448, x: 184, y: 219, scale: 1, timer: false),
        "probe44Compact": Profile(width: 368, height: 448, x: 184, y: 212, scale: 1, timer: false),
    ]
}

enum Tone: String {
    case black, track, gray, green, blue, other

    init(_ p: UnsafePointer<UInt8>) {
        let r = Int(p[0]), g = Int(p[1]), b = Int(p[2])
        let high = max(r, g, b)
        if p[3] != 255 { self = .other }
        else if high <= 18 { self = .black }
        else if high - min(r, g, b) <= 18, (29...79).contains(high) { self = .track }
        else if high - min(r, g, b) <= 18, (115...203).contains(high) { self = .gray }
        else if g >= 145, g - r >= 60, g - b >= 55 { self = .green }
        else if b >= 125, b - g >= 40, g - r >= 42 { self = .blue }
        else { self = .other }
    }
}

struct Reading: Encodable {
    let index: Int
    var status = "rejected"
    var reason: String?
    var color, speakerColor: String?
    var visibleBins: Int?
    var arcLowerPercent, arcUpperPercent: Int?
}

struct Ring {
    let p: Profile
    let data: UnsafePointer<UInt8>

    func tone(_ dx: Double, _ dy: Double) -> Tone {
        let x = Int(p.x + dx * p.scale), y = Int(p.y + dy * p.scale)
        return Tone(data + (y * p.width + x) * 4)
    }

    func sample(_ bin: Int, _ radius: Double) -> Tone {
        let angle = (Double(bin) + 0.5) * .pi / 60
        return tone(radius * sin(angle), -radius * cos(angle))
    }

    // Match the body and black cutouts of the speaker. The muted-looking
    // version has no waves and shifts the body roughly eight pixels right.
    func speaker() -> Tone? {
        let color = tone(-5, 0)
        guard color == .gray || color == .green else { return nil }
        let size = color == .green ? 1.25 : 1.0
        let body = [(-17.0, 0.0), (-13, 0), (-8, 0), (-4, -11), (-4, 11), (-2, -7), (-2, 7)]
        let cutouts = [(-14.0, -10.0), (-14, 10), (3, 0), (3, -9), (3, 9)]
        let matches = [0.0, 8].contains { offset in
            func at(_ point: (Double, Double)) -> Tone {
                tone((point.0 + offset) * size, point.1 * size)
            }
            return body.allSatisfy { at($0) == color } && cutouts.allSatisfy { at($0) == .black }
        }
        guard matches, (0..<120).filter({ sample($0, 27 * size) == .black }).count >= 90 else { return nil }
        return color
    }

    func binTone(_ bin: Int, radius: Double) -> Tone? {
        // A passing hand or large patch usually lights a flank as well.
        guard sample(bin, radius - 5) == .black, sample(bin, radius + 5) == .black else { return nil }
        let mid = sample(bin, radius)
        guard mid != .other, mid != .black,
              sample(bin, radius + 1) == mid, sample(bin, radius - 1) == mid else { return nil }
        return mid
    }

    func read(_ index: Int) -> Reading {
        guard let glyph = speaker() else { return Reading(index: index, reason: "speaker") }
        let radius = glyph == .green ? 46.875 : 37.5
        // Omit the timer's refresh button and two possible rounded start-cap bins.
        let bins = (0..<118).filter { !p.timer || !(33..<48).contains($0) }
        let samples = bins.compactMap { bin in binTone(bin, radius: radius).map { (bin, $0) } }
        let filled = samples.filter { $0.1 != .track }
        let track = samples.filter { $0.1 == .track }
        let colors = Set(filled.map { $0.1 })
        var result = Reading(index: index, speakerColor: glyph.rawValue, visibleBins: samples.count)
        guard samples.count * 100 >= bins.count * 50 else {
            result.reason = "ring"
            return result
        }
        guard colors.count <= 1, colors.allSatisfy({ ($0 == .green) == (glyph == .green) }) else {
            result.reason = "inconsistent_color"
            return result
        }
        result.color = colors.first?.rawValue ?? Tone.track.rawValue
        guard samples.count * 100 >= bins.count * 80,
              let first = samples.first, first.0 <= 2,
              let last = samples.last, last.0 >= 115 else {
            result.status = "obscured"
            result.reason = "coverage"
            return result
        }
        guard let end = filled.last?.0 else {
            result.status = "trackOnly"
            return result
        }
        guard let start = track.first?.0 else {
            result.status = "solid"
            return result
        }
        guard end < start else {
            result.reason = "disconnected_arc"
            return result
        }
        guard filled.count >= 3, track.count >= 3, start - end <= 5 else {
            result.status = "obscured"
            result.reason = "endpoint"
            return result
        }
        // Conservative two-bin allowance for rounded caps and sampling. Round
        // bounds outward to 5 percentage points. This is a visible arc only.
        result.status = "bounded"
        let margin = 2, binsPerFivePercent = 6
        let lower = end - margin, upper = start + 1 + margin
        result.arcLowerPercent = max(0, lower / binsPerFivePercent * 5)
        result.arcUpperPercent = min(100, (upper + binsPerFivePercent - 1) / binsPerFivePercent * 5)
        return result
    }
}

func inspect(_ file: String, profile p: Profile, index: Int) -> Reading {
    let url = URL(fileURLWithPath: file)
    guard let attributes = try? url.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
          attributes.isRegularFile == true, let size = attributes.fileSize, (1...8_388_608).contains(size),
          let contents = try? Data(contentsOf: url),
          let src = CGImageSourceCreateWithData(contents as CFData, nil),
          CGImageSourceGetType(src) as String? == "public.png", CGImageSourceGetCount(src) == 1,
          let info = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any],
          (info[kCGImagePropertyOrientation] as? Int ?? 1) == 1,
          info[kCGImagePropertyPixelWidth] as? Int == p.width,
          info[kCGImagePropertyPixelHeight] as? Int == p.height else {
        return Reading(index: index, reason: "format_or_geometry")
    }
    guard let image = CGImageSourceCreateImageAtIndex(src, 0, nil),
          CGImageSourceGetStatusAtIndex(src, 0) == .statusComplete,
          let space = CGColorSpace(name: CGColorSpace.sRGB),
          let context = CGContext(data: nil, width: p.width, height: p.height, bitsPerComponent: 8,
                                  bytesPerRow: p.width * 4, space: space,
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
          let bytes = context.data else {
        return Reading(index: index, reason: "decode")
    }
    context.draw(image, in: CGRect(x: 0, y: 0, width: p.width, height: p.height))
    return withExtendedLifetime(context) {
        Ring(p: p, data: bytes.assumingMemoryBound(to: UInt8.self)).read(index)
    }
}

let args = CommandLine.arguments
guard args.count >= 3, let profile = Profile.profiles[args[1]] else {
    let names = Profile.profiles.keys.sorted().joined(separator: "|")
    FileHandle.standardError.write(Data("Usage: VolumePixels (\(names)) FRAME.png [...]\n".utf8))
    exit(2)
}
let readings = args.dropFirst(2).enumerated().map { index, file in
    autoreleasepool { inspect(file, profile: profile, index: index) }
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.sortedKeys]
FileHandle.standardOutput.write(try encoder.encode(readings))
print()
exit(readings.contains { $0.status != "bounded" } ? 1 : 0)
