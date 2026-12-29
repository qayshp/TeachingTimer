// SPDX-License-Identifier: MPL-2.0
import Foundation
let calendar = Calendar(identifier: .gregorian)
for epoch in [1793657670.0,1793657671.0] {
 let exact = Date(timeIntervalSince1970: epoch)
 let ref = exact.timeIntervalSinceReferenceDate
 for date in [Date(timeIntervalSinceReferenceDate: ref.nextDown),exact,Date(timeIntervalSinceReferenceDate: ref.nextUp)] {
  print("ref=\(String(format:"%.17g",date.timeIntervalSinceReferenceDate)) refBits=\(date.timeIntervalSinceReferenceDate.bitPattern) unix=\(String(format:"%.17g",date.timeIntervalSince1970)) roundedLabel=\(String(format:"%.3f",date.timeIntervalSince1970.truncatingRemainder(dividingBy:60))) log6=\(String(format:"%.6f",date.timeIntervalSince1970)) calendarSecond=\(calendar.component(.second,from:date)) unixFloorSecond=\(Int(floor(date.timeIntervalSince1970)) % 60)")
 }
}
