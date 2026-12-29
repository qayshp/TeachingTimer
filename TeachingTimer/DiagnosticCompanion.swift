// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import WatchConnectivity
import OSLog

/// One transport for diagnostics and optional song timing. It never owns teaching state.
@MainActor
final class DiagnosticCompanion: NSObject, ObservableObject, WCSessionDelegate {
    static let shared = DiagnosticCompanion()
    @Published var status = "Checking companion…"
    @Published var installed: Bool?
    nonisolated static var build: String {
        let info = Bundle.main.infoDictionary ?? [:]
        return "\(info["CFBundleShortVersionString"] as? String ?? "?") (\(info["CFBundleVersion"] as? String ?? "?"))"
    }
    @Published private(set) var connection = "Activating…"
    @Published private var connectionHistory = DiagnosticConnectionHistory()
    var events: [DiagnosticConnectionHistory.Entry] { connectionHistory.entries }
    @Published private var request = DiagnosticRequest.Pending()
    var requesting: Bool { request.id != nil }
    @Published private(set) var peerBuild: String?
    var prepareReport: (@MainActor (DiagnosticReportFormat.Window) async throws -> URL)?
    private let logger = Logger(subsystem: "net.qays.TeachingTimer", category: "DiagnosticCompanion")

    private func record(_ event: String) {
        logger.notice("\(event, privacy: .public)")
        connectionHistory.record("\(Date().formatted(date: .omitted, time: .standard)) · \(event)")
        guard let transport else { return }
        connection = "Activation \(transport.activationState.rawValue) · installed \(installed.map(String.init) ?? "unknown") · reachable \(transport.isReachable) · queued \(transport.outstandingFileTransfers.count)"
    }
    private var preparing = false
#if os(iOS)
    nonisolated private let inbox = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)
        .first.map(DiagnosticInbox.Store.init(applicationSupport:))
    @Published private(set) var received: DiagnosticInbox.Receipt?

    func restoreSavedReportIfNeeded() {
        if received == nil { received = inbox?.restoreIfNeeded() }
    }

    func deleteReport(_ id: UUID) throws -> Bool {
        guard let inbox else { return false }
        defer { received = inbox.current }
        return try inbox.delete(id)
    }
#endif
    private var transport: WCSession?
    var pendingFiles: Set<URL> { Set(transport?.outstandingFileTransfers.map { $0.file.fileURL } ?? []) }

    override private init() {
        super.init()
#if os(iOS)
        received = inbox?.current
        SongCountdownSettings.shared.publish = { [weak self] in self?.publishSongMode($0) }
#endif
        guard WCSession.isSupported() else { status = "Companion connection unavailable."; return }
        let session = WCSession.default
        transport = session
        session.delegate = self
        session.activate()
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(8))
            if self.installed == nil { self.status = "Couldn’t check companion. Tap Check connection to retry." }
        }
    }

    func checkConnection() {
        guard let transport else { return }
        if transport.activationState == .activated { updateInstallation() }
        else { transport.activate() }
        record("Connection checked")
    }

    private func updateInstallation() {
        guard let transport, transport.activationState == .activated else { return }
#if os(watchOS)
        installed = transport.isCompanionAppInstalled
        SongCountdown.shared.update(transport)
        if !requesting { status = installed == true ? "Ready to send to iPhone." : "Install \(AppIdentity.displayName) on your iPhone to email reports. The phone app is optional for teaching." }
#else
        guard transport.isPaired else {
            installed = false
            if !requesting { status = "No Apple Watch is paired with this iPhone." }
            return
        }
        installed = transport.isWatchAppInstalled
        publishSongMode(SongCountdownSettings.shared.mode)
        if !requesting { status = installed == true ? "Ready to request a report." : "Install \(AppIdentity.displayName) on your paired Watch." }
#endif
    }

#if os(iOS)
    private func publishSongMode(_ mode: SongMode) {
        guard let transport, transport.activationState == .activated,
              transport.isPaired, transport.isWatchAppInstalled else { return }
        var context = transport.applicationContext
        if context[SongMode.contextKey] as? String == mode.rawValue { return }
        context[SongMode.contextKey] = mode.rawValue
        // Only a mode is queued. A stale Watch setting cannot grant phone
        // access. The phone checks the live opt-in on every timing request.
        do { try transport.updateApplicationContext(context) }
        catch { record("Couldn’t sync song setting. Check connection to retry.") }
    }

    nonisolated func session(_ session: WCSession, didReceiveMessageData data: Data,
                             replyHandler: @escaping (Data) -> Void) {
        guard let request = Request.decode(data) else { replyHandler(Data()); return }
        let reply = CompanionReply(replyHandler)
        Task { @MainActor in
            let settings = SongCountdownSettings.shared
            let sample = settings.read(request)
            let answer = SongAnswer(mode: settings.mode, sample: sample)
            reply.send((try? JSONEncoder().encode(answer)) ?? Data())
        }
    }
#else
    nonisolated func session(_ session: WCSession, didReceiveApplicationContext context: [String: Any]) {
        Task { @MainActor in self.refreshSongLink() }
    }

    private func refreshSongLink() {
        if let transport { SongCountdown.shared.update(transport) }
    }
#endif

    func requestReport(window: DiagnosticReportFormat.Window) {
        guard !requesting else { return }
        guard let transport, transport.activationState == .activated, installed == true else {
            status = "Companion is not ready. Try again after opening both apps."; return
        }
        guard transport.isReachable else {
            status = "Open \(AppIdentity.displayName) on your Watch, then try again."; return
        }
        guard let id = request.begin() else { return }
        status = "Requesting report…"
        record("Request started: \(window.rawValue)")
        transport.sendMessage(["request": "diagnostics-v2", "window": window.rawValue, "requestID": id.uuidString], replyHandler: { response in
            let accepted = response["received"] as? Bool == true
            let reason = response["reason"] as? String ?? "unknown"
            let build = response["build"] as? String
            Task { @MainActor in
                guard self.request.id == id else { return }
                self.peerBuild = build
                self.record("Watch reply: \(accepted ? "queued" : reason)")
                self.status = accepted ? "Report queued on Watch. Waiting for transfer…" : DiagnosticRequest.failureMessage(reason: reason)
                if !accepted { self.request.finish(id) }
            }
        }, errorHandler: { error in
            let code = (error as NSError).code
            Task { @MainActor in
                guard self.request.id == id else { return }
                self.record("Request failed: WC error \(code)")
                self.status = "Couldn’t contact Watch (\(code)). Open both apps and retry."
                self.request.finish(id)
            }
        })
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(60))
            guard self.request.id == id else { return }
            self.request.finish(id)
            self.status = "Report has not arrived. Check connection and retry; a queued transfer may still arrive later."
            self.record("Request wait expired; delivery unconfirmed")
        }
    }

    @discardableResult
    func send(_ url: URL, requestID: UUID? = nil) -> Bool {
        guard let transport, transport.activationState == .activated, installed == true else {
            status = "Install and open the optional iPhone app, then retry."; return false
        }
        guard transport.outstandingFileTransfers.isEmpty else {
            status = "A report is already waiting to transfer."; return false
        }
        var metadata = ["kind": "diagnostics-v1"]
        if let requestID { metadata["requestID"] = requestID.uuidString }
        transport.transferFile(url, metadata: metadata)
        status = "Waiting to transfer to iPhone…"
        record("Report queued for paired device")
        return true
    }

    nonisolated func session(_ session: WCSession, activationDidCompleteWith activationState: WCSessionActivationState, error: Error?) {
        let errorCode = (error as NSError?)?.code
        Task { @MainActor in
            if errorCode != nil { self.status = "Couldn’t check companion. Try reopening the app." }
            else { self.updateInstallation() }
            self.record("Activation callback: \(activationState.rawValue), error \(errorCode.map(String.init) ?? "none")")
        }
    }
#if os(watchOS)
    nonisolated func sessionCompanionAppInstalledDidChange(_ session: WCSession) {
        Task { @MainActor in self.updateInstallation() }
    }
#else
    nonisolated func sessionDidBecomeInactive(_ session: WCSession) {}
    nonisolated func sessionDidDeactivate(_ session: WCSession) { session.activate() }
    nonisolated func sessionWatchStateDidChange(_ session: WCSession) {
        Task { @MainActor in self.updateInstallation() }
    }
#endif
    nonisolated func session(_ session: WCSession, didReceiveMessage message: [String: Any], replyHandler: @escaping ([String: Any]) -> Void) {
        let protocolName = message["request"] as? String
        guard protocolName == "diagnostics-v1" || protocolName == "diagnostics-v2" else {
            replyHandler(["received": false, "reason": "update-required", "build": Self.build]); return
        }
        let requestID = (message["requestID"] as? String).flatMap(UUID.init(uuidString:))
        guard protocolName != "diagnostics-v2" || requestID != nil else {
            replyHandler(["received": false, "reason": "invalid-request", "build": Self.build]); return
        }
        let windowValue = message["window"] as? String ?? DiagnosticReportFormat.Window.lastTwoHours.rawValue
        let reply = CompanionReply(replyHandler)
        Task { @MainActor in
            guard let window = DiagnosticReportFormat.Window(rawValue: windowValue) else {
                reply.finish(accepted: false, reason: "invalid-window", build: Self.build); return
            }
            guard !self.preparing, self.pendingFiles.isEmpty, let prepare = self.prepareReport else {
                self.record("Request rejected: busy or provider unavailable")
                reply.finish(accepted: false, reason: "busy-or-not-ready", build: Self.build)
                return
            }
            self.preparing = true
            defer { self.preparing = false }
            let outcome = await DiagnosticRequest.enqueue(window: window, prepare: prepare, send: { self.send($0, requestID: requestID) })
            self.record("Report request outcome: \(outcome)")
            if outcome == .preparationFailed { self.status = "Couldn’t prepare report. Try from Watch Help." }
            reply.finish(accepted: outcome == .queued, reason: outcome.rawValue, build: Self.build)
        }
    }

    nonisolated func sessionReachabilityDidChange(_ session: WCSession) {
        Task { @MainActor in
            self.record("Reachability changed")
#if os(watchOS)
            self.refreshSongLink()
#endif
        }
    }

    nonisolated func session(_ session: WCSession, didFinish fileTransfer: WCSessionFileTransfer, error: Error?) {
        let failed = error != nil
        let code = (error as NSError?)?.code
        Task { @MainActor in
            self.record("Transfer finished: \(code.map(String.init) ?? "no error")")
            self.status = failed ? "Transfer failed. Prepare and send again." : "Transfer completed. Open \(AppIdentity.displayName) on iPhone to email the report."
        }
    }

#if os(iOS)
    nonisolated func session(_ session: WCSession, didReceive file: WCSessionFile) {
        let requestID = (file.metadata?["requestID"] as? String).flatMap(UUID.init(uuidString:))
        // Copy before returning: Watch Connectivity removes its temporary file.
        guard file.metadata?["kind"] as? String == "diagnostics-v1" else { return }
        do {
            guard let inbox else { throw CocoaError(.fileNoSuchFile) }
            let report = try DiagnosticInbox.read(file.fileURL)
            try inbox.install(report)
            DispatchQueue.main.async {
                // Another transfer or delete may have finished before this update.
                self.received = inbox.current
                let matched = self.request.finish(requestID)
                self.record("Report saved; matches pending request: \(matched)")
                if !self.requesting, self.received != nil {
                    self.status = "Report received. Check the time and window in Saved report before emailing support."
                }
            }
        } catch {
            DispatchQueue.main.async {
                if self.request.finish(requestID) || !self.requesting {
                    self.status = "Couldn’t save the report. Request it again."
                }
                self.record("Report could not be saved")
            }
        }
    }
#endif
}

/// WCSession owns the callback until handed to this box. A lock consumes it once;
/// no caller can invoke or access it concurrently across the delegate/actor hop.
private final class CompanionReply<Payload>: @unchecked Sendable {
    private let lock = NSLock()
    private var callback: ((Payload) -> Void)?
    init(_ callback: @escaping (Payload) -> Void) { self.callback = callback }

    func send(_ payload: Payload) {
        lock.lock()
        let reply = callback
        callback = nil
        lock.unlock()
        reply?(payload)
    }

    func finish(accepted: Bool, reason: String, build: String) where Payload == [String: Any] {
        send(["received": accepted, "reason": reason, "build": build])
    }
}
