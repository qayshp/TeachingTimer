# Read the teaching face

Start a class, check the suggested schedule, and try phone volume before teaching.
The clock hands always show real time; a class does not reset them.
This guide pictures current builds. Public beta build 37 labeled
the upper-left button **Class** and its on-face session action **Resume**. See
the [historical build-37 guide](TESTER_GUIDE.md) for that version's steps.

## Quick launch from a watch face

The **Teaching Timer** complication first appeared in Maintainer TestFlight
build **261113.0211.55**. It requires a newer build than build 37.
Choose the name installed on the Watch. Internal builds use **Session Clock
Beta**. Earlier builds use **Teaching Timer** or **Teaching Timer Beta**.

1. Open Session Clock on the Watch once after installing the updated build.
2. Press and hold your watch face, tap **Edit**, and choose **Complications**.
3. Select a supported slot and choose **Session Clock**, then finish editing.

Tap the complication to open the app. This does not start a new class, reset its
schedule or request a session independently of the app's normal recovery logic.
It supports circular, corner, inline and rectangular layouts; each watch face
decides which slots are available. The complication is a static launcher rather
than a live class timer, so it does not need access to saved class data or regular
timeline refreshes.

Maintainer TestFlight **261113.1031.57** replaces the generic timer symbol from
build 55 with a monochrome rolled mat and clock. The artwork follows the app icon, with broad
hands/rim and an open mat curl rather than gradients or small ticks.

![Monochrome mat-and-clock launcher in corner and circular slots](images/complication-2026-11-13/se3-mat-clock-awake.png)

![The same launcher in Simulator Lock / reduced luminance](images/complication-2026-11-13/se3-mat-clock-dim.png)

November 13, 2026: SE 3 40 mm Simulator, watchOS 27.2. The new corner and circular
glyphs render in awake and dimmed states. The [rectangular slot](images/complication-2026-11-13/se3-mat-clock-rectangular.png)
also renders correctly. The smaller [inline glyph](images/complication-2026-11-13/se3-mat-clock-inline.png)
is a compact brand cue beside the app name, including [under Lock](images/complication-2026-11-13/se3-mat-clock-inline-dim.png);
the mat curl and hands are clearer in corner/circular slots. Tap-to-open keeps
class timing intact. See
[artwork and reproduction notes](design/complication-glyph/README.md).

### Session Clock and native Now Playing together

Use **Utility** for direct shortcuts to both apps. On iPhone, go to
**Watch → Face Gallery → Clean → Utility → Add to Watch**. Alternatively,
touch and hold the current face on the Watch and add Utility from **New**.

On the Watch, touch and hold Utility, tap **Edit** and swipe left to
**Complications**. Tap a slot, scroll to the app and tap its preview.

- **Top Left → Session Clock** (the mat-and-clock icon).
- **Top Right → Battery** (optional).
- **Bottom → Now Playing** (the long curved slot). Choose Now Playing to
  open Apple's standalone player. Music is a different app.

Press the Crown to save, then tap the face. Try each shortcut before class.
If the iPhone picker omits Session Clock, choose it on the Watch itself.

![Utility with Session Clock, Battery and Now Playing](images/companion-setup/utility-se3.png)

The [27.3 Simulator check](OPTIONAL_COMPANION.md#utility-face-prototype)
verified both shortcuts. Setting up the face manually works without installing
the optional iPhone companion. The following image shows the earlier layout.

![Utility with Teaching Timer at top left and native Now Playing at bottom](images/complication-2026-11-13/se3-utility-launchers.png)

Both taps were verified on SE 3 40 mm / watchOS 27.2 Simulator: the top-left
launcher opened Teaching Timer, and the bottom launcher opened Apple's standalone
Now Playing app, not Music. The owner subsequently confirmed this setup works on
the Watch. Native Now Playing showed **Not Playing** in the Simulator without an
active media source; this test establishes launch behavior, not paired playback.

The slot matters: Now Playing was offered in Utility's bottom picker, not its
upper picker. Infograph does not offer the same native launcher. Keep Infograph
and add Utility as a separate teaching face if preferred; no app update is needed
for the layout once the Session Clock complication is installed.

## Dial and controls

![SE 3 teaching face with a running class and count](images/polish-2026-11-05/se3-count.png)

November 5, 2026 interface refinement: SE 3 40 mm Simulator, watchOS 27.2,
Xcode 27.2. The local development artifact is build **41**, source
`683886f9491e-dirty`, built November 5 at 23:34:26 PST
(`2026-11-06T07:34:26Z`). Its uncommitted changes included this interface refinement
and the compiler callback fix. This is not a released TestFlight build.

This is a simulated class. The red crossed-phone symbol is watchOS's
disconnected-phone indicator; this image does not demonstrate working paired
audio. The visual key below explains the image without covering the hands or
controls. See [current status](../DEVELOPMENT_STATUS.md) for later source/build
evidence; the externally available beta may be an earlier build.

| Where to look | What it means / what to do |
| --- | --- |
| **Gear ⚙**, upper left | Opens the class menu and Settings. Edit the current schedule, stop/resume its session, or explicitly begin/end a class. |
| System time, upper right | watchOS supplies the digital time. The dial continues behind it and the gear button. |
| Long, thin hand (yellow here) | Real-world seconds, ticking once per second when watchOS permits. |
| Short, thick hand (white here) | Real-world minutes, including the current second's fraction of a minute. Its thickness distinguishes it in monochrome. |
| Outer bright perimeter | For a 60-minute class, the time still ahead, clockwise toward the scheduled finish. Past time has less visual weight. A 75-minute class keeps its finish marker but omits this single-revolution progress line. |
| Inward wedge | Scheduled class finish. It is visible from the start and grows modestly halfway through the scheduled interval. |
| Speaker ring and small refresh arrow | Turn the Crown to change the **paired iPhone's** media volume. Tap the ring to request a refresh if it stops responding. Visual feedback alone does not confirm audible volume changed. |
| **Stop count**, lower center | A one-minute count is active. Tap to cancel. When inactive it reads **1-min count**; without a class it offers **Start class**. |
| Small inner dot/arc | Time since the count tap, independent of the wall clock. It starts at the tap's clock position and grows for 60 seconds; a clock correction does not restart it. |
| **Start session** or **Resume session**, when shown beside Count | Requests the session that supports wrist-down updates. Class timing and the count stay independent. |
| Two dots, bottom | Two swipe pages: the teaching face and Apple's native media controls. |

Enable **Minutes left** in Settings for the remaining-minutes label. Before the
scheduled start it shows the start time. At the scheduled end it changes to
**Class time up**. A visual-only count temporarily
uses that line for **Visual count**; session startup or renewal can also take
priority. The preference stays enabled.

## Three independent things

**Class schedule** is the saved start, duration and finish. Default Start uses a
60-minute class. The suggested start is usually the preceding quarter-hour.
If the next quarter-hour is two minutes away or closer, the app suggests it
instead. For example, opening at 6:40 suggests 6:30 and opening at 6:43
suggests 6:45. Custom schedule changes only this class.

**Session** is the mindfulness runtime that helps keep the app available and
the clock updating wrist-down. **Stop session** leaves the class intact.
**Start session** or **Resume session** requests a session without changing the
class schedule.
An intentional Stop stays stopped after reopening; reopening can recover a
session that was meant to run. **New class** and
**End class** are separate, confirmed actions. An old class clears 30 minutes
after its scheduled end; the next class never starts silently.

**Count** measures time from its own tap. Vibration groups of 1–6 begin at
10, 20, 30, 40, 50 and 60 seconds. The inner arc fills at 60 seconds and remains
while the final group finishes, normally around 64.8 seconds. This brief hold
also occurs with vibrations disabled. Late or skipped haptics do not erase the
arc. **Gear → Settings** controls count vibrations and optional minutes remaining.

## When the session stops

The separate recovery button says **Start session** when this app launch has
not recorded a successful session start, or **Resume session** after one has run.
Either requests wrist-down support without restarting class timing or a count.
The gear menu explains the session under **Wrist-down updates**; it also shows
the session's current status. An explicit Stop stays stopped until you request
a session again. A **Start session** label after reopening does not mean your
class schedule was lost.

| SE 3 40 mm | Ultra 49 mm, maximum text |
| --- | --- |
| ![Count and complete Resume session action on SE 3](images/polish-2026-11-05/se3-resume.png) | ![Complete Resume session action on Ultra at maximum text size](images/polish-2026-11-05/ultra-resume-maximum.png) |

These are Simulator captures of the same interface refinement, not physical
haptic, Crown-volume or Always-On verification.

## Music during teaching

The timer targets the iPhone; native Now Playing can instead show Watch music.
Check the source before class. If the timer stops adjusting volume, tap the
speaker once and allow about a quarter second before trying the Crown again.
The outline around the arrow acknowledges the attempt. If the timer still
doesn't respond, try the media page or the phone's volume buttons.

Native song progress can still freeze even when Pause and volume work. Swipe
away and back to refresh its position; it can stall again. Eligible longer
wrist-down intervals also trigger a bounded refresh on wake. Use audible music
as a cross-check before timing a pause to the end of a song.

If the sound drops unexpectedly, stop turning the Crown. Check the output and
volume on the iPhone and restore sound gradually there. Switching pages has
sometimes helped, but either Watch control can show a stale level.

See the
[build-37 guide](TESTER_GUIDE.md) (historical) for that build's setup and
[support](../SUPPORT.md) for reporting an incident after class.
