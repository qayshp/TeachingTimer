// SPDX-License-Identifier: MPL-2.0
// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

import SwiftUI

struct TeachingGuides: View {
    var body: some View {
        Section("Teaching with Apple Watch") {
            NavigationLink {
                BeforeClassGuide()
            } label: {
                Label("Before class", systemImage: "checklist")
            }
            .accessibilityIdentifier("guide-before-class")
            FirstClassLink()
            NavigationLink {
                MusicGuide()
            } label: {
                Label("Music & troubleshooting", systemImage: "music.note")
            }
            .accessibilityIdentifier("guide-music")
            NavigationLink {
                TeachingFaceGuide()
            } label: {
                Label("Set up a teaching face", systemImage: "applewatch")
            }
            .accessibilityIdentifier("guide-teaching-face")
        }
    }
}

private struct FirstClassLink: View {
    var body: some View {
        NavigationLink {
            FirstClassGuide()
        } label: {
            Label("Teach your first class", systemImage: "clock")
        }
        .accessibilityIdentifier("guide-first-class")
    }
}

private struct BeforeClassGuide: View {
    var body: some View {
        Form {
            Section("On your Watch") {
                GuideStep("Check the display",
                          "If available, enable Settings → Display & Brightness → Always On. Allow \(AppIdentity.displayName) under Show Apps. Low Power Mode disables Always On.")
                GuideStep("Try a quiet count",
                          "Press the side button and turn on Silent Mode. In \(AppIdentity.displayName), tap the gear → Settings. For a visual-only count, turn off Count vibrations before starting the count.")
                GuideStep("Choose what to see",
                          "Enable Minutes left for class time remaining. Visual count replaces it during a count without vibrations.")
            }
            Section("Try a practice class") {
                Text("Try a one-minute count. Check the sound and vibrations, then lower your wrist. watchOS can slow updates or skip vibrations.")
                FirstClassLink()
            }
        }
        .navigationTitle("Before class")
    }
}

private struct FirstClassGuide: View {
    var body: some View {
        Form {
            Section("On your Watch") {
                GuideStep("Check the start and finish",
                          "Tap Start class and check the suggested start and finish. Tap Start class again for 60 minutes, or use Custom schedule to change the start or choose 75 minutes.")
                GuideStep("Read the clock",
                          "Time a quick hold with the thin seconds hand. The thick hand shows minutes. The wedge marks the finish. In a 60-minute class, the bright outer line shows time left.")
                GuideStep("Count a full minute",
                          "Tap 1-min count. The arc fills in 60 seconds. Optional vibrations come every 10 seconds, from one at 10 seconds to six starting at 60. Some may be skipped. Tap Stop count to cancel.")
            }
            Section("The gear menu") {
                GuideStep("Adjust the schedule",
                          "Use Edit schedule to correct the start or duration. If updates slow with your wrist down, try Start session or Resume session. Neither changes the schedule.")
                GuideStep("Finish class",
                          "Stop session leaves the class and count running. Choose End class and confirm to clear the schedule and stop both the session and the count.")
            }
        }
        .navigationTitle("Teach your first class")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct MusicGuide: View {
    var body: some View {
        Form {
            Section("At the studio") {
                GuideStep("Check the music source",
                          "Start music quietly on the iPhone paired with your Watch. The timer can’t control a different studio phone.")
                GuideStep("Test from your teaching spot",
                          "Leave the phone connected to the studio speakers. Wake the timer and turn the Digital Crown slightly. Listen for a change. Either Watch page can show an old volume level.")
                GuideStep("Pause or skip a song",
                          "Swipe left from the timer for Now Playing. Check the source first, since it can show music from the Watch. Swipe right to return to the timer.")
            }
            Section("During class") {
                GuideStep("Sound drops unexpectedly",
                          "Stop turning the Crown. Volume can drop to zero. Check the output on the iPhone and restore the level gradually there.")
                GuideStep("Crown stops responding",
                          "Wake the display, tap the speaker ring once and try a small turn. If needed, swipe to Now Playing and back, or use the iPhone.")
                GuideStep("Song progress freezes",
                          "Swipe to the timer and back to refresh the position. If it stalls again, try Apple’s standalone Now Playing app on the Watch.")
            }
        }
        .navigationTitle("Music & troubleshooting")
        .navigationBarTitleDisplayMode(.inline)
    }
}

struct TeachingFaceGuide: View {
    var body: some View {
        Form {
            Section("Add the Utility face") {
                Text("Open \(AppIdentity.displayName) on your Watch. To add Utility, open Watch on iPhone and tap Face Gallery → Clean → Utility → Add to Watch.")
            }
            Section {
                Text("On your Watch, touch and hold Utility. Tap Edit and swipe left to Complications. Tap each slot, scroll to the app and tap its preview.")
                LabeledContent("Top left", value: AppIdentity.displayName)
                LabeledContent("Top right", value: "Battery")
                LabeledContent("Bottom", value: "Now Playing")
            } header: {
                Text("Choose shortcuts on the Watch")
            } footer: {
                Text("Music opens a different app. Choose Now Playing.")
            }
            Section("Try the shortcuts") {
                Text("Press the Crown to save, then tap the face. Tap the rolled mat to return to class or the bottom to open Apple’s Now Playing app.")
            }
        }
        .navigationTitle("Set up a teaching face")
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct GuideStep: View {
    let title: LocalizedStringKey
    let detail: LocalizedStringKey

    init(_ title: LocalizedStringKey, _ detail: LocalizedStringKey) {
        self.title = title
        self.detail = detail
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title).font(.headline).accessibilityAddTraits(.isHeader)
            Text(detail)
        }
        .padding(.vertical, 4)
    }
}

#Preview("Teaching guides") {
    NavigationStack {
        Form { TeachingGuides() }
            .navigationTitle(AppIdentity.displayName)
    }
}

#Preview("Large text") {
    NavigationStack { TeachingFaceGuide() }
        .dynamicTypeSize(.accessibility3)
}
