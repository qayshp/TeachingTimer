// SPDX-License-Identifier: MPL-2.0
import AppKit
let b=NSBitmapImageRep(data:try Data(contentsOf:URL(fileURLWithPath:CommandLine.arguments[1])))!
let cx=Double(b.pixelsWide)/2,cy=Double(b.pixelsHigh)/2
func color(_ x:Int,_ y:Int)->NSColor { b.colorAt(x:x,y:y)!.usingColorSpace(.deviceRGB)! }
var yellow=0
for y in 0..<b.pixelsHigh {for x in 0..<b.pixelsWide {let c=color(x,y);if c.redComponent>0.7 && c.greenComponent>0.5 && c.blueComponent<0.3 {yellow+=1}}}
var scores:[Int]=[]
for second in 0..<60 {
 let a=Double(second)*Double.pi/30
 var n=0
 for radius in stride(from:cx*0.65,through:cx*0.84,by:1) {
  let x=Int(cx+sin(a)*radius),y=Int(cy-cos(a)*radius),c=color(x,y)
  if yellow>50 ? (c.redComponent>0.7 && c.greenComponent>0.5 && c.blueComponent<0.3) : (min(c.redComponent,c.greenComponent,c.blueComponent)>0.7) {n+=1}
 }
 scores.append(n)
}
let best=scores.max()!
print("yellow=\(yellow); peakAngles=\(scores.indices.filter{scores[$0]==best}); peakScore=\(best)")
