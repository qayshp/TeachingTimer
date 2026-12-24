// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI

/// Preparation is read-only. Only an explicit action queues a device transfer;
/// Preparing or transferring a file does not establish email delivery.
struct DiagnosticSharingView: View {
    struct Prepared: Sendable {
        let report: DiagnosticReport.Report
        let file: DiagnosticReportFile.Prepared
    }

    let prepare: @MainActor (DiagnosticReportFormat.Window, Set<URL>) async throws -> Prepared
    @ObservedObject private var companion = DiagnosticCompanion.shared
    @State private var window: DiagnosticReportFormat.Window = .lastTwoHours
    @State private var prepared: Prepared?
    @State private var preparing = false
    @State private var failure: String?
    @State private var preparedFiles: Set<URL> = []

    var body: some View {
        Form {
            if let prepared {
                Section {
                    if prepared.report.journals.contains(where: { ($0.status != .available && $0.status != .missing) || $0.lastWriteFailed }) {
                        Text("Some history couldn’t be read. Check Report details before sending.").font(.caption)
                    }
                    Button { companion.send(prepared.file.url) } label: {
                        VStack(spacing: 4) {
                            Text("Send to iPhone").font(.headline)
                            Text(DiagnosticReportFormat.eventCountText(prepared.report.eventCount)).font(.caption)
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(companion.installed != true)
                    .accessibilityLabel("Send report to iPhone")
                    .accessibilityValue("\(DiagnosticReportFormat.eventCountText(prepared.report.eventCount)), \(prepared.report.window.title)")
                    connectionSummary
                } footer: {
                    Text("Check the summary on iPhone before you email the report. Nothing is emailed automatically.")
                }
                Section {
                    Text(prepared.report.window.title).font(.caption)
                    NavigationLink("Report details") {
                        Form {
                            summary(prepared)
                            NavigationLink("Preview events") { preview(prepared.report) }
                        }.navigationTitle("Report")
                    }
                    Button("Change time window") { self.prepared = nil }
                }
            } else {
                Section {
                    Picker("Include", selection: $window) {
                        ForEach(DiagnosticReportFormat.Window.allCases) { Text($0.title).tag($0) }
                    }
                    .disabled(preparing)
                    Button {
                        failure = nil
                        preparing = true
                    } label: {
                        if preparing { ProgressView("Preparing…") }
                        else { Label("Prepare report", systemImage: "doc.text") }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(preparing)
                    .accessibilityIdentifier("diagnostics-prepare")
                } footer: {
                    Text("Review before sending. Saved history may be shorter. Preparation keeps your class and count running.")
                }
                if let failure { Section { Text(failure) } }
                Section { connectionSummary }
            }
            Section {
                NavigationLink("Connection details") {
                    Form {
                        Button("Check connection") { companion.checkConnection() }
                        Text(companion.status).font(.caption)
                        Text("Version \(DiagnosticCompanion.build)").font(.caption)
                        Text(companion.connection).font(.caption)
                        ForEach(companion.events) { event in
                            Text(event.text).font(.caption)
                        }
                    }.navigationTitle("Connection")
                }
                NavigationLink("What is included?") {
                    Form {
                        Text("Includes app and watchOS versions, timestamps, session and interface events, count timing, and error codes. Times can reveal when you taught or used the app.")
                        Text("Excludes song titles, audio, actual volume, saved preference files and system logs. Unapproved fields and free-form errors are left out.")
                        Text("Do not post this file publicly. The recipient can keep a copy.")
                    }.navigationTitle("Report privacy")
                }
            }
        }
        // Show the new summary from its beginning, not the old picker offset.
        .id(prepared?.file.url)
        .navigationTitle("Diagnostics")
        .task(id: preparing) {
            guard preparing else { return }
            defer { preparing = false }
            do {
                let value = try await prepare(window, preparedFiles)
                try Task.checkCancellation()
                preparedFiles.insert(value.file.url)
                prepared = value
            } catch is CancellationError {
                return
            } catch DiagnosticReport.Failure.tooLarge {
                failure = "This report is too large. Choose a shorter interval. No events were silently removed to fit."
            } catch DiagnosticReportFile.Failure.cacheFull {
                failure = "Eight prepared reports are still being kept for sharing. Try again after a day, or send one you already saved."
            } catch {
                // Do not surface private filesystem paths from an underlying error.
                failure = "Couldn’t prepare the report. Your journals are unchanged. Try again, or email support with a description."
            }
        }
    }

    @ViewBuilder
    private var connectionSummary: some View {
        if companion.installed == true {
            Text(companion.status).font(.caption)
        } else {
            Text(companion.installed == false ? "Install the optional iPhone app to send." : "iPhone connection not ready.")
                .font(.caption)
            Button("Check connection") { companion.checkConnection() }
        }
    }

    @ViewBuilder
    private func summary(_ prepared: Prepared) -> some View {
        Section("Report summary") {
            Text("\(DiagnosticReportFormat.eventCountText(prepared.report.eventCount)) · \(ByteCountFormatter.string(fromByteCount: Int64(prepared.file.byteCount), countStyle: .file))")
            if let start = prepared.report.actualStart, let end = prepared.report.actualEnd {
                Text("From \(start.formatted(date: .abbreviated, time: .standard))")
                Text("To \(end.formatted(date: .abbreviated, time: .standard))")
            } else {
                Text("No events available in this interval.")
            }
            Text("These are the events available now, not a guarantee of complete history.")
                .font(.caption)
        }
        ForEach(prepared.report.journals, id: \.source) { journal in
            Section(journal.source.displayName) {
                Text(DiagnosticReportFormat.eventCountText(journal.events.count))
                if journal.status == .oversized {
                    Text("This journal was too large to read safely. This report is incomplete.")
                } else if journal.status != .available {
                    Text(journal.status == .missing ? "No saved history was available. Any queued events are included." :
                         "Some history could not be read. This report is incomplete.")
                }
                if journal.lastWriteFailed {
                    Text("The latest journal save failed. Available events in memory are included.")
                }
                if journal.excludedAfterCutoff > 0 {
                    Text("Excluded \(DiagnosticReportFormat.eventCountText(journal.excludedAfterCutoff)) dated after this report.")
                }
                if journal.omittedEvents > 0 || journal.omittedFields > 0 {
                    Text("Privacy filter — omitted events: \(journal.omittedEvents); fields: \(journal.omittedFields).")
                        .font(.caption)
                }
            }
        }
    }

    private func preview(_ report: DiagnosticReport.Report) -> some View {
        List {
            Section {
                Text("Preview shows up to 20 recent events per journal. The file contains \(DiagnosticReportFormat.eventCountText(report.eventCount)).")
            }
            ForEach(report.journals, id: \.source) { journal in
                Section(journal.source.displayName) {
                    ForEach(Array(journal.events.suffix(20).enumerated()), id: \.offset) { _, event in
                        NavigationLink {
                            Form {
                                Text(event.timestamp.formatted(date: .abbreviated, time: .standard))
                                ForEach(event.details.keys.sorted(), id: \.self) { key in
                                    Text("\(key): \(event.details[key] ?? "")")
                                        .font(.caption)
                                }
                            }.navigationTitle("Event")
                        } label: {
                            Text(event.event.replacingOccurrences(of: "_", with: " "))
                                .font(.caption)
                        }
                    }
                }
            }
        }.navigationTitle("Preview")
    }
}

private extension DiagnosticReport.Source {
    var displayName: String {
        switch self {
        case .runtime: "Sessions"
        case .interface: "Interface"
        case .landmarks: "Counts"
        }
    }
}

@MainActor
enum DiagnosticReportPreparation {
    static func prepare(session: ExtendedRuntimeController, landmarks: LandmarkController,
                        window: DiagnosticReportFormat.Window,
                        preserving: Set<URL>) async throws -> DiagnosticSharingView.Prepared {
        // One time boundary for all stores. Snapshot and encode without forcing
        // a write, stopping the session, or delaying the MainActor's haptics.
        let preserving = preserving.union(DiagnosticCompanion.shared.pendingFiles)
        let cutoff = Date()
        async let runtime = session.diagnosticSnapshots()
        async let count = landmarks.diagnosticSnapshot()
        let (runtimeSnapshots, countSnapshot) = await (runtime, count)
        try Task.checkCancellation()
        let worker = Task.detached(priority: .utility) {
            try Task.checkCancellation()
            let bundle = Bundle.main
            let os = ProcessInfo.processInfo.operatingSystemVersion
            let metadata = DiagnosticReport.Metadata(
                version: bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0",
                build: bundle.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "0",
                revision: RuntimeDiagnostics.buildMetadata["revision"] ?? "unknown",
                osVersion: "\(os.majorVersion).\(os.minorVersion).\(os.patchVersion)")
            let sources: [(DiagnosticReport.Source, LandmarkDiagnostics.Snapshot)] = [
                (.runtime, runtimeSnapshots.runtime), (.interface, runtimeSnapshots.interface),
                (.landmarks, countSnapshot)
            ]
            var snapshots: [DiagnosticReport.Source: DiagnosticReport.Snapshot] = [:]
            for (source, snapshot) in sources {
                let events = snapshot.events.map {
                    DiagnosticReport.Event(timestamp: $0.timestamp, event: $0.event, details: $0.details)
                }
                snapshots[source] = DiagnosticReport.Snapshot(events: events,
                    status: DiagnosticReport.SnapshotStatus(rawValue: snapshot.sourceStatus.rawValue) ?? .unreadable,
                    pendingEventCount: snapshot.pendingEventCount, lastWriteFailed: snapshot.lastWriteFailed)
            }
            let prepared = try DiagnosticReport.build(snapshots: snapshots, metadata: metadata,
                                                      window: window, cutoff: cutoff)
            try Task.checkCancellation()
            let file = try DiagnosticReportFile.prepare(data: prepared.data, preserving: preserving)
            return DiagnosticSharingView.Prepared(report: prepared.report, file: file)
        }
        return try await withTaskCancellationHandler {
            try await worker.value
        } onCancel: {
            worker.cancel()
        }
    }
}
