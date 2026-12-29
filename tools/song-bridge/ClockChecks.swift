// SPDX-License-Identifier: MPL-2.0

import Foundation

@main
private enum ClockChecks {
    static func send(_ clock: inout SongClock, _ time: Double, _ position: Double,
                     duration: Double = 24, rate: Double = 1, delay: Double = 0.1,
                     stamp: Double? = nil, source: Source = .silent, status: Status = .playing,
                     stage: Stage = .background) {
        let request = clock.begin(at: time)!
        let timing = Timing(duration: duration, position: position, rate: rate)
        let sample = Sample(request: request, stage: stage, source: source,
                            sampledAt: stamp ?? (5000 + time), status: status,
                            timing: status == .playing ? timing : nil)
        clock.receive(sample, for: request, at: time + delay)
    }

    static func confirmed() -> SongClock {
        var state = SongClock()
        send(&state, 0, 12)
        assert(state.estimate(at: 0.2) == nil)
        send(&state, 1, 13)
        assert(state.estimate(at: 1.1)?.seconds == 11)
        return state
    }

    static func main() throws {
        var state = confirmed()
        send(&state, 2, 14.05)
        assert(state.estimate(at: 2.1)?.lastTen == true)
        assert(state.estimate(at: 2.1)?.seconds == 10)
        assert(state.estimate(at: 3.81) == nil)
        assert(state.estimate(at: .nan) == nil)
        state = confirmed()
        send(&state, 2, 13.99)
        assert(state.estimate(at: 2.1)?.lastTen == false)
        for number in 3...11 {
            send(&state, Double(number), 12 + Double(number))
            assert(state.estimate(at: Double(number) + 0.2)?.seconds == 12 - number)
        }
        assert(state.estimate(at: 12) == nil)

        for status in [Status.paused, .changed, .unknown, .denied, .ended] {
            state = confirmed()
            send(&state, 2, 14, status: status)
            assert(state.estimate(at: 2.1) == nil)
            send(&state, 3, 15)
            assert(state.estimate(at: 3.1) == nil)
            send(&state, 4, 16)
            assert(state.estimate(at: 4.1) != nil)
        }
        for bad in [-1, 0, 0.5, 2, Double.nan, .infinity] {
            state = confirmed()
            send(&state, 2, 14, rate: bad)
            assert(state.reason == .invalid)
        }
        for bad in [-1, 0, 14, 86_401, Double.nan, .infinity] {
            state = confirmed()
            send(&state, 2, 14, duration: bad)
            assert(state.reason == .invalid)
        }
        for bad in [-1, 13, 8, 19, 24, Double.nan, .infinity] {
            state = confirmed()
            send(&state, 2, bad)
            assert(state.estimate(at: 2.2) == nil)
        }
        for stamp in [0, 5001, 5001.1, 5002.9, Double.nan, .infinity] {
            state = confirmed()
            send(&state, 2, 14, stamp: stamp)
            assert(state.estimate(at: 2.2) == nil)
        }
        state = confirmed()
        send(&state, 2, 14, duration: 25)
        assert(state.reason == .changed)
        state = confirmed()
        send(&state, 2, 14, source: .music)
        assert(state.reason == .changed)
        state = confirmed()
        send(&state, 2, 14, delay: 0.81)
        assert(state.reason == .timeout)
        state = confirmed()
        let retired = state.begin(at: 2)!
        assert(state.begin(at: 2.01) == nil)
        state.clear(.offline)
        assert(state.begin(at: 2.2) == nil)
        state.receive(nil, for: retired, at: 2.5)
        let current = state.begin(at: 3)!
        state.receive(nil, for: retired, at: 3.1)
        assert(state.pending?.request == current && state.estimate(at: 3.1) == nil)
        state.receive(Sample(request: retired, stage: .active, source: .silent,
                             sampledAt: 5, status: .playing, timing: nil), for: current, at: 3.2)
        assert(state.reason == .invalid && state.pending == nil)
        state = confirmed()
        _ = state.begin(at: 1.5)
        assert(state.estimate(at: 2.31) == nil)
        state.expire(at: 2.31)
        assert(state.reason == .timeout && state.pending == nil)
        let late = state.outstanding!.request
        assert(state.deadline == nil && state.begin(at: 3.5) == nil)
        state.receive(Sample(request: late, stage: .active, source: .silent, sampledAt: 42,
                             status: .playing, timing: Timing(duration: 24, position: 14, rate: 1)),
                      for: late, at: 4)
        assert(state.outstanding == nil && state.estimate(at: 4) == nil)
        send(&state, 5, 17)
        assert(state.estimate(at: 5.1) == nil)
        send(&state, 6, 18)
        assert(state.estimate(at: 6.1) != nil)
        state = confirmed()
        assert(state.deadline == 2.8)
        _ = state.begin(at: 2.1)
        state.expire(at: 2.8)
        assert(state.pending != nil && state.reason == .timeout && state.estimate(at: 2.8) == nil)
        assert(abs(state.deadline! - 2.9) < 0.0001)
        state.expire(at: 2.91)
        assert(state.pending == nil && state.outstanding != nil && state.deadline == nil)
        state = SongClock()
        send(&state, 0, 22.5)
        send(&state, 1, 23.5)
        assert(state.deadline == 1.5 && state.estimate(at: 1.49) != nil)
        state.expire(at: 1.5)
        assert(state.reason == .ended && state.estimate(at: 1.5) == nil)
        state = confirmed()
        state.clear(.offline)
        assert(state.estimate(at: 1.11) == nil)
        state = confirmed()
        send(&state, 3, 15)
        assert(state.estimate(at: 3.11) == nil)

        var access = MusicAccess.off
        var authorizationChecks = 0
        func authorized() -> Bool {
            authorizationChecks += 1
            return true
        }
        assert(!access.permits(.active, authorized: authorized()) && authorizationChecks == 0)
        assert(!access.begin(in: .background) && !access.begin(in: .inactive))
        assert(access.begin(in: .active) && !access.begin(in: .active))
        assert(!access.permits(.active, authorized: authorized()))
        access.resolve(granted: true)
        assert(!access.permits(.background, authorized: authorized()))
        assert(!access.permits(.inactive, authorized: authorized()) && authorizationChecks == 0)
        assert(access.permits(.active, authorized: authorized()) && authorizationChecks == 1)
        assert(!access.permits(.inactive, authorized: authorized()))
        assert(access.permits(.background, authorized: authorized()) && authorizationChecks == 2)
        assert(!access.permits(.background, authorized: false))
        assert(access == .denied && !access.permits(.active, authorized: authorized()))
        access = .off
        assert(access.begin(in: .active))
        access.resolve(granted: false)
        assert(!access.permits(.active, authorized: true))
        access = .off
        access.resolve(granted: true)
        assert(access == .off && authorizationChecks == 2)
        let signal = QueueSignal()
        assert(signal.consume() && !signal.consume())
        signal.mark()
        assert(signal.consume() && !signal.consume())

        state = SongClock()
        send(&state, 0, 1, source: .music, stage: .active)
        send(&state, 1, 2, source: .music, stage: .active)
        assert(state.estimate(at: 1.1) != nil)
        send(&state, 2, 3, source: .music, stage: .background)
        assert(state.estimate(at: 2.1) == nil)
        send(&state, 3, 4, source: .music, stage: .background)
        assert(state.estimate(at: 3.1) != nil)
        send(&state, 4, 5, source: .music, stage: .inactive)
        assert(state.estimate(at: 4.1) == nil)

        var selection = PhoneSource()
        var reads = 0
        func denied() -> (Status, Timing?) {
            reads += 1
            return (.denied, nil)
        }
        assert(selection.read(at: 5, music: denied).0 == .unknown)
        assert(selection.selected == .unavailable && reads == 0)
        selection.foreground(at: 20)
        assert(selection.read(at: 21, music: denied).1?.position == 1)
        selection.foreground(at: 24)
        assert(selection.read(at: 25, music: denied).1?.position == 5 && reads == 0)
        selection.optIn()
        assert(selection.read(at: 26, music: denied).0 == .denied && reads == 1)
        selection.foreground(at: 27)
        assert(selection.read(at: 28, music: denied).0 == .denied && reads == 2)
        selection.restart(at: 29)
        assert(selection.read(at: 30, music: denied).0 == .changed && reads == 2)
        selection = PhoneSource()
        assert(selection.read(at: 0, music: denied).0 == .unknown && reads == 2)
        state = confirmed()
        send(&state, 2, 14, source: .unavailable)
        assert(state.reason == .invalid)

        var fixture = Fixture(start: 5)
        assert(fixture.read(at: 7).1?.position == 2)
        fixture.set(.paused, at: 8)
        assert(fixture.read(at: 9).0 == .paused && fixture.position(at: 10) == 3)
        fixture.set(.unknown, at: 11)
        assert(fixture.read(at: 12).0 == .unknown)
        fixture.set(.playing, at: 14, position: 35)
        assert(fixture.read(at: 14).0 == .changed)
        assert(fixture.read(at: 15).1?.position == 36)
        assert(fixture.read(at: 24).0 == .ended)
        fixture.set(.playing, at: 24, position: 0)
        assert(fixture.read(at: 24).0 == .changed)

        let request = Request(version: 1, sequence: 1)
        let sample = Sample(request: request, stage: .active, source: .music, sampledAt: 13,
                            status: .playing, timing: Timing(duration: 60, position: 21, rate: 1))
        let wire = try JSONEncoder().encode(sample)
        let fields = try JSONSerialization.jsonObject(with: wire) as! [String: Any]
        assert(Set(fields.keys) == Set(["request", "stage", "source", "sampledAt", "status", "timing"]))
        assert(Set((fields["timing"] as! [String: Any]).keys) == Set(["position", "duration", "rate"]))
        assert(Set((fields["request"] as! [String: Any]).keys) == Set(["version", "sequence"]))
        let decoded = try JSONDecoder().decode(Sample.self, from: wire)
        assert(decoded.request == request && decoded.timing?.position == 21)
        print("PASS: silent fixture, paired timing bounds, final ten, discontinuities, loss, wire fields")
    }
}
