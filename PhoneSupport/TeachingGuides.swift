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
                          "If available, turn on Settings → Display & Brightness → Always On. Allow \(AppIdentity.displayName) under Show Apps. Low Power Mode disables Always On.")
                GuideStep("Try a quiet count",
                          "Press the side button and turn on Silent Mode. In \(AppIdentity.displayName), tap the gear → Settings. For a visual-only count, turn off Count vibrations before your next count.")
                GuideStep("Choose what to see",
                          "Turn on Minutes left in the same settings to see time remaining in class. A count without vibrations temporarily shows Visual count in its place.")
            }
            Section("Try a practice class") {
                Text("Start a class, then tap 1-min count. Check for sound and vibrations. Lower your wrist to see how the clock updates. watchOS can slow updates or skip vibrations.")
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
                          "Tap Start class and check the suggested times. Tap Start class again for 60 minutes. Use Custom schedule to move the start in 15-minute steps or choose 75 minutes.")
                GuideStep("Read the clock",
                          "Watch the thin seconds hand to time a quick hold without tapping. The thick hand shows minutes. The wedge marks the finish. For 60-minute classes, the bright outer line shows time left.")
                GuideStep("Count a full minute",
                          "Tap 1-min count to fill the inner arc over 60 seconds. Optional cues build from one vibration at 10 seconds to six at 60, adding one every 10 seconds. Tap Stop count to cancel.")
            }
            Section("The gear menu") {
                GuideStep("Adjust the schedule",
                          "Tap Edit schedule, adjust the start or duration, then tap Save schedule.")
                GuideStep("Wrist-down updates",
                          "If shown, tap Start session or Resume session to help the clock keep updating when you lower your wrist. Stop session keeps the schedule and any count in progress.")
                GuideStep("Finish class",
                          "Tap End class and confirm to clear the schedule and stop both the session and the count.")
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
                          "Start music at low volume on your paired iPhone. Check that you hear it through the studio speakers.")
                GuideStep("Test from your teaching spot",
                          "Leave the iPhone plugged in or on AirPlay. With the clock visible and awake, turn the Digital Crown slightly. Listen for a change. Either Watch page can show an old volume level.")
                GuideStep("Pause or skip a song",
                          "Swipe left from the timer to Now Playing. Check the source first. It may show music from the Watch. Swipe right to return to the timer.")
            }
            Section("During class") {
                GuideStep("Sound drops unexpectedly",
                          "Stop turning the Crown, even if the ring looks low. Volume can drop to zero. Check the output on the iPhone and restore the volume gradually there.")
                GuideStep("Crown stops responding",
                          "Wake the timer and tap the speaker ring once. Wait about a quarter second, then try a small turn. If needed, swipe to Now Playing and back, or use the iPhone.")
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
                Text("Open \(AppIdentity.displayName) once on your Watch. On iPhone, open the Watch app and tap Face Gallery → Clean → Utility → Add to Watch.")
            }
            Section {
                Text("On your Watch, touch and hold Utility. Tap Edit and swipe left to Complications. Tap each slot, scroll to the app and tap its preview.")
                LabeledContent("Top left", value: AppIdentity.displayName)
                LabeledContent("Top right", value: "Battery (optional)")
                LabeledContent("Bottom", value: "Now Playing")
            } header: {
                Text("Choose shortcuts on the Watch")
            } footer: {
                Text("Choose Now Playing in the bottom slot. Music opens a different app.")
            }
            Section("Try the shortcuts") {
                Text("Press the Digital Crown to save, then tap the face. Tap the rolled mat to open \(AppIdentity.displayName) or the bottom shortcut to open Apple’s Now Playing app.")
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
