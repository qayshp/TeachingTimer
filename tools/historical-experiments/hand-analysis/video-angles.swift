// SPDX-License-Identifier: MPL-2.0
import Foundation
import AVFoundation
import CoreVideo
let url = URL(fileURLWithPath: CommandLine.arguments[1])
let asset = AVURLAsset(url: url)
let track = try await asset.loadTracks(withMediaType: .video).first!
let reader = try AVAssetReader(asset: asset)
let output = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
reader.add(output); reader.startReading()
var previous = -1
var count = 0
while let sample = output.copyNextSampleBuffer(), let buffer = CMSampleBufferGetImageBuffer(sample) {
    CVPixelBufferLockBaseAddress(buffer,.readOnly)
    let w=CVPixelBufferGetWidth(buffer),h=CVPixelBufferGetHeight(buffer),stride=CVPixelBufferGetBytesPerRow(buffer)
    let p=CVPixelBufferGetBaseAddress(buffer)!.assumingMemoryBound(to:UInt8.self)
    func brightness(_ a:Double,_ r:Double)->Double {
        let x=Int(Double(w)/2+sin(a)*r),y=Int(Double(h)/2-cos(a)*r)
        guard x>=0&&x<w&&y>=0&&y<h else{return 0}
        let i=y*stride+x*4
        return Double(min(p[i+1],p[i+2]))/255
    }
    let scores=(0..<600).map { index -> Double in
        let a=Double(index)*Double.pi/300
        return Swift.stride(from:108.0,through:148.0,by:2).reduce(0) { sum,r in
            sum+brightness(a,r)-(brightness(a+0.06,r)+brightness(a-0.06,r))/2
        }
    }
    let best=scores.indices.max(by:{scores[$0]<scores[$1]})!
    let time=CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(sample))
    if best != previous {
        print(String(format:"%.3f second=%.1f score=%.2f",time,Double(best)/10,scores[best]))
        previous=best
    }
    count+=1
    CVPixelBufferUnlockBaseAddress(buffer,.readOnly)
}
print("Frames \(count)")
