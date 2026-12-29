// SPDX-License-Identifier: MPL-2.0
import CoreGraphics
import Foundation
import ImageIO

/// All geometry is calibrated in pixels measured from the upper left, with no scaling.
struct Geometry {
    let width, height: Int
    let x, y, inner, outer: Double

    static let profiles = [
        "hub40": Geometry(width: 482, height: 678, x: 241, y: 475.5, inner: 31, outer: 38),
        "se44": Geometry(width: 368, height: 448, x: 184.5, y: 389, inner: 38, outer: 46),
        "se40": Geometry(width: 324, height: 394, x: 162, y: 344.5, inner: 34, outer: 41),
    ]
}

struct Reading: Encodable {
    let index, sampled, bright: Int
    let changed: Int?
    let clockwiseDegrees: Int?
    let buttonShape: String
}

enum InputError: Error {
    case usage, decode, geometry, raster
}

/// Estimate the endpoint of a bright contiguous arc. Reject an isolated mark or disconnected clusters.
/// A rounded cap extends slightly past both ends. Do not infer a percentage from an empty ring.
func endpoint(_ angles: [Double]) -> Int? {
    let bins = Set(angles.map { min(Int($0 / 3), 119) })
    guard bins.contains(0), bins.contains(1) else { return nil }
    let firstEmpty = (0..<120).first { !bins.contains($0) } ?? 120
    if firstEmpty == 120 { return 360 }
    // Up to two trailing bins at the top can be the cap on the start of the arc.
    guard !bins.contains(where: { $0 > firstEmpty && $0 < 118 }) else { return nil }
    return angles.filter { $0 < Double(firstEmpty * 3) }.max().map { Int($0.rounded()) }
}

func measure(_ file: String, profile p: Geometry, index: Int, previous: inout [UInt32]) throws -> Reading {
    let url = URL(fileURLWithPath: file)
    guard let input = CGImageSourceCreateWithURL(url as CFURL, nil),
          CGImageSourceGetCount(input) == 1,
          let image = CGImageSourceCreateImageAtIndex(input, 0, nil) else { throw InputError.decode }
    guard image.width == p.width, image.height == p.height else { throw InputError.geometry }
    guard let ctx = CGContext(data: nil, width: p.width, height: p.height, bitsPerComponent: 8,
                              bytesPerRow: p.width * 4, space: CGColorSpaceCreateDeviceRGB(),
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
          let data = ctx.data else { throw InputError.raster }
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: p.width, height: p.height))
    let pixels = data.assumingMemoryBound(to: UInt8.self)
    func white(_ i: Int) -> Bool {
        pixels[i] > 200 && pixels[i + 1] > 200 && pixels[i + 2] > 200
    }
    var ring: [UInt32] = []
    var angles: [Double] = []
    for row in 0..<p.height where abs(Double(row) + 0.5 - p.y) <= p.outer {
        for column in 0..<p.width {
            let dx = Double(column) + 0.5 - p.x
            let dy = Double(row) + 0.5 - p.y
            guard (p.inner...p.outer).contains(hypot(dx, dy)) else { continue }
            let offset = (row * p.width + column) * 4
            ring.append(data.load(fromByteOffset: offset, as: UInt32.self))
            if white(offset) {
                let angle = atan2(dx, -dy) * 180 / Double.pi
                angles.append(angle < 0 ? angle + 360 : angle)
            }
        }
    }
    // Two white bars with a central gap vs a solid horizontal slice through a triangle.
    // A shape is a visual cross-check, never proof that the source is really playing.
    func brightColumn(_ dx: Int) -> Bool {
        (-2...2).allSatisfy { white(((Int(p.y) + $0) * p.width + Int(p.x) + dx) * 4) }
    }
    let bars = brightColumn(-7) && brightColumn(7)
    let shape = bars ? (brightColumn(0) ? "play-like" : "pause-like") : "unknown"
    let changed = previous.isEmpty ? nil : zip(previous, ring).filter { $0 != $1 }.count
    previous = ring
    return Reading(index: index, sampled: ring.count, bright: angles.count, changed: changed,
                   clockwiseDegrees: endpoint(angles), buttonShape: shape)
}

do {
    let args = CommandLine.arguments
    guard args.count >= 4, let profile = Geometry.profiles[args[1]] else { throw InputError.usage }
    var previous: [UInt32] = []
    let rows = try args.dropFirst(2).enumerated().map { index, file in
        try measure(file, profile: profile, index: index, previous: &previous)
    }
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.sortedKeys]
    FileHandle.standardOutput.write(try encoder.encode(rows))
    print()
} catch {
    FileHandle.standardError.write(Data("RingPixels: \(error). Use a calibrated profile followed by at least two matching frames.\n".utf8))
    exit(2)
}
