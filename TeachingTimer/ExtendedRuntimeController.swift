// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation
#if !CONTROLLER_CHECKS
import WatchKit
#else
import Combine
#endif
import OSLog

@MainActor
final class ExtendedRuntimeController: NSObject, ObservableObject {
    enum Phase: Equatable { case idle, starting, running, expiring, expired, interrupted, stopped, failed(String) }
    enum RenewalPolicy { case automatic, userInitiated }
    @Published private(set) var phase: Phase = .idle
    @Published private(set) var needsRestart = false
    @Published private(set) var startedAt: Date?
    var renewalPolicy: RenewalPolicy = .automatic
    private var runtimeSession: WKExtendedRuntimeSession?
    private var renewalPending = false
    private var stopRequested = false
    // An explicit Start may arrive while the previous session is still ending.
    // Bind it to its class so an old callback cannot start a replacement class.
    private var pendingExplicitStartClassID: Date?
    private let log = Logger(subsystem: Bundle.main.bundleIdentifier ?? "net.qays.TeachingTimer", category: "Runtime")
    private let diagnostics: RuntimeDiagnostics
    private let intentStore: RuntimeIntentStore
    private var classContext: ClassContext?
    private var classWasSynchronized = false
    private let launchID = UUID().uuidString
    private let launchInstant = ContinuousClock().now
    private var runtimeID: String?
    private var expirationWarningReceived = false
    private var earlyHandoffRequested = false
    private var automaticReplacement = false
    private(set) var lastSceneState = "unknown"

    var diagnosticContext: [String: String] {
        ["runtimeID": runtimeID ?? "none", "runtimePhase": String(describing: phase),
         "sceneState": lastSceneState]
    }

    override init() {
        diagnostics = RuntimeDiagnostics()
        intentStore = RuntimeIntentStore()
        super.init()
        record("app_launched", extra: [
            "version": Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "unknown",
            "build": Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "unknown",
            "revision": Self.buildMetadata["revision"] ?? "unknown",
            "builtAt": Self.buildMetadata["builtAt"] ?? "unknown",
            "os": ProcessInfo.processInfo.operatingSystemVersionString
        ])
        recordPersistenceEvents(intentStore.takePersistenceEvents())
    }

    private static var buildMetadata: [String: String] {
        guard let url = Bundle.main.url(forResource: "BuildInfo", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let metadata = try? PropertyListDecoder().decode([String: String].self, from: data) else { return [:] }
        return metadata
    }

#if CONTROLLER_CHECKS
    init(journal: RuntimeDiagnostics,
         intentStore: RuntimeIntentStore? = nil) {
        diagnostics = journal
        self.intentStore = intentStore ?? RuntimeIntentStore(defaults: UserDefaults(suiteName: UUID().uuidString)!)
        super.init()
    }
#endif

    func recordPersistenceEvents(_ events: [PersistenceEvent]) {
        for event in events { record(event.name, extra: event.details) }
    }

    func diagnosticSnapshots() async -> (runtime: LandmarkDiagnostics.Snapshot, interface: LandmarkDiagnostics.Snapshot) {
        await diagnostics.snapshots()
    }

    private func record(_ event: String, extra: [String: String] = [:]) {
        var details = extra
        details["launchID"] = launchID
        details["runtimeID"] = runtimeID
        details["phase"] = String(describing: phase)
        switch WKApplication.shared().applicationState {
        case .active: details["appState"] = "active"
        case .inactive: details["appState"] = "inactive"
        case .background: details["appState"] = "background"
        @unknown default: details["appState"] = "unknown"
        }
        details["appStateCode"] = String(WKApplication.shared().applicationState.rawValue)
        let elapsed = launchInstant.duration(to: ContinuousClock().now).components
        details["launchElapsedSeconds"] = String(Double(elapsed.seconds) + Double(elapsed.attoseconds) / 1e18)
        details["renewalPolicy"] = String(describing: renewalPolicy)
        details["renewalPending"] = String(renewalPending)
        details["stopRequested"] = String(stopRequested)
        details["savedRuntimeIntent"] = intentStore.value?.state.rawValue ?? "none"
        if let id = intentStore.value?.classID {
            details["intentClassID"] = ISO8601DateFormatter().string(from: id)
        }
        details["expirationWarningReceived"] = String(expirationWarningReceived)
        details["earlyHandoffRequested"] = String(earlyHandoffRequested)
        details["automaticReplacement"] = String(automaticReplacement)
        if let startedAt {
            details["startedAt"] = ISO8601DateFormatter().string(from: startedAt)
            details["elapsedWallSeconds"] = String(Date().timeIntervalSince(startedAt))
        }
        if let expiration = runtimeSession?.expirationDate {
            details["expirationDate"] = ISO8601DateFormatter().string(from: expiration)
        }
        diagnostics.record(event, details: details)
    }

    func applicationStateChanged(_ state: String, details: [String: String] = [:]) {
        var fields = details
        fields["previousSceneState"] = lastSceneState
        fields["sceneState"] = state
        lastSceneState = state
        record("scene_state_changed", extra: fields)
    }

    /// Shares the bounded, off-main runtime journal and launch/runtime IDs.
    /// Does not publish state, change renewal intent, or touch the session.
    func recordInterfaceEvent(_ event: String, details: [String: String]) {
        var fields = details
        fields["category"] = "interface"
        fields["sceneState"] = lastSceneState
        record(event, extra: fields)
    }
    var isActive: Bool {
        switch phase { case .starting, .running, .expiring: true; default: false }
    }
    func actionTitle(hasClass: Bool) -> String {
        if phase == .starting { return "Starting…" }
        if isActive { return "Stop session" }
        if !hasClass { return "Start class" }
        return startedAt == nil ? "Start session" : "Resume session"
    }
    var statusText: String {
        switch phase {
        case .idle:
            // Relaunch retains the need for a manual start, but no native failure details.
            needsRestart && intentStore.value?.state == .manualRecovery ? "Wrist-down session off" : ""
        case .starting: "Starting session…"
        case .running: "Session active"
        case .expiring:
            earlyHandoffRequested ? "Renewing session…" :
                (renewalPolicy == .automatic ? "Raise wrist to renew" : "Session ending")
        case .expired: "Session ended"
        case .interrupted: "Session interrupted"
        case .stopped: "Session stopped"
        case .failed(let message):
            message == "Raise wrist, then restart runtime"
                ? "Raise wrist to resume"
                : (startedAt == nil ? "Couldn’t start session" : "Session interrupted")
        }
    }
    func start(automatically: Bool = false) {
        if classWasSynchronized {
            guard let classContext, !classContext.shouldRetire(at: Date()) else { return }
        }
        if !automatically {
            saveIntent(.running)
            if stopRequested, runtimeSession != nil, let classContext {
                pendingExplicitStartClassID = classContext.initialStartPressedAt
                record("start_deferred_until_invalidation")
                return
            }
        }
        guard !isActive, runtimeSession == nil else { return }
        pendingExplicitStartClassID = nil
        let parentID = runtimeID
        automaticReplacement = automatically
        expirationWarningReceived = false
        earlyHandoffRequested = false
        runtimeID = UUID().uuidString
        startedAt = nil
        record("start_requested", extra: ["replacesRuntimeID": automatically ? (parentID ?? "none") : "none"])
        guard WKApplication.shared().applicationState == .active else {
            needsRestart = true
            phase = .failed("Raise wrist, then restart runtime")
            log.error("Runtime start deferred: application is not active")
            record("start_rejected_inactive")
            if automatically { record("automatic_restart_failed", extra: ["cause": "inactive_before_start"]) }
            return
        }
        stopRequested = false
        renewalPending = false
        needsRestart = false
        earlyHandoffRequested = false
        startedAt = nil
        let replacement = WKExtendedRuntimeSession()
        replacement.delegate = self
        runtimeSession = replacement
        phase = .starting
        log.notice("Requesting runtime; awaiting delegate confirmation")
        replacement.start()
    }
    func stop(source: String = "runtime_button", details: [String: String] = [:]) {
        pendingExplicitStartClassID = nil
        saveIntent(.stopped)
        record("stop_requested", extra: details.merging(["source": source]) { _, source in source })
        stopRequested = true
        renewalPending = false
        needsRestart = false
        // A start in flight is invalidated only after didStart confirms it.
        if runtimeSession?.state == .running { runtimeSession?.invalidate() }
        if runtimeSession == nil { phase = .stopped }
    }
    func applicationBecameActive() {
        if let classContext, classContext.shouldRetire(at: Date()) {
            stop(source: "recovery_class_retired")
            intentStore.save(nil)
            recordPersistenceEvents(intentStore.takePersistenceEvents())
            return
        }
        if startPendingExplicitRequestIfReady() { return }
        if attemptEarlyHandoff() { return }
        guard renewalPending, renewalPolicy == .automatic, runtimeSession == nil, !stopRequested else { return }
        guard sceneAndApplicationAreActive else { return }
        record("automatic_restart_attempt")
        // Consume the intent before trying: a rejected start keeps the manual
        // fallback rather than retrying on every later scene transition.
        renewalPending = false
        start(automatically: true)
    }

    /// Call before recovery and before an explicit Start for a newly created
    /// class. Repeated scene/appearance callbacks cannot re-arm failed attempts.
    func synchronizeClass(_ context: ClassContext?) {
        let changed = !classWasSynchronized || classContext?.initialStartPressedAt != context?.initialStartPressedAt
        classContext = context
        classWasSynchronized = true
        guard changed else { return }
        if pendingExplicitStartClassID != context?.initialStartPressedAt {
            pendingExplicitStartClassID = nil
        }
        guard let context, !context.shouldRetire(at: Date()) else {
            if isActive || renewalPending { stop(source: "recovery_no_current_class") }
            intentStore.save(nil)
            recordPersistenceEvents(intentStore.takePersistenceEvents())
            renewalPending = false
            return
        }
        guard let intent = intentStore.value, intent.classID == context.initialStartPressedAt else {
            // Older installs have no saved intent. Do not guess whether the
            // user intentionally stopped; one explicit Start establishes it.
            intentStore.save(nil)
            recordPersistenceEvents(intentStore.takePersistenceEvents())
            renewalPending = false
            record("runtime_intent_unavailable")
            return
        }
        if runtimeSession == nil {
            stopRequested = intent.state == .stopped
            renewalPending = intent.state == .running
            needsRestart = intent.state != .stopped
            if stopRequested { phase = .stopped }
        }
        record("runtime_intent_restored")
    }

    private func saveIntent(_ state: RuntimeIntent.State) {
        guard let context = classContext else { return }
        intentStore.save(RuntimeIntent(classID: context.initialStartPressedAt, state: state))
        recordPersistenceEvents(intentStore.takePersistenceEvents())
    }

    private var sceneAndApplicationAreActive: Bool {
        lastSceneState == "active" && WKApplication.shared().applicationState == .active
    }

    @discardableResult
    private func startPendingExplicitRequestIfReady() -> Bool {
        guard let requestedClassID = pendingExplicitStartClassID else { return false }
        guard let classContext, classContext.initialStartPressedAt == requestedClassID,
              !classContext.shouldRetire(at: Date()),
              intentStore.value?.classID == requestedClassID,
              intentStore.value?.state == .running else {
            pendingExplicitStartClassID = nil
            return false
        }
        // The old invalidation and the next active callback may arrive in either
        // order. The user may lower their wrist while invalidation is pending;
        // native active alone does not establish WatchKit start eligibility.
        guard runtimeSession == nil, sceneAndApplicationAreActive else { return true }
        pendingExplicitStartClassID = nil
        record("deferred_explicit_start_ready")
        start()
        return true
    }

    @discardableResult
    private func attemptEarlyHandoff() -> Bool {
        guard let session = runtimeSession, session.state == .running else { return false }
        if earlyHandoffRequested { return true }
        guard RuntimeRenewalRules.canHandoff(
            warned: expirationWarningReceived, expiration: session.expirationDate, now: Date(),
            active: sceneAndApplicationAreActive,
            automatic: renewalPolicy == .automatic, stopped: stopRequested) else { return false }
        earlyHandoffRequested = true
        renewalPending = true
        record("early_handoff_requested", extra: ["secondsRemaining": String(session.expirationDate?.timeIntervalSinceNow ?? 0)])
        // Keep the old object until its delegate confirms invalidation. Never overlap sessions.
        session.invalidate()
        return true
    }
}

// WatchKit's delegate is nonisolated and its session is not Sendable. Transfer
// only an identity token; all session API access stays on the controller's actor.
// Retaining the object prevents address reuse while a queued callback is waiting.
// This does not make the native session itself Sendable or expose it to callers.
private final class RuntimeSessionIdentity: @unchecked Sendable {
    private let retainedSession: WKExtendedRuntimeSession

    init(_ session: WKExtendedRuntimeSession) {
        retainedSession = session
    }

    func matches(_ session: WKExtendedRuntimeSession) -> Bool {
        retainedSession === session
    }
}

extension ExtendedRuntimeController: WKExtendedRuntimeSessionDelegate {
    nonisolated func extendedRuntimeSessionDidStart(_ session: WKExtendedRuntimeSession) {
        let identity = RuntimeSessionIdentity(session)
        Task { @MainActor in
            guard let session = runtimeSession, identity.matches(session) else { return }
            if stopRequested {
                session.invalidate()
                return
            }
            startedAt = Date()
            phase = .running
            needsRestart = false
            record("runtime_started")
            if automaticReplacement { record("automatic_restart_succeeded") }
            log.notice("Runtime confirmed running")
        }
    }
    nonisolated func extendedRuntimeSessionWillExpire(_ session: WKExtendedRuntimeSession) {
        let identity = RuntimeSessionIdentity(session)
        Task { @MainActor in
            guard let session = runtimeSession, identity.matches(session), !stopRequested else { return }
            phase = .expiring
            expirationWarningReceived = true
            renewalPending = renewalPolicy == .automatic
            record("runtime_will_expire")
            if !attemptEarlyHandoff() {
                record("early_handoff_deferred", extra: ["cause": "inactive_or_policy_or_outside_window"])
            }
        }
    }
    nonisolated func extendedRuntimeSession(_ session: WKExtendedRuntimeSession,
        didInvalidateWith reason: WKExtendedRuntimeSessionInvalidationReason, error: (any Error)?) {
        let identity = RuntimeSessionIdentity(session)
        Task { @MainActor in
            guard let session = runtimeSession, identity.matches(session) else { return }
            let failure = error as NSError?
            let reasonName: String
            switch reason {
            case .none: reasonName = "normal_end"
            case .error: reasonName = "error"
            case .expired: reasonName = "expired"
            case .resignedFrontmost: reasonName = "resigned_frontmost"
            case .suppressedBySystem: reasonName = "suppressed_by_system"
            case .sessionInProgress: reasonName = "session_already_in_progress"
            @unknown default: reasonName = "unknown"
            }
            var details = ["reason": reasonName, "reasonCode": String(reason.rawValue)]
            if let failure {
                details["errorDomain"] = failure.domain
                details["errorCode"] = String(failure.code)
                details["errorDescription"] = failure.localizedDescription
                if let underlying = failure.userInfo[NSUnderlyingErrorKey] as? NSError {
                    details["underlyingErrorDomain"] = underlying.domain
                    details["underlyingErrorCode"] = String(underlying.code)
                    details["underlyingErrorDescription"] = underlying.localizedDescription
                }
            }
            // Persist before replacing the session or taking the manual-stop branch.
            record("runtime_invalidated", extra: details)
            log.notice("Runtime invalidated: reason=\(reason.rawValue), domain=\(failure?.domain ?? "none", privacy: .public), code=\(failure?.code ?? 0), appState=\(WKApplication.shared().applicationState.rawValue)")
            let wasRunning = startedAt != nil
            let expirationError = reason == .error && RuntimeRenewalRules.isExpirationError(
                warned: expirationWarningReceived, expiration: session.expirationDate,
                now: Date(), domain: failure?.domain, code: failure?.code)
            let earlyEnd = earlyHandoffRequested && reason == .none
            let eligible = wasRunning && (earlyEnd || expirationError || reason == .expired || reason == .resignedFrontmost)
            record("renewal_decision", extra: ["eligible": String(eligible && !stopRequested && renewalPolicy == .automatic),
                "cause": stopRequested ? "explicit_stop" : (!wasRunning ? "session_never_started" :
                    (earlyEnd ? "early_handoff" : (expirationError ? "expiration_associated_error" : reasonName)))])
            runtimeSession = nil
            earlyHandoffRequested = false
            if stopRequested {
                phase = .stopped
                startPendingExplicitRequestIfReady()
                return
            }
            needsRestart = true
            if eligible {
                phase = reason == .expired ? .expired : .interrupted
                renewalPending = renewalPolicy == .automatic
                record("runtime_restart_evaluated", extra: ["trigger": reasonName])
                log.notice("Runtime ended with renewable reason; evaluating restart")
                if renewalPending {
                    // The active-scene callback may precede this invalidation
                    // callback. Handle that ordering here as well as on return.
                    if WKApplication.shared().applicationState == .active { applicationBecameActive() }
                    else {
                        record("renewal_deferred_inactive")
                        log.error("Renewal deferred while inactive; Restart fallback available")
                    }
                }
            } else {
                renewalPending = false
                saveIntent(.manualRecovery)
                let message = error?.localizedDescription ?? "Runtime ended (reason \(reason.rawValue))"
                phase = .failed(message)
                if automaticReplacement && !wasRunning { record("automatic_restart_failed", extra: ["cause": reasonName]) }
                log.error("Runtime or renewal failed: \(message, privacy: .public)")
            }
        }
    }
}
