// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import MessageUI

@main
struct SupportApp: App {
    private static let exports = DiagnosticInbox.Exports(temporaryDirectory: FileManager.default.temporaryDirectory)
    // A request can wake the companion before any scene is displayed.
    init() { _ = DiagnosticCompanion.shared }

    var body: some Scene { WindowGroup { SupportView(exports: Self.exports) } }
}

struct SupportView: View {
    let exports: DiagnosticInbox.Exports
    @ObservedObject private var companion = DiagnosticCompanion.shared
    @State private var draft: MailDraft?
    @State private var mailFailed = false
    @State private var window: DiagnosticReportFormat.Window = .lastTwoHours
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.dynamicTypeSize) private var textSize
    private struct MailDraft: Identifiable { let id = UUID(); let data: Data? }
    @State private var notice = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Teach from your Apple Watch. This iPhone app is optional.")
                        Text("Version \(DiagnosticCompanion.build)")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                            .textSelection(.enabled)
                    }
                }
                TeachingGuides()
                Section("Watch settings") {
                    SongCountdownLink()
                }
                Section("Support") {
                    NavigationLink {
                        WatchDiagnosticsView(companion: companion, exports: exports, window: $window) {
                            composeMail(data: $0)
                        }
                    } label: {
                        Label {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("Diagnostics")
                                if let report = companion.received {
                                    Text("Saved report · \(report.summary.generatedAt.formatted(date: .abbreviated, time: .shortened))")
                                        .font(.subheadline)
                                        .foregroundStyle(.secondary)
                                }
                                if companion.requesting {
                                    Text("Waiting for Watch…").font(.subheadline).foregroundStyle(.secondary)
                                }
                            }
                        } icon: {
                            Image(systemName: companion.received == nil ? "stethoscope" : "tray.full.fill")
                        }
                    }
                    .accessibilityIdentifier("support-diagnostics")
                    Button { composeMail(data: nil) } label: {
                        Label("Contact support", systemImage: "envelope")
                    }
                    NavigationLink {
                        PhoneInformationView()
                    } label: {
                        Label("About & privacy", systemImage: "info.circle")
                    }
                }
            }
            .navigationTitle(AppIdentity.displayName)
            .navigationBarTitleDisplayMode(textSize.isAccessibilitySize ? .inline : .automatic)
        }
        .onChange(of: scenePhase, initial: true) { _, phase in
            if phase == .active {
                SongCountdownSettings.shared.refreshAuthorization()
                companion.restoreSavedReportIfNeeded()
                companion.checkConnection()
            }
        }
        .sheet(item: $draft, onDismiss: {
            if mailFailed {
                mailFailed = false
                notice = "Mail couldn’t queue your email. Try again or use another mail app."
            }
        }) { draft in
            SupportMail(data: draft.data) { failed in
                mailFailed = failed
                self.draft = nil
            }
        }
        .alert("Support", isPresented: Binding(get: { !notice.isEmpty }, set: { if !$0 { notice = "" } })) {
            Button("OK") { notice = "" }
        } message: { Text(notice) }
    }

    private func composeMail(data: Data?) {
        notice = ""
        if MFMailComposeViewController.canSendMail() {
            draft = MailDraft(data: data)
        } else if data == nil {
            notice = "Email teachingtimer@qays.net from your usual mail app. No report is needed to ask for help."
        } else {
            notice = "Set up an account in Apple Mail to compose support email, or share the saved report with another mail app."
        }
    }
}

private struct WatchDiagnosticsView: View {
    @ObservedObject var companion: DiagnosticCompanion
    let exports: DiagnosticInbox.Exports
    @Binding var window: DiagnosticReportFormat.Window
    let emailReport: (Data) -> Void

    @State private var export: DiagnosticInbox.Exports.Staged?
    @State private var notice = ""
    @State private var confirmDelete = false
    @State private var deletingReportID: UUID?

    var body: some View {
        Form {
            if let report = companion.received {
                Section("Saved report") {
                    let summary = report.summary
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Prepared \(summary.generatedAt.formatted(date: .abbreviated, time: .shortened))")
                        Text("\(summary.window.title) · \(DiagnosticReportFormat.eventCountText(summary.events))")
                        Text("Watch build \(summary.build)")
                    }.font(.caption)
                    Button("Email support") { emailReport(report.data) }
                    Menu {
                        Button("Export received report…") {
                            do { export = try exports.stage(report) }
                            catch { notice = "Couldn’t prepare an export. Try again." }
                        }
                        Button("Delete received report", role: .destructive) {
                            deletingReportID = report.id
                            confirmDelete = true
                        }
                    } label: {
                        Label("Report options", systemImage: "ellipsis.circle")
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                }
            }
            Section {
                Text(companion.status)
                if companion.installed != true {
                    Button("Check connection") { companion.checkConnection() }
                }
                Picker("Include", selection: $window) {
                    ForEach(DiagnosticReportFormat.Window.allCases) { Text($0.title).tag($0) }
                }.disabled(companion.requesting)
                Button(companion.requesting ? "Waiting for Watch…" : "Get diagnostics from Watch") { companion.requestReport(window: window) }
                    .disabled(companion.installed != true || companion.requesting)
            } header: {
                Text("Request a report")
            } footer: {
                Text("Keep the Watch app open. History may be shorter than this window. Reports contain usage times. Nothing is emailed automatically.")
            }
            Section {
                DisclosureGroup("Connection details") {
                    Button("Check connection") { companion.checkConnection() }
                    Text(companion.connection).font(.caption).textSelection(.enabled)
                    if let build = companion.peerBuild { Text("Watch version \(build)").font(.caption) }
                    ForEach(companion.events) { event in
                        Text(event.text).font(.caption).textSelection(.enabled)
                    }
                }
            }
        }
        .navigationTitle("Diagnostics")
        .sheet(item: $export) { staged in
            DiagnosticShareSheet(file: staged.url) {
                exports.finish(staged)
                export = nil
            }
            .interactiveDismissDisabled()
        }
        .alert("Support", isPresented: Binding(get: { !notice.isEmpty }, set: { if !$0 { notice = "" } })) {
            Button("OK") { notice = "" }
        } message: { Text(notice) }
        .confirmationDialog("Delete the saved report from this iPhone?", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("Delete report", role: .destructive) {
                guard let id = deletingReportID else { return }
                do {
                    if try !companion.deleteReport(id) { notice = "The saved report changed. Review it before deleting." }
                } catch { notice = "Couldn’t delete the report. Try again." }
            }
        } message: { Text("Copies already emailed or exported are separate.") }
    }
}

private struct DiagnosticShareSheet: UIViewControllerRepresentable {
    let file: URL
    let finish: () -> Void

    func makeUIViewController(context: Context) -> UIActivityViewController {
        let controller = UIActivityViewController(activityItems: [file], applicationActivities: nil)
        controller.completionWithItemsHandler = { _, _, _, _ in finish() }
        return controller
    }
    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}

private struct PhoneInformationView: View {
    var body: some View {
        Form {
            Section {
                Text(AppIdentity.displayName).font(.headline)
                Text("Version \(DiagnosticCompanion.build)").textSelection(.enabled)
                Text("The Watch can teach a full class on its own. Optional song timing and report delivery use this iPhone.")
            }
            Section("Privacy") {
                Text("No account, ads, tracking or automatic uploads. Reports move between your paired devices only after a request. They can reveal when you used the app.")
                Text("If you turn on Song countdown, your Watch can request playback timing and status from this iPhone. The app never sends song titles or audio. To stop sharing, open Song countdown and turn off Show on Watch.")
                Text("The latest received report replaces the previous one and is excluded from device backup. To delete it, open Diagnostics and choose Report options. Recipient copies are separate.")
                Text("Email is sent only when you confirm it in the composer. Your mail provider handles the sent message and attachment.")
                Link("Full privacy policy", destination: URL(string: "https://github.com/qayshp/TeachingTimer/blob/main/docs/PRIVACY.md")!)
            }
            Section("Support") {
                Text("teachingtimer@qays.net").textSelection(.enabled)
                Text("A description and approximate incident time are enough to start. Do not post raw reports publicly.")
            }
        }.navigationTitle("About & privacy")
    }
}

struct SupportMail: UIViewControllerRepresentable {
    let data: Data?
    let finish: (Bool) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(finish: finish) }
    func makeUIViewController(context: Context) -> MFMailComposeViewController {
        let controller = MFMailComposeViewController()
        controller.mailComposeDelegate = context.coordinator
        controller.setToRecipients(["teachingtimer@qays.net"])
        controller.setSubject(data == nil ? "\(AppIdentity.displayName) support" : "\(AppIdentity.displayName) diagnostic report")
        controller.setMessageBody("Please describe what happened and approximately when:\n\n", isHTML: false)
        if let data {
            controller.addAttachmentData(data, mimeType: "application/json", fileName: DiagnosticInbox.fileName)
        }
        return controller
    }
    func updateUIViewController(_ controller: MFMailComposeViewController, context: Context) {}
    final class Coordinator: NSObject, MFMailComposeViewControllerDelegate {
        let finish: (Bool) -> Void
        init(finish: @escaping (Bool) -> Void) { self.finish = finish }
        func mailComposeController(_ controller: MFMailComposeViewController, didFinishWith result: MFMailComposeResult, error: Error?) {
            finish(result == .failed || error != nil)
        }
    }
}
