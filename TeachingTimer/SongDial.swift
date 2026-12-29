// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import Foundation

/// Pure Watch scheduler. Nil means the dial is hidden. Only a real return to
/// the dial or a mode change opens a new window. A late answer cannot reopen it.
struct SongDial {
    struct Trial: Equatable {
        let number: Int
        let mode: SongMode
        let start: Double
        var end: Double? { mode == .onDemand ? start + 15 : nil }
    }

    enum Event: String, Encodable {
        case start, stop, idle, send, reply, timeout, error, retired, expired
    }

    struct Entry: Encodable {
        let event: Event
        let time: Double
        let trial: Int
        let mode: SongMode
        let sequence: Int?
        let reason: SongClock.Reason?
    }

    var record: ((Entry) -> Void)?
    private var clock = SongClock()
    private var number = 0
    private(set) var trial: Trial?
    private var nextSend: Double?
    private var reachable = false
    private var outstandingOwner: Trial?

    private func log(_ event: Event, _ trial: Trial, _ now: Double,
                     _ sequence: Int? = nil, _ reason: SongClock.Reason? = nil) {
        record?(Entry(event: event, time: now, trial: trial.number, mode: trial.mode,
                      sequence: sequence, reason: reason))
    }

    /// Keep the budget on the visible dial, even when the radio link flaps.
    /// A reachability notification can resume a window but cannot renew it.
    @discardableResult
    mutating func show(_ mode: SongMode?, reachable link: Bool = true, at now: Double) -> Bool {
        let ready = link && mode != nil && mode != .off
        guard mode != trial?.mode || ready != reachable else { return false }
        reachable = ready
        if mode == trial?.mode {
            advance(to: now)
            if !ready { clock.clear(.offline) }
            return true
        }
        if let trial { log(.stop, trial, now) }
        clock.clear(.offline)
        nextSend = nil
        trial = nil
        guard let mode else { return true }
        number += 1
        let start = Trial(number: number, mode: mode, start: now)
        trial = start
        log(.start, start, now)
        if mode != .off { nextSend = now }
        return true
    }

    var nextWake: Double? {
        guard let nextSend, let trial else { return nil }
        // A timed-out native message still occupies the slot. Its callback
        // will rearm us. Do not spin or keep waking the phone while waiting.
        let poll = reachable && clock.outstanding == nil ? nextSend : .infinity
        let wake = min(poll, clock.deadline ?? .infinity, trial.end ?? .infinity)
        return wake.isFinite ? wake : nil
    }

    private mutating func advance(to now: Double) {
        guard let trial, nextSend != nil else { return }
        if let end = trial.end, now >= end {
            nextSend = nil
            clock.clear(.offline)
            log(.idle, trial, now)
            return
        }
        let pending = clock.pending
        let steady = clock.reason == .steady
        clock.expire(at: now)
        if let pending, clock.pending == nil {
            log(.timeout, trial, now, pending.request.sequence)
        } else if steady && clock.reason != .steady {
            log(.expired, trial, now)
        }
    }

    mutating func poll(at now: Double) -> Request? {
        advance(to: now)
        guard reachable, let trial, let due = nextSend, now >= due,
              let request = clock.begin(at: now) else { return nil }
        nextSend = now + 1
        outstandingOwner = trial
        log(.send, trial, now, request.sequence)
        return request
    }

    /// Only a timely reply for the current mode can produce an estimate.
    /// A returned off state after revocation also cancels future requests.
    mutating func finish(_ request: Request, answer: SongAnswer?, at now: Double) -> Bool {
        guard let owner = outstandingOwner, clock.outstanding?.request == request else { return false }
        advance(to: now)
        outstandingOwner = nil
        let live = clock.pending != nil && owner == trial
        let matching = answer?.mode == owner.mode && answer?.sample.request == request &&
            answer?.sample.source == .music
        clock.receive(matching ? answer?.sample : nil, for: request, at: now)
        if !live { log(.retired, owner, now, request.sequence) }
        else if matching { log(.reply, owner, now, request.sequence, clock.reason) }
        else { log(.error, owner, now, request.sequence) }
        return live && answer?.mode == .off && answer?.sample.request == request
    }

    func estimate(at now: Double) -> SongClock.Estimate? {
        guard let trial, nextSend != nil, now < (trial.end ?? .infinity) else { return nil }
        return clock.estimate(at: now)
    }
}
