// SPDX-License-Identifier: MPL-2.0
import Foundation
import ImageIO
import CoreGraphics
let root = CommandLine.arguments[1]
let files = try FileManager.default.contentsOfDirectory(atPath: root).filter { $0.hasSuffix(".png") }.sorted()
for file in files {
    let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: root + "/" + file) as CFURL, nil)!
    let image = CGImageSourceCreateImageAtIndex(source, 0, nil)!
    let w = image.width, h = image.height
    var data = [UInt8](repeating: 0, count: w * h * 4)
    let ctx = CGContext(data: &data, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
        space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
    func brightness(_ angle: Double, _ r: Double) -> Double {
        let x = Int(Double(w)/2 + sin(angle)*r), y = Int(Double(h)/2 - cos(angle)*r)
        guard x>=0 && x<w && y>=0 && y<h else { return 0 }
        let i = (y*w+x)*4
        return Double(min(data[i], data[i+1])) / 255
    }
    let scores = (0..<60).map { second -> Double in
        let a = Double(second)*Double.pi/30
        return stride(from: 108.0, through: 148.0, by: 2).reduce(0) { sum,r in
            sum + brightness(a,r) - (brightness(a+0.06,r)+brightness(a-0.06,r))/2
        }
    }
    let best = scores.indices.max(by: { scores[$0]<scores[$1] })!
    print("\(file) \(best) \(String(format:"%.2f",scores[best]))")
}
