# Companion volume and foreground focus on watchOS

This project isolates the code path in FB25747428. The intermittent volume drop
was observed on a physical Watch running Teaching Timer. We have not established
whether this reduced project alone reproduces it.

Open FocusedVolume.xcodeproj with Xcode and use the FocusedVolume scheme.
For device testing, set your own development team and a unique bundle identifier.
A physical Watch and paired iPhone are needed to assess real companion audio.

1. Play Apple Music on the paired iPhone using AirPlay to an Apple TV at a low level.
2. Open Volume Focus on the Watch. The clock page hosts the companion control.
3. Leave the app. In Apple's standalone Now Playing app on the Watch, lower
   that same output to roughly 17%. Confirm the level on the phone.
4. Open Volume Focus again and turn the Crown slightly up once when the widget
   appears. Compare the iPhone slider before and after. Stop if it drops.
   Expected result is a small increase. The observed failure in Teaching Timer
   was a request for zero with playback continuing.
5. The second page is embedded Now Playing. Swiping to it and back is a separate
   comparison. Tapping the volume control on the clock requests a refocus.

The five files other than FocusedVolumeApp.swift are unchanged Swift sources from
Teaching Timer revision bc111bba3a4c1a682b0a2171436c7da95b38713f.
The sample preserves the one-second timer timeline, page selection, background
revision, native focus calls and media reload policy. It omits the class, extended
runtime session, settings, companion app and persistent journals. Console entries
show lifecycle and focus calls. They cannot confirm focus ownership or output level.
