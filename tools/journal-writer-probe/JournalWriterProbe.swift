// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

private struct FlushSample: Encodable, Sendable {
    let phase: String
    let startingEvents: Int
    let persistedEvents: Int
    let fileBytes: Int
    let milliseconds: Double
}

private struct CaseResult: Encodable, Sendable {
    let seededEvents: Int
    let samples: [FlushSample]
}

private struct Report: Encodable, Sendable {
    let runID = UUID().uuidString
    let startedAt = Date()
    let os = ProcessInfo.processInfo.operatingSystemVersionString
    let writerSHA256 = Bundle.main.object(forInfoDictionaryKey: "JournalWriterSHA256") as? String
    let capacity = LandmarkDiagnostics.defaultCapacity
    let warmFlushes = Benchmark.warmFlushes
    var finishedAt: Date?
    var failure: String?
    var cases: [CaseResult] = []
}

private enum Benchmark {
    static let warmFlushes = 3
    private static let seededSizes = [1_000, 5_000, 10_000, LandmarkDiagnostics.defaultCapacity]

    static func run(reportURL: URL) async throws -> Report {
        try FileManager.default.createDirectory(at: reportURL.deletingLastPathComponent(),
                                                withIntermediateDirectories: true)
        let workspace = FileManager.default.temporaryDirectory.appendingPathComponent(
            "JournalProbe-" + UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: workspace, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: workspace) }
        var report = Report()
        try save(report, to: reportURL)
        do {
            for size in seededSizes {
                try Task.checkCancellation()
                let url = workspace.appendingPathComponent("SyntheticJournal.json")
                report.cases.append(try await measure(seedCount: size, at: url))
                try save(report, to: reportURL)
            }
        } catch {
            report.failure = error.localizedDescription
        }
        report.finishedAt = Date()
        try save(report, to: reportURL)
        return report
    }

    private static func measure(seedCount: Int, at url: URL) async throws -> CaseResult {
        let now = Date()
        // Seed outside the timed interval, using the production file format.
        try seed(seedCount, endingAt: now, at: url)
        let writer = LandmarkDiagnostics(url: url, label: "SyntheticJournalProbe")
        let clock = ContinuousClock()
        var samples: [FlushSample] = []
        var eventCount = seedCount
        for offset in 1...(warmFlushes + 1) {
            try Task.checkCancellation()
            let ordinal = seedCount + offset
            let event = syntheticEvent(ordinal, at: now.addingTimeInterval(Double(offset)))
            let before = clock.now
            writer.record(event.event, details: event.details, at: event.timestamp, flush: true)
            await writer.flush()
            let duration = before.duration(to: clock.now).components
            let millis = Double(duration.seconds) * 1_000 + Double(duration.attoseconds) / 1e15
            let nextCount = min(eventCount + 1, LandmarkDiagnostics.defaultCapacity)
            let snapshot = await writer.snapshot()
            guard snapshot.sourceStatus == .available,
                  !snapshot.lastWriteFailed, snapshot.pendingEventCount == 0,
                  snapshot.events.count == nextCount,
                  snapshot.events.last?.details["ordinal"] == String(ordinal) else {
                throw CocoaError(.fileWriteUnknown)
            }
            let values = try url.resourceValues(forKeys: [.fileSizeKey])
            guard let size = values.fileSize, size > 0 else { throw CocoaError(.fileReadCorruptFile) }
            samples.append(FlushSample(phase: offset == 1 ? "coldWriter" : "warmWriter",
                                       startingEvents: eventCount, persistedEvents: nextCount,
                                       fileBytes: size, milliseconds: millis))
            eventCount = nextCount
        }
        // Read back the finished case outside the measurement. Verify the cap
        // and ordering, including which oldest records were evicted at capacity.
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let stored = try decoder.decode([LandmarkDiagnostics.Event].self, from: Data(contentsOf: url))
        let lastOrdinal = seedCount + samples.count
        let firstOrdinal = lastOrdinal - eventCount + 1
        guard stored.count == eventCount, stored.enumerated().allSatisfy({ offset, event in
            event.details["ordinal"] == String(firstOrdinal + offset)
        }) else { throw CocoaError(.fileReadCorruptFile) }
        return CaseResult(seededEvents: seedCount, samples: samples)
    }

    private static func seed(_ count: Int, endingAt date: Date, at url: URL) throws {
        let events = (1...count).map { ordinal in
            syntheticEvent(ordinal, at: date.addingTimeInterval(Double(ordinal - count)))
        }
        try encoder().encode(events).write(to: url, options: .atomic)
    }

    private static func syntheticEvent(_ ordinal: Int, at date: Date) -> LandmarkDiagnostics.Event {
        LandmarkDiagnostics.Event(timestamp: date, event: "synthetic_landmark_pulse", details: [
            "ordinal": String(ordinal),
            "source": "synthetic journal benchmark",
            "launchID": "11111111-1111-1111-1111-111111111111",
            "controlID": "22222222-2222-2222-2222-222222222222",
            "runID": "33333333-3333-3333-3333-333333333333",
            "classID": "44444444-4444-4444-4444-444444444444",
            "page": "classProgress", "scenePhase": "active", "runtimePhase": "running",
            "selectedOutput": "synthetic output", "crownEligible": "true",
            "pulse": "1", "pulseCount": "6", "haptic": "directionUp",
            "elapsedSeconds": "31.123456", "scheduledEnd": "1999-01-01T01:00:00Z",
        ])
    }

    private static func encoder() -> JSONEncoder {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return encoder
    }

    private static func save(_ report: Report, to url: URL) throws {
        try encoder().encode(report).write(to: url, options: .atomic)
    }
}

#if os(watchOS)
import SwiftUI

@main
struct JournalWriterProbeApp: App {
    @State private var started = false
    @State private var status = "Preparing"

    var body: some Scene {
        WindowGroup {
            VStack(spacing: 8) {
                Text("Journal Probe").font(.headline)
                Text(status).font(.caption)
                if status == "Running" { ProgressView() }
            }
            .task {
                guard !started else { return }
                started = true
                status = "Running"
                do {
                    let report = try await Task.detached(priority: .utility) {
                        try await Benchmark.run(reportURL: .documentsDirectory
                            .appendingPathComponent("JournalBenchmark.json"))
                    }.value
                    status = report.failure == nil ? "Results saved" : "Saved a failure report"
                } catch {
                    status = "Could not save results"
                }
            }
        }
    }
}
#else
@main
struct JournalWriterProbeCommand {
    static func main() async throws {
        guard CommandLine.arguments.count == 2 else {
            print("Usage: JournalWriterProbe OUTPUT_JSON")
            throw CocoaError(.fileWriteInvalidFileName)
        }
        let output = URL(fileURLWithPath: CommandLine.arguments[1])
        let report = try await Benchmark.run(reportURL: output)
        if let failure = report.failure {
            print(failure)
            throw CocoaError(.fileWriteUnknown)
        }
        print("Saved \(report.cases.count) verified cases to \(output.path)")
    }
}
#endif
