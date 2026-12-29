// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI
import WatchKit

/// Keep the native element's accessibility and Crown behavior intact.
struct NativeVolume: WKInterfaceObjectRepresentable {
    @ObservedObject var probe: Probe
    let renderedPage: Int
    let frame: Date?

    @MainActor final class Coordinator {
        let id = UUID().uuidString
        let generation: Int
        var focus: Bool?
        var revision: Int?
        var token = 0
        var removed = false
        var sampledFrames = Set<Date>()
        let probe: Probe

        init(_ probe: Probe) {
            self.probe = probe
            generation = probe.generation
        }

        func record(_ event: String, _ fields: [String: String] = [:]) {
            probe.record(event, fields.merging([
                "controlID": id, "controlGeneration": String(generation)
            ]) { value, _ in value })
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(probe) }

    func makeWKInterfaceObject(context: Context) -> WKInterfaceVolumeControl {
        let control = WKInterfaceVolumeControl(origin: .companion)
        context.coordinator.record("created")
        return control
    }

    func updateWKInterfaceObject(_ control: WKInterfaceVolumeControl, context: Context) {
        let coordinator = context.coordinator
        // Expose scheduled dates to the timeline arm only. Never use them as
        // focus input. Bounded samples confirm the update path was exercised.
        if probe.experiment.synthetic, let frame, coordinator.sampledFrames.count < 3,
           coordinator.sampledFrames.insert(frame).inserted {
            coordinator.record("control_frame", ["frameEpoch": String(frame.timeIntervalSince1970)])
        }
        // SwiftUI may update this observed object with the previous view's page
        // argument. Use one live source for both this decision and its async guard.
        if renderedPage != probe.page {
            coordinator.record("selection_mismatch", ["renderedPage": String(renderedPage)])
        }
        let focused = probe.page == 0
        let revision = probe.requestRevision
        guard coordinator.focus != focused || coordinator.revision != revision else { return }
        let refreshing = focused && coordinator.focus == true && coordinator.revision != revision
        let replacing = probe.experiment.lifetime == .replace && coordinator.focus == nil && revision > 0
        let delay = focused && (refreshing || replacing) ? probe.experiment.delay : 0
        coordinator.focus = focused
        coordinator.revision = revision
        coordinator.token += 1
        let token = coordinator.token
        let request = ["token": String(token), "focused": String(focused), "delay": String(delay)]
        if refreshing {
            coordinator.record("resign_call", request)
            control.resignFocus()
            coordinator.record("resign_returned", request)
        }
        coordinator.record("focus_requested", request)
        let invoke: @MainActor @Sendable () -> Void = {
            let model = coordinator.probe
            guard !coordinator.removed, coordinator.token == token,
                  coordinator.generation == model.generation, model.requestRevision == revision,
                  focused == (model.page == 0) else {
                coordinator.record("superseded", request)
                return
            }
            coordinator.record("focus_call", request)
            if focused { control.focus() } else { control.resignFocus() }
            coordinator.record("focus_returned", request)
        }
        if delay > 0 {
            DispatchQueue.main.asyncAfter(deadline: .now() + delay, execute: invoke)
        } else {
            // First mount and media returns have no intentional settling delay.
            DispatchQueue.main.async(execute: invoke)
        }
    }

    static func dismantleWKInterfaceObject(_ control: WKInterfaceVolumeControl, coordinator: Coordinator) {
        coordinator.removed = true
        coordinator.token += 1
        control.resignFocus()
        coordinator.record("dismantled")
    }
}

struct ProbeView: View {
    @StateObject private var probe: Probe
    @Environment(\.scenePhase) private var scene
    @Environment(\.isLuminanceReduced) private var dimmed
    private let schedule = PeriodicTimelineSchedule(from: Date(timeIntervalSince1970: 0), by: 1)

    init(experiment: Experiment) {
        _probe = StateObject(wrappedValue: Probe(experiment))
    }

    var body: some View {
        TabView(selection: $probe.page) {
            VStack(spacing: 3) {
                if probe.experiment.timeline {
                    TimelineView(schedule) { context in
                        VStack(spacing: 3) {
                            header(context.date)
                            volume(frame: context.date)
                        }
                    }
                } else {
                    TimelineView(schedule) { context in header(context.date) }
                    volume(frame: nil)
                }
                HStack(spacing: 5) {
                    Button { probe.refresh("tap") } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .accessibilityLabel("Refresh")
                    .frame(width: 44)
                    .disabled(!probe.mounted || probe.experiment.synthetic)
                    Button(probe.nextLabel) { probe.advance("tap") }
                        .font(.caption)
                        .lineLimit(1)
                        .minimumScaleFactor(0.7)
                        .disabled(probe.experiment.synthetic || (probe.classNumber > 0 && !probe.mounted))
                }
                .frame(minHeight: 44)
            }
            .onAppear { probe.record("page_appeared", ["observed": "0"]) }
            .onDisappear { probe.record("page_disappeared", ["observed": "0"]) }
            .tag(0)
            NowPlayingView()
                .onAppear { probe.record("page_appeared", ["observed": "1"]) }
                .onDisappear { probe.record("page_disappeared", ["observed": "1"]) }
                .tag(1)
        }
        .tabViewStyle(.page)
        .onAppear {
            probe.launch(scene: scene, dimmed: dimmed)
            probe.record("appeared")
        }
        .onDisappear { probe.record("disappeared") }
        .onChange(of: scene) { _, value in probe.scene(value) }
        .onChange(of: dimmed) { _, value in probe.record("dimmed", ["value": String(value)]) }
    }

    private func header(_ date: Date) -> some View {
        let host = probe.experiment.timeline ? "Timeline" : "Isolated"
        return HStack(spacing: 4) {
            Text("\(probe.experiment.label) \(probe.classNumber) · \(host)")
            Text(date, format: .dateTime.minute(.twoDigits).second(.twoDigits)).monospacedDigit()
        }
        .font(.caption2)
        .lineLimit(1)
        .minimumScaleFactor(0.7)
        .onChange(of: date, initial: true) { _, value in probe.sampleClock(value) }
    }

    @ViewBuilder private func volume(frame: Date?) -> some View {
        if probe.mounted {
            NativeVolume(probe: probe, renderedPage: probe.page, frame: frame)
                .id(probe.generation)
                .frame(height: 65)
        } else {
            Text(probe.classNumber == 0 ? "No class" : "Mounting…")
                .font(.caption)
                .frame(height: 65)
        }
    }
}

/// Device launches can choose both arms without development launch arguments.
struct ProbeLauncher: View {
    private let options = Experiment.launch(ProcessInfo.processInfo.arguments)
    @State private var choice = Experiment()
    @State private var started = false
    private var configure: Bool {
        #if targetEnvironment(simulator)
        ProcessInfo.processInfo.arguments.contains("--configure")
        #else
        true
        #endif
    }

    var body: some View {
        if let options {
            if configure && !started {
                ScrollView {
                    VStack {
                        Button(choice.lifetime == .retain ? "Retain" : "Fresh per class") {
                            choice.lifetime = choice.lifetime == .retain ? .fresh : .retain
                        }
                        Button(choice.timeline ? "Inside timeline" : "Isolated") { choice.timeline.toggle() }
                        Button(choice.setupFirst ? "Setup first" : "Class first") { choice.setupFirst.toggle() }
                        Button("Begin") { started = true }.tint(.green)
                    }.font(.caption)
                }
            } else {
                ProbeView(experiment: configure ? choice : options)
            }
        } else {
            Text("Check launch options")
        }
    }
}

@main struct NativeVolumeProbeApp: App {
    var body: some Scene { WindowGroup { ProbeLauncher() } }
}
