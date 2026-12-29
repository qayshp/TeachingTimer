// SPDX-License-Identifier: MPL-2.0

import SwiftUI
import WatchConnectivity

/// A bounded, per-launch local journal. No raw message payloads, error strings or player metadata.
struct Event: Encodable {
    let kind: String
    var sequence: Int?
    var source: Source?
    var status: Status?
    var reason: SongClock.Reason?
    var roundTrip: Double?
    var age: Double?
    var seconds: Int?
    var lastTen: Bool?
    var route: String?
    var level: Float?
    var code: Int?
    var time: Double?
    var wall: Double?
    var phase: Stage?
    var peerPhase: Stage?
    var activation: Int?
    var reachable: Bool?
    var installed: Bool?
}

@MainActor @Observable
final class Bridge: NSObject, WCSessionDelegate {
    static let shared = Bridge()

    let clock = ElapsedClock()
    private(set) var stage = Stage.inactive
    private(set) var connected = false
    private(set) var link = "Starting"
    private(set) var logging = true
    private var transport: WCSession?
    private var journal: FileHandle?
    private var events = 0
    #if os(iOS)
    let phone = Phone()
    #else
    let face = Face()
    #endif

    override private init() {
        super.init()
        #if os(iOS) && targetEnvironment(simulator)
        if PhoneChecks.enabled { return }
        #endif
        do {
            let url = URL.cachesDirectory.appending(path: "SongBridge.jsonl")
            try Data().write(to: url, options: .atomic)
            journal = try FileHandle(forWritingTo: url)
        } catch {
            logging = false
        }
        #if os(watchOS) && targetEnvironment(simulator)
        if Face.preview {
            link = "Local preview"
            connected = true
            record(Event(kind: "previewStart"))
            return
        }
        #endif
        guard WCSession.isSupported() else {
            link = "Unsupported"
            record(Event(kind: "unsupported"))
            return
        }
        let session = WCSession.default
        transport = session
        session.delegate = self
        record(Event(kind: "starting"))
        session.activate()
    }

    func record(_ event: Event) {
        guard let journal, events < 4096 else { logging = false; return }
        var event = event
        event.time = clock.now
        // Wall time is for offline comparison with other local journals only.
        event.wall = Date().timeIntervalSince1970
        event.phase = stage
        do {
            var data = try JSONEncoder().encode(event)
            data.append(10)
            try journal.write(contentsOf: data)
            events += 1
        } catch {
            logging = false
            self.journal = nil
        }
    }

    func change(_ phase: ScenePhase) {
        #if os(iOS) && targetEnvironment(simulator)
        if PhoneChecks.enabled { return }
        #endif
        stage = phase == .active ? .active : phase == .background ? .background : .inactive
        record(Event(kind: "scene"))
        #if os(watchOS)
        if stage != .active { face.reset() }
        #else
        if stage == .active { phone.foreground(on: self) }
        else { phone.volume = nil }
        #endif
        refresh()
    }

    func refresh(_ event: String? = nil, code: Int? = nil) {
        guard let session = transport else { return }
        let activated = session.activationState == .activated
        let reachable = activated && session.isReachable
        #if os(watchOS)
        let installed = activated && session.isCompanionAppInstalled
        if !reachable { face.reset() }
        #else
        let installed = activated && session.isPaired && session.isWatchAppInstalled
        #endif
        // Installation metadata and live reachability can disagree in Simulator.
        // Attempt a real request if reachable. Only verified replies can produce an estimate.
        let message = !activated ? "Activating" : !reachable ? "Unreachable" :
            installed ? "Reachable" : "Peer unverified"
        if event != nil || link != message {
            link = message
            connected = reachable
            record(Event(kind: event ?? "link", code: code, activation: session.activationState.rawValue,
                         reachable: activated ? reachable : nil, installed: activated ? installed : nil))
        }
    }

    nonisolated func session(_ session: WCSession,
                             activationDidCompleteWith activationState: WCSessionActivationState,
                             error: Error?) {
        let code = (error as NSError?)?.code
        Task { @MainActor in self.refresh("activation", code: code) }
    }

    nonisolated func sessionReachabilityDidChange(_ session: WCSession) {
        Task { @MainActor in self.refresh("reachability") }
    }

    #if os(iOS)
    nonisolated func sessionDidBecomeInactive(_ session: WCSession) {
        Task { @MainActor in self.refresh("inactive") }
    }

    nonisolated func sessionDidDeactivate(_ session: WCSession) {
        session.activate()
    }

    nonisolated func sessionWatchStateDidChange(_ session: WCSession) {
        Task { @MainActor in self.refresh("peer") }
    }

    nonisolated func session(_ session: WCSession, didReceiveMessageData messageData: Data,
                             replyHandler: @escaping (Data) -> Void) {
        guard messageData.count <= 128,
              let request = try? JSONDecoder().decode(Request.self, from: messageData),
              request.version == 1, request.sequence > 0 else {
            replyHandler(Data())
            return
        }
        let reply = Reply(replyHandler)
        Task { @MainActor in
            let sample = self.phone.read(request, on: self)
            reply.send((try? JSONEncoder().encode(sample)) ?? Data())
            self.record(Event(kind: "answer", sequence: request.sequence, source: sample.source,
                              status: sample.status))
        }
    }
    #else
    nonisolated func sessionCompanionAppInstalledDidChange(_ session: WCSession) {
        Task { @MainActor in self.refresh("peer") }
    }

    func poll() {
        #if targetEnvironment(simulator)
        if Face.preview {
            face.previewTick(on: self)
            return
        }
        #endif
        refresh()
        guard stage == .active, connected, let transport, transport.activationState == .activated,
              transport.isReachable else { return }
        face.request(on: self, session: transport)
    }
    #endif
}

#if os(iOS)
/// The delegate hands its single-use reply to the main actor without transferring a WCSession.
private final class Reply: @unchecked Sendable {
    private let lock = NSLock()
    private var handler: ((Data) -> Void)?

    init(_ handler: @escaping (Data) -> Void) { self.handler = handler }

    func send(_ data: Data) {
        lock.lock()
        let callback = handler
        handler = nil
        lock.unlock()
        callback?(data)
    }
}
#endif

@main
struct SongBridgeApp: App {
    @Environment(\.scenePhase) private var phase
    private let bridge = Bridge.shared

    var body: some Scene {
        WindowGroup {
            #if os(iOS) && targetEnvironment(simulator)
            if PhoneChecks.enabled { PhoneChecks() }
            else { PhoneScreen(bridge: bridge) }
            #elseif os(iOS)
            PhoneScreen(bridge: bridge)
            #else
            WatchScreen(bridge: bridge)
            #endif
        }
        .onChange(of: phase, initial: true) { _, phase in bridge.change(phase) }
    }
}
