// SPDX-License-Identifier: MPL-2.0
import Foundation
struct Row: Decodable { let id: Int; let bits: UInt64; let raw: Int; let drawn: Int }
@main struct Replay {
    static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        let rows = try JSONDecoder().decode([Row].self, from: data)
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(secondsFromGMT: 0)!
        var changed = 0
        var ordinary = 0
        for row in rows {
            let reference = Double(bitPattern: row.bits)
            let date = Date(timeIntervalSinceReferenceDate: reference)
            precondition(calendar.component(.second, from: date) == row.raw, "raw id \(row.id)")
            let normalized = WallClockDisplay.normalizedDate(date)
            precondition(calendar.component(.second, from: normalized) == row.drawn, "drawn id \(row.id)")
            if row.raw != row.drawn { changed += 1 }
            let boundary = reference.rounded()
            if reference != boundary && reference != boundary.nextDown && reference != boundary.nextUp {
                precondition(normalized.timeIntervalSinceReferenceDate.bitPattern == row.bits)
                ordinary += 1
            }
            precondition(date.timeIntervalSinceReferenceDate.bitPattern == row.bits)
        }
        print("PASS: \(rows.count) actual trace inputs replayed through production helper; \(changed) raw-to-drawn component corrections; \(ordinary) ordinary fractions unchanged; all raw input bits preserved")
    }
}
