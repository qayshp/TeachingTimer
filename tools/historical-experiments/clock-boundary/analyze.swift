// SPDX-License-Identifier: MPL-2.0
import AVFoundation
import CoreVideo
import ImageIO
import Foundation
import UniformTypeIdentifiers

@main
struct Analyze {
    static func reader(_ asset: AVURLAsset, _ track: AVAssetTrack) throws -> (AVAssetReader, AVAssetReaderTrackOutput) {
        let reader = try AVAssetReader(asset: asset)
        let output = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
        output.alwaysCopiesSampleData = false
        reader.add(output)
        guard reader.startReading() else { throw reader.error ?? NSError(domain: "Reader", code: 1) }
        return (reader, output)
    }
    static func save(_ buffer: CVPixelBuffer, to url: URL) throws {
        CVPixelBufferLockBaseAddress(buffer, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        let context = CGContext(data: CVPixelBufferGetBaseAddress(buffer), width: CVPixelBufferGetWidth(buffer),
            height: CVPixelBufferGetHeight(buffer), bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(buffer),
            space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
        let image = context.makeImage()!
        let target = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
        CGImageDestinationAddImage(target, image, nil)
        guard CGImageDestinationFinalize(target) else { throw NSError(domain: "PNG", code: 1) }
    }
    static func main() async throws {
        let directory = URL(fileURLWithPath: CommandLine.arguments[1])
        let asset = AVURLAsset(url: directory.appendingPathComponent("transitions.mp4"))
        let track = try await asset.loadTracks(withMediaType: .video).first!
        let nominalFPS = try await track.load(.nominalFrameRate)
        let duration = try await asset.load(.duration).seconds
        let (decoder, output) = try reader(asset, track)
        var records: [[String: Any]] = []
        var candidates: [Int] = []
        var previousAngle: Double?
        var index = 0
        while let sample = output.copyNextSampleBuffer(), let buffer = CMSampleBufferGetImageBuffer(sample) {
            CVPixelBufferLockBaseAddress(buffer, .readOnly)
            let width = CVPixelBufferGetWidth(buffer), height = CVPixelBufferGetHeight(buffer)
            let bytes = CVPixelBufferGetBaseAddress(buffer)!.assumingMemoryBound(to: UInt8.self)
            let stride = CVPixelBufferGetBytesPerRow(buffer)
            let cx = Double(width) / 2, cy = Double(height) / 2
            var vx = 0.0, vy = 0.0, weight = 0.0, yellow = 0.0, count = 0
            for y in 0..<height {
                for x in 0..<width {
                    let dx = Double(x) + 0.5 - cx, dy = Double(y) + 0.5 - cy
                    let r = hypot(dx, dy)
                    guard r >= 135 && r <= 153 else { continue }
                    let offset = y * stride + x * 4
                    let b = Double(bytes[offset]), g = Double(bytes[offset + 1]), red = Double(bytes[offset + 2])
                    let intensity = max(red, g, b)
                    guard intensity >= 50 && red + g + b > 100 else { continue }
                    vx += dx / r * intensity; vy += dy / r * intensity
                    weight += intensity; count += 1
                    if b < min(red, g) * 0.65 { yellow += intensity }
                }
            }
            CVPixelBufferUnlockBaseAddress(buffer, .readOnly)
            var record: [String: Any] = ["index": index, "seconds": CMSampleBufferGetPresentationTimeStamp(sample).seconds,
                "width": width, "height": height, "pixels": count, "weight": weight]
            if weight > 0 {
                let angle = (atan2(vx, -vy) * 180 / .pi + 360).truncatingRemainder(dividingBy: 360)
                let concentration = hypot(vx, vy) / weight
                record["angleDegrees"] = angle
                record["concentration"] = concentration
                record["yellowWeightFraction"] = yellow / weight
                if let previousAngle {
                    var delta = angle - previousAngle
                    if delta > 180 { delta -= 360 }
                    if delta < -180 { delta += 360 }
                    record["deltaDegrees"] = delta
                    if delta < -0.4 && concentration > 0.98 && count > 60 { candidates.append(index) }
                }
                previousAngle = angle
            } else { previousAngle = nil }
            records.append(record); index += 1
        }
        guard decoder.status == .completed else { throw decoder.error ?? NSError(domain: "Reader", code: 2) }
        var wanted = Set(candidates.flatMap { max(0, $0 - 2)...min(records.count - 1, $0 + 2) })
        var previousYellow: Bool?
        for (index, row) in records.enumerated() {
            let isYellow = (row["yellowWeightFraction"] as? Double ?? 0) > 0.5
            if isYellow != previousYellow {
                wanted.insert(index)
                if index > 0 { wanted.insert(index - 1) }
            }
            previousYellow = isYellow
        }
        for candidate in candidates {
            let oldAngle = records[candidate - 1]["angleDegrees"] as! Double
            if let recovery = records.indices.dropFirst(candidate + 1).first(where: {
                let angle = records[$0]["angleDegrees"] as! Double
                var delta = angle - oldAngle
                if delta > 180 { delta -= 360 }
                if delta < -180 { delta += 360 }
                return delta >= -0.1
            }) {
                wanted.insert(recovery)
            }
        }
        wanted = Set(records.indices)
        let frames = directory.appendingPathComponent("candidate-frames")
        try FileManager.default.createDirectory(at: frames, withIntermediateDirectories: true)
        let (decoder2, output2) = try reader(asset, track)
        index = 0
        while let sample = output2.copyNextSampleBuffer(), let buffer = CMSampleBufferGetImageBuffer(sample) {
            if wanted.contains(index) {
                let name = String(format: "frame-%04d-%.4f.png", index, CMSampleBufferGetPresentationTimeStamp(sample).seconds)
                try save(buffer, to: frames.appendingPathComponent(name))
                records[index]["image"] = "candidate-frames/" + name
            }
            index += 1
        }
        guard decoder2.status == .completed else { throw decoder2.error ?? NSError(domain: "Reader", code: 3) }
        let result: [String: Any] = ["method": "Brightness-weighted radial angle in center-relative annulus135...153px; candidates are deltas below -0.4deg, concentration>.98, pixels>60. Review original frames before claiming reproduction.",
            "nominalFPS": nominalFPS, "duration": duration, "frames": records, "candidateIndices": candidates]
        try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys]).write(to: directory.appendingPathComponent("pixel-analysis.json"))
        print("frames=\(records.count) nominalFPS=\(nominalFPS) duration=\(duration) candidates=\(candidates)")
        for index in candidates { print(records[index]) }
    }
}
