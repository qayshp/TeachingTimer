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

    static func checkLinkTest() {
        for originalFirst in [true, false] {
            var clock = SongClock()
            let first = clock.begin(at: 1)!
            assert(clock.beginLinkTest(at: 6) == nil) // No UI timeout yet.
            clock.expire(at: 1.81)
            assert(clock.connectedMessage == "Waiting for reply")
            assert(clock.beginLinkTest(at: 5.999) == nil)
            assert(clock.beginLinkTest(at: .infinity) == nil)
            let test = clock.beginLinkTest(at: 6)!
            assert(test.request.sequence == 2 && test.age == 5 && test.request.launch == first.launch)
            assert(clock.connectedMessage == "Link test pending")
            assert(clock.beginLinkTest(at: 12) == nil && clock.begin(at: 12) == nil)
            assert(clock.finishLinkTest(first) == nil && clock.estimate(at: 12) == nil)
            if originalFirst {
                clock.receive(nil, for: first, at: 13)
                assert(clock.begin(at: 14) == nil)
                assert(clock.finishLinkTest(test.request) == 6)
            } else {
                assert(clock.finishLinkTest(test.request) == 6)
                assert(clock.begin(at: 14) == nil && clock.beginLinkTest(at: 14) == nil)
                clock.receive(nil, for: first, at: 15)
            }
            assert(clock.finishLinkTest(test.request) == nil)
            assert(clock.estimate(at: 15) == nil)
            let next = clock.begin(at: 16)!
            assert(next.sequence == 3)
            clock.expire(at: 17)
            assert(clock.beginLinkTest(at: 22) == nil)
        }
        var interrupted = SongClock()
        _ = interrupted.begin(at: 0)
        interrupted.expire(at: 1)
        interrupted.clear(.offline)
        assert(interrupted.connectedMessage == "Waiting for reply")
        assert(interrupted.beginLinkTest(at: 5) == nil)
    }

    static func checkLatePair() {
        // A 794 ms reply is timely on its own, but 1.057 s + 0.794 s
        // exceeds the age limit for the preceding reading in the locked run.
        for delay in [0.72, 0.794] {
            var state = SongClock()
            send(&state, 0, 1, source: .music)
            send(&state, 1, 2, source: .music)
            send(&state, 2.057, 3.057, delay: delay, source: .music)
            let arrival = 2.057 + delay
            assert((state.estimate(at: arrival) != nil) == (delay == 0.72))
            assert(state.reason == (delay == 0.72 ? .steady : .waiting))
            send(&state, 3.12, 4.12, source: .music)
            assert(state.estimate(at: 3.23) != nil)
        }
    }

    static func checkEndBounds() {
        // A perfect player sampled near the end of two trips, then at the start
        // of a longer one. A fresh per-trip midpoint used to turn amber 10 into mint 11.
        var state = SongClock()
        send(&state, 0, 12, delay: 0.5, stamp: 0.5)
        send(&state, 1, 13, delay: 0.5, stamp: 1.5)
        let request = state.begin(at: 2)!
        let earlier = state.estimate(at: 2.5)!
        assert(earlier.seconds == 10 && earlier.lastTen)
        let timing = Timing(duration: 24, position: 13.5, rate: 1)
        let sample = Sample(request: request, stage: .background, source: .silent,
                            sampledAt: 2, status: .playing, timing: timing)
        state.receive(sample, for: request, at: 2.75)
        let later = state.estimate(at: 2.75)!
        assert(later.seconds == 10 && later.lastTen)

        // Vary read offset and return latency independently. Even moving the
        // midpoint of an intersected interval can increase the displayed second.
        for first in 0...6 {
            for next in 0...6 {
                var clock = SongClock()
                var previous = 24
                var amber = false
                for i in 0...11 {
                    let t = Double(i)
                    let offset = Double(i < 3 ? first : next) / 10
                    let sampled = t + offset
                    let delay = i < 3 ? 0.6 : offset
                    send(&clock, t, 12 + sampled, delay: delay, stamp: 500 + sampled)
                    if i == 0 { continue }
                    for at in [t + delay, t + 0.99] {
                        guard let estimate = clock.estimate(at: at) else {
                            // The end may already be inside the latest trip.
                            assert(at >= 12 - delay)
                            continue
                        }
                        assert(estimate.seconds <= previous && (!amber || estimate.lastTen))
                        assert(!estimate.lastTen || at >= 2)
                        previous = estimate.seconds
                        amber = estimate.lastTen
                    }
                }
                assert(clock.estimate(at: 12) == nil)
            }
        }
        // A 150 ms backward seek satisfies the movement tolerance but is
        // impossible given the two short flights. Blank until a new pair.
        state = confirmed()
        send(&state, 2, 13.85)
        assert(state.reason == .changed && state.estimate(at: 2.1) == nil)
        send(&state, 3, 14.85)
        assert(state.estimate(at: 3.1) != nil)
        state = confirmed()
        send(&state, 2, 23.95)
        assert(state.reason == .ended && state.estimate(at: 2.1) == nil)
    }

    static func checkPhoneReads() {
        let first: PhoneRead.Song = ("first", 24)
        var sampledAt = 0.0
        func read(_ second: PhoneRead.Song?, _ position: Double = 12) -> (Status, Timing?) {
            var songs: [PhoneRead.Song?] = [first, second]
            var timestamps = [51.0, 51.25]
            return PhoneRead.music(song: { songs.removeFirst() }, now: { timestamps.removeFirst() },
                                   position: {
                                       assert(timestamps.count == 1 && songs.count == 1)
                                       return position
                                   }, sampledAt: &sampledAt)!
        }
        assert(read(first).1?.position == 12 && sampledAt == 51.125)
        assert(read(("second", 24)).0 == .changed)
        assert(read(("first", 25)).0 == .changed)
        assert(read(nil).0 == .changed && read(first, .nan).0 == .unknown)

        let usb: PhoneRead.Port = ("one", "USB")
        let second: PhoneRead.Port = ("two", "USB")
        func volume(_ start: [PhoneRead.Port?], _ end: [PhoneRead.Port?],
                    _ value: Float = 0.12) -> String? {
            var groups = [start, end]
            return PhoneRead.volume(outputs: { groups.removeFirst() }, port: { $0 }, level: {
                assert(groups.count == 1)
                return value
            })?.route
        }
        assert(volume([usb], [usb]) == "USB")
        assert(volume([usb], [second]) == nil)
        assert(volume([("one", "BluetoothLE")], [("one", "BluetoothHFP")]) == nil)
        for invalid: [PhoneRead.Port?] in [[], [nil], [usb, second], [("", "USB")]] {
            assert(volume(invalid, [usb]) == nil && volume([usb], invalid) == nil)
            assert(volume(invalid, invalid) == nil)
        }
        for value: Float in [-1, 1.1, .nan, .infinity] {
            assert(volume([usb], [usb], value) == nil)
        }
    }

    // Exercise the actual application wire and journal encoders with invented
    // Music readings. The Python test runs the offline analyzer on the result.
    static func emitFixture() throws {
        var state = SongClock()
        var watch = [Event(kind: "starting", launch: state.launch, time: 0, wall: 100, phase: .inactive)]
        var phone = [Event(kind: "starting", time: 0, wall: 500, phase: .inactive)]
        let encoder = JSONEncoder()
        for (i, phase) in [Stage.active, .active, .background, .background].enumerated() {
            let now = Double(i + 1)
            let request = state.begin(at: now)!
            watch.append(Event(kind: "send", launch: state.launch, sequence: request.sequence,
                               time: now, wall: 100 + now, phase: .active))
            let incoming = try Request.decode(encoder.encode(request))!
            let sample = Sample(request: incoming, stage: phase, source: .music, sampledAt: now + 50,
                                status: .playing, timing: Timing(duration: 24, position: now, rate: 1))
            var answer = Event.answer(sample)
            answer.time = now + 0.05
            answer.wall = 500 + now
            answer.phase = phase
            phone.append(answer)
            let received = try JSONDecoder().decode(Sample.self, from: encoder.encode(sample))
            let arrival = now + 0.1
            state.receive(received, for: request, at: arrival)
            var response = Event.response(request, sample: received, reason: state.reason,
                                          roundTrip: arrival - now, estimate: state.estimate(at: arrival), error: nil)
            response.time = arrival
            response.wall = 100 + arrival
            response.phase = .active
            watch.append(response)
        }
        FileHandle.standardOutput.write(try encoder.encode(["watch": watch, "phone": phone]))
    }

    static func main() throws {
        if CommandLine.arguments.contains("--emit-fixture") {
            try emitFixture()
            return
        }
        checkEndBounds()
        checkLinkTest()
        checkLatePair()
        checkPhoneReads()
        var state = confirmed()
        send(&state, 2, 14.05)
        assert(state.estimate(at: 2.1)?.lastTen == true)
        assert(state.estimate(at: 2.1)?.seconds == 10)
        assert(state.estimate(at: 3.81) == nil)
        assert(state.estimate(at: .nan) == nil)
        state = confirmed()
        send(&state, 2, 13.99)
        // The two earlier readings agree that the end is no later than 12.1.
        assert(state.estimate(at: 2.1)?.lastTen == true)
        for number in 3...11 {
            send(&state, Double(number), 12 + Double(number))
            assert(state.estimate(at: Double(number) + 0.2)?.seconds == 12 - number)
        }
        assert(state.estimate(at: 12) == nil)
        state = SongClock()
        send(&state, 0, 11.99)
        send(&state, 1, 12.99)
        send(&state, 2, 13.99)
        assert(state.estimate(at: 2.1)?.lastTen == false)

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
        assert(fixture.display(at: 7) == ("Playing", 43))
        assert(fixture.read(at: 7).1?.position == 2)
        fixture.set(.paused, at: 8)
        assert(fixture.read(at: 9).0 == .paused && fixture.position(at: 10) == 3)
        fixture.set(.unknown, at: 11)
        assert(fixture.read(at: 12).0 == .unknown)
        fixture.set(.playing, at: 14, position: 35)
        assert(fixture.read(at: 14).0 == .changed)
        assert(fixture.read(at: 15).1?.position == 36)
        assert(fixture.read(at: 24).0 == .ended)
        assert(fixture.display(at: 24) == ("Ended", 0))
        fixture.set(.playing, at: 24, position: 0)
        assert(fixture.read(at: 24).0 == .changed)

        var otherLaunch = SongClock()
        state = SongClock()
        let request = state.begin(at: 0)!
        let unrelated = otherLaunch.begin(at: 0)!
        assert(request.launch != unrelated.launch && request.sequence == unrelated.sequence)
        let encoded = try JSONEncoder().encode(request)
        assert(Request.decode(encoded) == request)
        assert(Request.decode(Data(#"{"version":1,"sequence":1}"#.utf8)) == nil)
        for bad in [Request(version: 1, launch: request.launch, sequence: 1),
                    Request(version: 2, launch: request.launch, sequence: 0)] {
            let data = try JSONEncoder().encode(bad)
            assert(Request.decode(data) == nil)
        }
        let wrong = Sample(request: unrelated, stage: .active, source: .silent, sampledAt: 1,
                           status: .playing, timing: Timing(duration: 24, position: 12, rate: 1))
        state.receive(wrong, for: request, at: 0.5)
        assert(state.reason == .invalid && state.estimate(at: 0.5) == nil)
        state.clear(.offline)
        let following = state.begin(at: 2)!
        assert(following.launch == request.launch && following.sequence == 2)
        let sample = Sample(request: request, stage: .active, source: .music, sampledAt: 13,
                            status: .playing, timing: Timing(duration: 60, position: 21, rate: 1))
        let wire = try JSONEncoder().encode(sample)
        let fields = try JSONSerialization.jsonObject(with: wire) as! [String: Any]
        assert(Set(fields.keys) == Set(["request", "stage", "source", "sampledAt", "status", "timing"]))
        assert(Set((fields["timing"] as! [String: Any]).keys) == Set(["position", "duration", "rate"]))
        assert(Set((fields["request"] as! [String: Any]).keys) == Set(["version", "launch", "sequence"]))
        let answer = Event(kind: "answer", launch: request.launch, sequence: 1, source: .music,
                           status: .playing, time: 5, wall: 100, phase: .active)
        let event = try JSONSerialization.jsonObject(with: JSONEncoder().encode(answer)) as! [String: Any]
        assert(Set(event.keys) == Set(["version", "launch", "sequence", "kind", "source", "status", "time", "wall", "phase"]))
        assert(event["launch"] as? String == request.launch.uuidString && event["version"] as? Int == 2)
        let decoded = try JSONDecoder().decode(Sample.self, from: wire)
        assert(decoded.request == request && decoded.timing?.position == 21)
        print("PASS: silent fixture, paired timing bounds, final ten, discontinuities, loss, wire fields")
    }
}
