// SPDX-License-Identifier: MPL-2.0

import Foundation

/// Each process has its own epoch. Never subtract a phone timestamp from a Watch timestamp.
struct ElapsedClock {
    private let origin = ContinuousClock.now

    var now: Double {
        let parts = origin.duration(to: .now).components
        return Double(parts.seconds) + Double(parts.attoseconds) / 1e18
    }
}

enum Stage: String, Codable {
    case active, inactive, background
}

enum Source: String, Codable {
    case unavailable, silent, music
}

enum Status: String, Codable {
    case playing, paused, changed, unknown, denied, ended
}

struct Timing: Codable {
    let duration: Double
    let position: Double
    let rate: Double

    var valid: Bool {
        duration.isFinite && duration > 0 && duration <= 86_400 &&
            position.isFinite && position >= 0 && position < duration && rate == 1
    }
}

struct Request: Codable, Equatable {
    static let currentVersion = 2
    let version: Int
    let launch: UUID
    let sequence: Int

    static func decode(_ data: Data) -> Self? {
        guard data.count <= 128,
              let value = try? JSONDecoder().decode(Self.self, from: data),
              value.version == currentVersion, (1...1_000_000).contains(value.sequence),
              value.launch.uuid.6 >> 4 == 4, value.launch.uuid.8 >> 6 == 2 else { return nil }
        return value
    }
}

/// Only a fresh, per-request reading. No device or media identity, title, artwork, audio or route.
struct Sample: Codable {
    let request: Request
    let stage: Stage
    let source: Source
    let sampledAt: Double
    let status: Status
    let timing: Timing?
}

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

/// Pure model of the Watch. Durations and timestamps are monotonic seconds.
struct SongClock {
    enum Reason: String, Encodable {
        case waiting, offline, timeout, invalid, changed, paused, denied, unknown, ended, steady
    }

    struct Estimate {
        let seconds: Int
        let lastTen: Bool
        let source: Source
        let ageBound: Double
    }

    private struct Reading {
        let stage: Stage
        let source: Source
        let timing: Timing
        let sampledAt: Double
        let sent: Double
        let received: Double
        var possibleEnd: ClosedRange<Double>
        // Even a barely detectable forward seek should never extend the
        // display beyond the newest sample's own conservative cutoff.
        var earliestEnd: Double { sent + (timing.duration - timing.position) }
    }

    static let replyLimit = 0.8
    static let ageLimit = 1.8
    // Created once with the Watch model. Never persisted for reuse on another launch.
    let launch = UUID()
    private var sequence = 0
    private var last: Reading?
    // A UI deadline retires the reading. The native send itself cannot be cancelled.
    // Keep its slot until the delegate returns, even on link loss or scene exit.
    private(set) var outstanding: (request: Request, sent: Double)?
    // --retry-first reserves one diagnostic exchange per launch. It never feeds the clock.
    private(set) var linkTest: (request: Request, sent: Double)?
    private var accepting = false
    var pending: (request: Request, sent: Double)? { accepting ? outstanding : nil }

    /// Reachability and an outstanding native reply are independent observations.
    var connectedMessage: String {
        if linkTest != nil { return "Link test pending" }
        if outstanding != nil && !accepting { return "Waiting for reply" }
        return reason == .offline ? "Waiting" : reason.rawValue.capitalized
    }

    var deadline: Double? {
        let reply = pending.map { $0.sent + Self.replyLimit }
        guard let last else { return reply }
        return min(reply ?? .infinity, last.sent + Self.ageLimit, last.earliestEnd)
    }

    private(set) var reason = Reason.offline

    mutating func clear(_ reason: Reason) {
        accepting = false
        last = nil
        self.reason = reason
    }

    mutating func expire(at now: Double) {
        if let pending, now >= pending.sent + Self.replyLimit || now < pending.sent {
            clear(.timeout)
        } else if let last {
            let end = last.earliestEnd
            if now >= end || now >= last.sent + Self.ageLimit || now < last.received {
                self.last = nil
                reason = now >= end ? .ended : .timeout
            }
        }
    }

    mutating func begin(at now: Double) -> Request? {
        expire(at: now)
        guard outstanding == nil, linkTest == nil, now.isFinite, now >= 0 else { return nil }
        sequence += 1
        let request = Request(version: Request.currentVersion, launch: launch, sequence: sequence)
        outstanding = (request, now)
        accepting = true
        return request
    }

    /// Only test a stalled first send. Clearing on interruption disarms this path.
    mutating func beginLinkTest(at now: Double) -> (request: Request, age: Double)? {
        guard sequence == 1, let first = outstanding, !accepting, reason == .timeout,
              now.isFinite, now - first.sent >= 5 else { return nil }
        sequence += 1
        let request = Request(version: Request.currentVersion, launch: launch, sequence: sequence)
        linkTest = (request, now)
        return (request, now - first.sent)
    }

    mutating func finishLinkTest(_ request: Request) -> Double? {
        guard let test = linkTest, test.request == request else { return nil }
        linkTest = nil
        return test.sent
    }

    /// Ignore retired callbacks. A malformed reply to the current request invalidates the display.
    mutating func receive(_ sample: Sample?, for request: Request, at now: Double) {
        guard let pending = outstanding, request == pending.request else { return }
        outstanding = nil
        guard accepting else { return }
        accepting = false
        guard now.isFinite, now >= pending.sent, now < pending.sent + Self.replyLimit else {
            clear(.timeout)
            return
        }
        guard let sample, sample.request == request,
              sample.sampledAt.isFinite, sample.sampledAt >= 0 else {
            clear(.invalid)
            return
        }
        switch sample.status {
        case .paused: clear(.paused)
        case .unknown: clear(.unknown)
        case .denied: clear(.denied)
        case .ended: clear(.ended)
        case .changed: clear(.changed)
        case .playing:
            guard sample.source != .unavailable,
                  sample.source != .music || sample.stage != .inactive,
                  let timing = sample.timing, timing.valid else {
                clear(.invalid)
                return
            }
            let left = timing.duration - timing.position
            let end = (pending.sent + left)...(now + left)
            guard now < end.lowerBound else {
                clear(.ended)
                return
            }
            var reading = Reading(stage: sample.stage, source: sample.source, timing: timing,
                                  sampledAt: sample.sampledAt, sent: pending.sent, received: now,
                                  possibleEnd: end)
            defer { last = reading }
            guard let last, now < last.sent + Self.ageLimit,
                  now < last.earliestEnd else {
                reason = .waiting
                return
            }
            let elapsed = reading.sampledAt - last.sampledAt
            let movement = timing.position - last.timing.position
            // Intersect all end times still possible on the Watch clock. A disjoint
            // interval starts a new pair, even for a small seek. Allow 1 ns for
            // floating-point cancellation in a zero-latency stopwatch preview.
            let earliest = max(last.possibleEnd.lowerBound, end.lowerBound)
            let latest = min(last.possibleEnd.upperBound, end.upperBound)
            // Each phone read happened somewhere inside its own Watch round trip.
            // Allow 50 ms scheduler/clock error and 200 ms of player quantization.
            guard reading.source == last.source, timing.duration == last.timing.duration,
                  reading.source != .music || reading.stage == last.stage,
                  elapsed > 0, elapsed >= reading.sent - last.received - 0.05,
                  elapsed <= reading.received - last.sent + 0.05,
                  movement > 0, abs(movement - elapsed) <= 0.2,
                  earliest <= latest + 1e-9 else {
                reason = .changed
                return
            }
            reading.possibleEnd = min(earliest, latest)...latest
            reason = .steady
        }
    }

    func estimate(at now: Double) -> Estimate? {
        guard reason == .steady, let last, now >= last.received,
              let deadline, now < deadline else { return nil }
        // This bound can only stay put or move earlier until a discontinuity.
        // The deadline above hides the result at the earliest possible end.
        let maximum = last.possibleEnd.upperBound - now
        return Estimate(seconds: Int(ceil(maximum)), lastTen: maximum <= 10,
                        source: last.source, ageBound: now - last.sent)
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

/// Compare identities only within one synchronous read. Neither a queue ID nor
/// a port UID belongs to the result, wire format, journal or long-lived model.
enum PhoneRead {
    typealias Song = (id: String, duration: Double)
    typealias Port = (uid: String, route: String)

    static func music(song: () -> Song?, now: () -> Double, position: () -> Double,
                      sampledAt: inout Double) -> (Status, Timing?)? {
        guard let before = song(), !before.id.isEmpty else { return nil }
        let start = now()
        let value = position()
        let end = now()
        sampledAt = start + (end - start) / 2
        guard let after = song(), before == after else { return (.changed, nil) }
        let timing = Timing(duration: before.duration, position: value, rate: 1)
        return timing.valid ? (.playing, timing) : (.unknown, nil)
    }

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

/// Queue callbacks may arrive off the main actor or while the player is sampled.
/// The lock protects a single invalidation flag. No queue entry or identifier is retained.
final class QueueSignal: @unchecked Sendable {
    private let lock = NSLock()
    private var changed = true

    func mark() {
        lock.withLock { changed = true }
    }

    func consume() -> Bool {
        lock.withLock {
            defer { changed = false }
            return changed
        }
    }
}
