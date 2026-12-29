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
    let version: Int
    let sequence: Int
}

/// Only a fresh, per-request reading. No identifier, title, artwork, audio or route.
struct Sample: Codable {
    let request: Request
    let stage: Stage
    let source: Source
    let sampledAt: Double
    let status: Status
    let timing: Timing?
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
    }

    static let replyLimit = 0.8
    static let ageLimit = 1.8
    private var sequence = 0
    private var last: Reading?
    // A UI deadline retires the reading. The native send itself cannot be cancelled.
    // Keep its slot until the delegate returns, even on link loss or scene exit.
    private(set) var outstanding: (request: Request, sent: Double)?
    private var accepting = false
    var pending: (request: Request, sent: Double)? { accepting ? outstanding : nil }

    var deadline: Double? {
        let reply = pending.map { $0.sent + Self.replyLimit }
        guard let last else { return reply }
        let end = last.sent + (last.timing.duration - last.timing.position)
        return min(reply ?? .infinity, last.sent + Self.ageLimit, end)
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
            let end = last.sent + (last.timing.duration - last.timing.position)
            if now >= end || now >= last.sent + Self.ageLimit || now < last.received {
                self.last = nil
                reason = now >= end ? .ended : .timeout
            }
        }
    }

    mutating func begin(at now: Double) -> Request? {
        expire(at: now)
        guard outstanding == nil, now.isFinite, now >= 0 else { return nil }
        sequence += 1
        let request = Request(version: 1, sequence: sequence)
        outstanding = (request, now)
        accepting = true
        return request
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
            let reading = Reading(stage: sample.stage, source: sample.source, timing: timing,
                                  sampledAt: sample.sampledAt, sent: pending.sent, received: now)
            defer { last = reading }
            guard let last, now < last.sent + Self.ageLimit,
                  now < last.sent + (last.timing.duration - last.timing.position) else {
                reason = .waiting
                return
            }
            let elapsed = reading.sampledAt - last.sampledAt
            let movement = timing.position - last.timing.position
            // Each phone read happened somewhere inside its own Watch round trip.
            // Allow 50 ms scheduler/clock error and 200 ms of player quantization.
            guard reading.source == last.source, timing.duration == last.timing.duration,
                  reading.source != .music || reading.stage == last.stage,
                  elapsed > 0, elapsed >= reading.sent - last.received - 0.05,
                  elapsed <= reading.received - last.sent + 0.05,
                  movement > 0, abs(movement - elapsed) <= 0.2 else {
                reason = .changed
                return
            }
            reason = .steady
        }
    }

    func estimate(at now: Double) -> Estimate? {
        guard reason == .steady, let last, now >= last.received,
              let deadline, now < deadline else { return nil }
        let remaining = last.timing.duration - last.timing.position
        let minimum = remaining - (now - last.sent)
        let maximum = remaining - (now - last.received)
        // Hide if the end is already possible. Only highlight once the entire interval is <= 10s.
        guard minimum > 0 else { return nil }
        return Estimate(seconds: Int(ceil((minimum + maximum) / 2)), lastTen: maximum <= 10,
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
