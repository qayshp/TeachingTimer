// SPDX-License-Identifier: MPL-2.0
// Render the channel icons from the orange release artwork.
// Run from the repository root: swift scripts/render-icon.swift
import AppKit
import ImageIO
import UniformTypeIdentifiers

struct RGB {
    let red, green, blue: Double

    init(_ red: Double, _ green: Double, _ blue: Double) {
        self.red = red
        self.green = green
        self.blue = blue
    }

    var luminance: Double { red * 0.2126 + green * 0.7152 + blue * 0.0722 }

    func mixed(with other: RGB, amount: Double) -> RGB {
        RGB(red + (other.red - red) * amount, green + (other.green - green) * amount,
            blue + (other.blue - blue) * amount)
    }

    func shaded(at luminance: Double) -> RGB {
        // Anchor the palette at the midtones of the original orange shading.
        let midtone = 0.56
        if luminance <= midtone {
            return RGB(0, 0, 0).mixed(with: self, amount: luminance / midtone)
        }
        return mixed(with: RGB(1, 1, 1), amount: (luminance - midtone) / (1 - midtone) * 0.75)
    }
}

let size = 1024
let watchAssets = "TeachingTimer/Assets.xcassets"
let phoneAssets = "PhoneSupport/Assets.xcassets"
let watchSource = "\(watchAssets)/AppIcon.appiconset/AppIcon.png"
let phoneSource = "\(phoneAssets)/AppIconStore.appiconset/AppIconStore.png"
let teal = RGB(85.0 / 255, 158.0 / 255, 153.0 / 255)
let silver = RGB(181.0 / 255, 190.0 / 255, 199.0 / 255)

func render(source path: String, to target: String, palette: RGB, mark: String,
            badgeFrame: CGRect, fontSize: CGFloat) {
    guard let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let art = CGImageSourceCreateImageAtIndex(source, 0, nil),
          let space = CGColorSpace(name: CGColorSpace.sRGB),
          let context = CGContext(data: nil, width: size, height: size,
                                  bitsPerComponent: 8, bytesPerRow: size * 4, space: space,
                                  bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue
                                      | CGBitmapInfo.byteOrder32Big.rawValue),
          let data = context.data else { fatalError("Could not read or render " + path) }
    context.setFillColor(CGColor(gray: 0, alpha: 1))
    let bounds = CGRect(x: 0, y: 0, width: size, height: size)
    context.fill(bounds)
    context.draw(art, in: bounds)

    let pixels = data.bindMemory(to: UInt8.self, capacity: context.bytesPerRow * size)
    for offset in stride(from: 0, to: context.bytesPerRow * size, by: 4) {
        let pixel = RGB(Double(pixels[offset]) / 255, Double(pixels[offset + 1]) / 255,
                        Double(pixels[offset + 2]) / 255)
        // Feather the transition at the edges of the warm artwork. Keep the
        // charcoal background and ivory clock hands from the release icon.
        let warmth = pixel.red - max(pixel.green, pixel.blue)
        guard warmth > 0.065 else { continue }
        let amount = min(1, (warmth - 0.065) / 0.10)
        let colored = pixel.mixed(with: palette.shaded(at: pixel.luminance), amount: amount)
        pixels[offset] = UInt8((colored.red * 255).rounded())
        pixels[offset + 1] = UInt8((colored.green * 255).rounded())
        pixels[offset + 2] = UInt8((colored.blue * 255).rounded())
    }

    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext: context, flipped: false)
    let badge = NSBezierPath(roundedRect: badgeFrame, xRadius: badgeFrame.height / 2,
                             yRadius: badgeFrame.height / 2)
    NSColor(srgbRed: 0.13, green: 0.19, blue: 0.22, alpha: 1).setFill()
    badge.fill()
    NSColor.white.setStroke()
    badge.lineWidth = 8
    badge.stroke()
    let text = NSAttributedString(string: mark, attributes: [
        .font: NSFont.systemFont(ofSize: fontSize, weight: .black),
        .foregroundColor: NSColor.white,
    ])
    let textSize = text.size()
    text.draw(at: NSPoint(x: badgeFrame.midX - textSize.width / 2,
                          y: badgeFrame.midY - textSize.height / 2 + 3))
    context.flush()
    NSGraphicsContext.restoreGraphicsState()

    guard let image = context.makeImage(),
          let destination = CGImageDestinationCreateWithURL(URL(fileURLWithPath: target) as CFURL,
                                                            UTType.png.identifier as CFString, 1, nil)
    else { fatalError("Could not create " + target) }
    CGImageDestinationAddImage(destination, image, nil)
    guard CGImageDestinationFinalize(destination) else { fatalError("Could not write " + target) }
    print("Wrote " + target)
}

// Center the Watch marks beneath the mat, well inside the circular crop.
render(source: watchSource, to: "\(watchAssets)/AppIconBeta.appiconset/AppIconBeta.png",
       palette: teal, mark: "β", badgeFrame: CGRect(x: 428, y: 44, width: 168, height: 168), fontSize: 122)
render(source: watchSource, to: "\(watchAssets)/AppIconDev.appiconset/AppIconDev.png",
       palette: silver, mark: "DEV", badgeFrame: CGRect(x: 362, y: 66, width: 300, height: 118), fontSize: 68)
render(source: phoneSource, to: "\(phoneAssets)/AppIcon.appiconset/AppIcon.png",
       palette: teal, mark: "BETA", badgeFrame: CGRect(x: 332, y: 54, width: 360, height: 126), fontSize: 76)
