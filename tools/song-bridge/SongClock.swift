// SPDX-License-Identifier: MPL-2.0

import Foundation

/// A bounded, per-launch local journal. No raw message payloads, error strings or player metadata.
struct Event: Encodable {
    let version = Request.currentVersion
    let kind: String
    var launch: UUID?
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

    static func answer(_ sample: Sample) -> Self {
        Self(kind: "answer", launch: sample.request.launch, sequence: sample.request.sequence,
             source: sample.source, status: sample.status)
    }

    static func response(_ request: Request, sample: Sample?, reason: SongClock.Reason,
                         roundTrip: Double, estimate: SongClock.Estimate?, error: Int?) -> Self {
        let silent = estimate?.source == .silent
        return Self(kind: error == nil ? "reply" : "failure", launch: request.launch,
                    sequence: request.sequence, source: sample?.source, status: sample?.status,
                    reason: reason, roundTrip: roundTrip, age: estimate?.ageBound,
                    seconds: silent ? estimate?.seconds : nil, lastTen: silent ? estimate?.lastTen : nil,
                    code: error, peerPhase: sample?.stage)
    }
}

/// A silent stopwatch, with explicit discontinuities even when two durations match.
struct Fixture {
    enum Mode: String, CaseIterable {
        case playing, paused, unknown
    }

    private var start: Double
    private var offset = 0.0
    private var changed = false
    private(set) var mode = Mode.playing
    let duration: Double

    init(start: Double, duration: Double = 45) {
        self.start = start
        self.duration = duration
    }

    func position(at now: Double) -> Double {
        min(duration, offset + (mode == .playing ? max(0, now - start) : 0))
    }

    func display(at now: Double) -> (title: String, remaining: Int) {
        let remaining = Int(ceil(duration - position(at: now)))
        return (remaining == 0 ? "Ended" : mode.rawValue.capitalized, remaining)
    }

    mutating func set(_ mode: Mode, at now: Double, position: Double? = nil) {
        offset = position ?? self.position(at: now)
        self.mode = mode
        start = now
        changed = true
    }

    mutating func read(at now: Double) -> (Status, Timing?) {
        defer { changed = false }
        guard mode == .playing else { return (mode == .paused ? .paused : .unknown, nil) }
        guard !changed else { return (.changed, nil) }
        let position = position(at: now)
        guard position < duration else { return (.ended, nil) }
        return (.playing, Timing(duration: duration, position: position, rate: 1))
    }
}

/// Per-process choice. A background wake after process death has no prior consent or stopwatch.
struct PhoneSource {
    private(set) var selected = Source.unavailable
    var fixture = Fixture(start: 0)

    mutating func foreground(at now: Double) {
        guard selected == .unavailable else { return }
        selected = .silent
        fixture = Fixture(start: now)
    }

    mutating func restart(at now: Double) {
        selected = .silent
        fixture.set(.playing, at: now, position: 0)
    }

    mutating func optIn() {
        selected = .music
    }

    mutating func read(at now: Double, music: () -> (Status, Timing?)) -> (Status, Timing?) {
        switch selected {
        case .unavailable: return (.unknown, nil)
        case .silent: return fixture.read(at: now)
        case .music: return music()
        }
    }
}

extension PhoneRead {
    typealias Port = (uid: String, route: String)

    static func volume<Output>(outputs: () -> [Output], port: (Output) -> Port?,
                               level: () -> Float) -> (route: String, level: Float)? {
        let start = outputs()
        guard start.count == 1, let before = port(start[0]), !before.uid.isEmpty else { return nil }
        let value = level()
        let end = outputs()
        guard (0...1).contains(value), end.count == 1, let after = port(end[0]),
              before == after else { return nil }
        return (before.route, value)
    }
}

/// OS permission is necessary but does not constitute a fresh in-app opt-in.
enum MusicAccess {
    case off, requesting, awaitingForeground, ready, denied

    mutating func begin(in phase: Stage) -> Bool {
        guard self == .off, phase == .active else { return false }
        self = .requesting
        return true
    }

    mutating func resolve(granted: Bool) {
        guard self == .requesting else { return }
        self = granted ? .awaitingForeground : .denied
    }

    mutating func permits(_ phase: Stage, authorized: @autoclosure () -> Bool) -> Bool {
        guard phase != .inactive, self == .ready || (self == .awaitingForeground && phase == .active)
        else { return false }
        guard authorized() else {
            self = .denied
            return false
        }
        self = .ready
        return true
    }
}
