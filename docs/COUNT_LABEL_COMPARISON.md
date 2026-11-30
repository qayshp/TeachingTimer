# Count and Start session on the Watch face

The adjacent controls appear when a class is saved and its wrist-down session
is stopped. The Count button has less room in this state. We compared its
current one-line fallback with a two-line fallback that spells out **1-min
count** and **Stop count**. The clock hands stay in the foreground in both.

**Keep the current compact fallback.** A two-line title makes the duration more
explicit at rest, but the extra line overflows the smallest Watch when status is
also visible. An idle-only duration label remains an option if teachers find
the short **Count** label unclear. The experiment did not change the app.

## 40 mm SE 3

![Lower face of the SE 3 with the current and two-line labels, while ready and counting. The proposed four lines cross the button outline during a visual count.](images/count-layout/se-40mm.png)

With the hands clear, **1-min** above **count** fits in the idle button. During
a visual-only count the same layout puts **Stop**, **count**, **Visual** and
**count** on four lines. The first and last lines cross the outline even with
both hands clear. The current **Stop** and its two-line status fit. A seconds
hand crossing Count temporarily obscures part of either label. A hand crossing
the session button similarly obscures part of **Start session**.

## 49 mm Ultra 4

![Lower face of the Ultra with each label at the same three hand positions. The two-line title and single-line Visual count status fit inside the larger button.](images/count-layout/ultra-49mm.png)

The wider button keeps **Visual count** on one line. All three lines of the
proposed active label fit here, including at maximum text size. The hand still
crosses letters in either version. The Ultra result alone would have missed
the overflow on the SE.

## Test conditions

Xcode 27.2 (27B52), watchOS Simulator 27.2 (24S118), November 30, 2026. A
synthetic current class had an intentionally stopped session and vibrations
disabled for these counts. The image comparison used maximum Dynamic Type.
Both layout variants share the same action widths, fonts, status, accessibility
labels and foreground hands. The hands sampled 09:09:50 (clear), 09:34:34
(across Count), and 09:26:26 (across Start session). The images crop the lower
face from individual Simulator screenshots. The runner retains the full frames.

On unmodified development app builds at default and maximum text size, the
accessibility tree exposed **Start one-minute count** with **Ready**,
**Stop count** with **Visual count** after a tap, and **Ready** again after the
second tap. The separate **Start session** button stayed hittable with a
nonoverlapping frame throughout. These assertions passed on both the 40 mm
SE 3 and 49 mm Ultra 4. VoiceOver speech, traversal and in-class readability on
a moving wrist still need a person using a physical Watch.

The [Watch face checks](../tools/watch-face-checks/README.md) reproduce the
accessibility assertions on a seeded Simulator and the matching-position
visual experiment on disposable Watches.
