// SPDX-License-Identifier: MPL-2.0
// Host-only counterfactual. This supplies inputs to the production focus
// state machine. It cannot tell which inputs SwiftUI actually delivered.
@main struct SelectionModel {
    @MainActor static func main() {
        for (label, sequence) in [("Normal", [true, false, true]),
                                  ("Old then corrected", [true, true, false, true]),
                                  ("Only old during absence", [true, true, true])] {
            var state = VolumeFocusState()
            let changes = sequence.compactMap { active -> String? in
                guard let change = state.update(wantsFocus: active, generation: 1) else { return nil }
                return "\(active ? "focus" : "resign")@\(change.settlingSeconds)"
            }
            print(label, changes.joined(separator: ","))
            if sequence.contains(false) {
                precondition(changes == ["focus@0.0", "resign@0.0", "focus@0.0"])
            } else {
                precondition(changes == ["focus@0.0"])
                let manual = state.update(wantsFocus: true, generation: 2)
                precondition(manual?.resignBeforeFocus == true && manual?.settlingSeconds == 0.25)
            }
        }
        let diagnostics = VolumeControlDiagnostics { _, _ in }
        let pending = diagnostics.requested(true, source: "refocus", settlingSeconds: 0.25)
        diagnostics.lastViewSnapshot = ["lastViewTimerPageSelected": "false"]
        precondition(diagnostics.canInvoke(pending))
        let departed = diagnostics.requested(false, source: "update")
        precondition(!diagnostics.canInvoke(pending) && diagnostics.canInvoke(departed))
        print("A new request invalidates the pending call. A snapshot change alone leaves it eligible.")
    }
}
