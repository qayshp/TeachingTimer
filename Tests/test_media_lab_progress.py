# SPDX-License-Identifier: MPL-2.0
"""Portable tests for the optional, local Watch media review. No device or OCR required."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/media-lab"))
import review_progress as progress
from progress_analysis import TRACK
from transport import transport


def silent_cycle():
    events = []

    def add(event, now, pub, anchor, position, command):
        events.append(dict(runID="synthetic", eventSequence=len(events) + 1, event=event,
                           progressArm="baseline", trackID=TRACK, duration=180, playing=pub != 2,
                           route=["fixture"], routeGeneration=0, timestampUnix=100 + now, uptime=now,
                           playerCurrentTime=position + (0 if pub == 2 else now - anchor),
                           lastMetadataEvent=command, lastMetadataRate=int(pub != 2),
                           lastMetadataTimestampUnix=100 + anchor, lastMetadataUptime=anchor,
                           lastMetadataPosition=position, metadataPublishCount=pub, playbackStateWriteCount=pub,
                           explicitPlaybackState=True, reportedPlayingState=pub != 2))
    for at in range(28):
        add("heartbeat" if at else "launch_play", at, 1, 0, 0, "launch_play")
    add("remote_pause", 28, 2, 28, 28, "remote_pause")
    add("activation_requested", 31.91, 2, 28, 28, "remote_pause")
    events[-1]["source"] = "remote_play"
    add("activation_result", 31.93, 2, 28, 28, "remote_pause")
    events[-1]["activated"] = True
    add("prepare_after_activation", 31.95, 2, 28, 28, "remote_pause")
    events[-1].update(playerCurrentTime=0, prepared=True)
    for at in range(32, 60):
        add("remote_play" if at == 32 else "heartbeat", at, 3, 32, 28, "remote_play")
    samples = [dict(index=i, started=100 + at, read=100.01 + at, ended=100.2 + at,
                    pauseLabels=int(i != 3), playLabels=int(i == 3))
               for i, at in enumerate((3, 14, 25, 30, 34, 45, 56))]
    return events, samples


class TransportTests(unittest.TestCase):
    def test_pause_reload_and_resume_labelling(self):
        report = transport(*silent_cycle())
        self.assertEqual(report["preparePositions"], [0])
        self.assertEqual(report["pauseAt"], 28)
        self.assertEqual(report["pauseSeconds"], 4)
        self.assertEqual(report["brackets"][-1]["lastPosition"], 53)
        self.assertEqual([r["window"] for r in report["brackets"]], ["before"] * 3 + ["after"] * 3)

    def test_wrong_source_missed_command_false_zero_and_heartbeat_rejected(self):
        for i, changes in [
            (0, dict(lastMetadataPosition=10)), (28, dict(event="ui_pause")),
            (30, dict(activated=False)), (31, dict(playerCurrentTime=78)), (31, dict(playerCurrentTime=1000)),
            (32, dict(playerCurrentTime=0)), (33, dict(reportedPlayingState=False)),
            (38, dict(event="play_failed_returned_false")),
            (50, dict(timestampUnix=111)), (42, dict(trackID="other")), (42, dict(duration=90)),
            (10, dict(routeGeneration=1)), (42, dict(eventSequence=5)), (16, dict(lastMetadataRate=0)),
            (11, dict(playerCurrentTime=0)), (12, dict(metadataPublishCount=0)), (16, dict(runID="other")),
        ]:
            events, samples = silent_cycle()
            events[i].update(changes)
            with self.subTest(i=i, changes=changes), self.assertRaises(ValueError):
                transport(events, samples)

    def test_offset_cannot_shift_both_pause_and_resume(self):
        events, samples = silent_cycle()
        for row in events[28:]:
            row["lastMetadataPosition"] += 75
            row["playerCurrentTime"] += 75
        with self.assertRaisesRegex(ValueError, "jumped on pause"):
            transport(events, samples)

    def test_button_and_brackets_must_match(self):
        for i, changes in [(3, dict(playLabels=0)), (3, dict(ended=133)), (1, dict(ended=120)),
                           (0, dict(started=99)), (6, dict(started=143, ended=143.1))]:
            events, samples = silent_cycle()
            samples[i].update(changes)
            with self.subTest(i=i), self.assertRaises(ValueError):
                transport(events, samples)


class PixelReviewTests(unittest.TestCase):
    def setUp(self):
        self.frames = [dict(index=i, buttonShape="pause-like", clockwiseDegrees=10, bright=30, changed=0)
                       for i in range(3)]
        self.bounds = [dict(window="before", firstPosition=s, lastPosition=s + 1) for s in (4, 15, 26)]
        self.ax = [dict(buttonValues=["2%"], playLabels=0, pauseLabels=1) for _ in range(3)]

    def readings(self):
        return progress.inspect_readings(self.frames, self.bounds, self.ax)

    def test_corresponding_title_artist_and_position(self):
        rows = [dict(text=text, corroborated=True, x=0.5, y=y)
                for y, text in [(0.6, "Silent Watch PCM"), (0.7, "Local Watch f ixture")]]
        self.assertTrue(progress.visible_item(rows))
        for edit in [dict(corroborated=False), dict(text="not the right track"), dict(y=0.2), dict(x=0.2)]:
            self.assertFalse(progress.visible_item([dict(rows[0], **edit), rows[1]]))

    def test_background_pixels_are_not_arc_motion(self):
        self.frames[1]["changed"] = 15
        result = progress.segment(self.readings(), "bare")
        self.assertEqual(result["motion"], "stationary")
        self.assertFalse(result["identicalRingPixels"])

    def test_timing_and_position_needed(self):
        readings = self.readings()
        for r in readings:
            r["angle"] = 2 * r["upper"]
        self.assertEqual(progress.segment(readings, "system")["motion"], "tracks_source")
        self.assertEqual(progress.segment(readings[:2], "bare")["motion"], "offset_only")
        single = progress.segment(readings[:1], "bare")
        self.assertIsNone(single["sourceAdvanceSeconds"])
        self.assertEqual(single["sourcePositionSeconds"], [4, 5])
        for row, angle in zip(readings, [18, 31, 44]):
            row["angle"] = angle
        self.assertEqual(progress.segment(readings, "bare")["motion"], "other")
        readings[2]["angle"] = 78
        self.assertEqual(progress.segment(readings, "system")["motion"], "other")

    def test_no_arc_is_unscored_without_independent_zero(self):
        for f in self.frames:
            del f["clockwiseDegrees"]
            f["bright"] = 0
        with self.assertRaises(ValueError):
            self.readings()
        with self.assertRaises(ValueError):
            progress.inspect_readings(self.frames, self.bounds)
        for sample in self.ax:
            sample["buttonValues"] = ["0%"]
        result = progress.segment(self.readings(), "bare")
        self.assertEqual(result["motion"], "accessible_zero_no_arc")
        self.assertEqual(result["degrees"], [None] * 3)

    def test_wrong_transport_empty_disconnected_or_conflicting_values(self):
        original = deepcopy(self.frames)
        for edit in [dict(buttonShape="play-like"), dict(index=6), dict(clockwiseDegrees=90),
                     dict(clockwiseDegrees=None, bright=3)]:
            self.frames[1] = dict(original[1], **edit)
            with self.assertRaises(ValueError):
                self.readings()
        self.frames = original
        for values in ([], ["2%", "2%"], ["1:00"], ["101%"]):
            self.ax[1]["buttonValues"] = values
            with self.assertRaises(ValueError):
                self.readings()

    def test_seek_may_match_only_relative_correction(self):
        publications = [dict(lastMetadataPosition=0, lastMetadataRate=1, lastMetadataUptime=5),
                        dict(lastMetadataPosition=120, lastMetadataUptime=35)]
        groups = [[dict(angle=38)], [dict(angle=215, lower=125, upper=126)]]
        relative = progress.seek_test(groups, publications)
        self.assertTrue(relative["fitsPriorPlusCorrection"])
        self.assertFalse(relative["fitsCurrentPosition"])
        groups[1][0]["angle"] = 253
        current = progress.seek_test(groups, publications)
        self.assertTrue(current["fitsCurrentPosition"])
        self.assertFalse(current["fitsPriorPlusCorrection"])

    def test_half_speed_requires_a_still_reference_and_compares_distinct_models(self):
        pubs = [dict(lastMetadataPosition=0, lastMetadataRate=1, lastMetadataUptime=40),
                dict(lastMetadataPosition=30, lastMetadataRate=0.5, lastMetadataUptime=70)]
        pre = [dict(percent=1, angle=9) for _ in range(3)]
        post = [dict(percent=9, angle=37, lower=32, upper=33) for _ in range(3)]
        result = progress.rate_test([pre, post], pubs)
        self.assertTrue(result["fitsFixedTime"])
        self.assertFalse(result["fitsNewAnchor"] or result["fitsLivePosition"] or result["fitsUnchanged"])
        self.assertTrue(result["fitsHalfway"])
        post[1].update(percent=21, angle=80)
        self.assertFalse(progress.rate_test([pre, post], pubs)["fitsFixedTime"])
        pre[0]["percent"] = 4
        self.assertIn("unscored", progress.rate_test([pre, post], pubs))
        pre[0]["percent"] = 1
        for sample in post:
            sample.update(percent=18, angle=67)
        result = progress.rate_test([pre, post], pubs)
        self.assertFalse(result["fitsFixedTime"])
        self.assertTrue(result["fitsLivePosition"])
        pre[-1]["angle"] = 54
        self.assertIn("unscored", progress.rate_test([pre, post], pubs))

    def test_unprofiled_speed_reports_only_measured_direction_between_stable_arcs(self):
        pre = [dict(angle=34)] * 3
        for angle, direction in ((18, "backward"), (42, "inconclusive"), (50, "forward")):
            post = [dict(angle=angle)] * 3
            result = progress.rate_test([pre, post], [])
            self.assertEqual(result["direction"], direction)
            self.assertEqual(result["observedChangeDegrees"], angle - 34)
            self.assertNotIn("fitsFixedTime", result)
        for post in ([], [dict(angle=16)], [dict(angle=16), dict(angle=21)]):
            self.assertNotIn("direction", progress.rate_test([pre, post], []))

    def test_faster_player_discriminates_backward_jump_from_moving_toward_new_anchor(self):
        pubs = [dict(lastMetadataPosition=0, lastMetadataRate=1, lastMetadataUptime=40),
                dict(lastMetadataPosition=30, lastMetadataRate=1.5, lastMetadataUptime=70)]
        pre = [dict(percent=9, angle=38) for _ in range(3)]
        post = [dict(percent=5, angle=22, lower=37 + i, upper=39 + i) for i in (0, 16, 33)]
        result = progress.rate_test([pre, post], pubs)
        self.assertTrue(result["fitsFixedTime"])
        self.assertFalse(result["fitsHalfway"] or result["fitsNewAnchor"] or result["fitsLivePosition"])

    def test_multiple_models_may_match_or_clip(self):
        def control(length, angle, percent):
            report = dict(pauseAt=43, pauseSeconds=length, preparePositions=[0])
            groups = [[dict(percent=9, angle=38)], [dict(percent=percent, angle=angle, lower=44, upper=46)]]
            return progress.pause_test(groups, report, 24)
        brief = control(3.5, 31, 7)
        self.assertTrue(brief["fitsEarlierMinusPause"] and brief["fitsUnchanged"])
        longer = control(10.5, 17, 3)
        self.assertTrue(longer["fitsEarlierMinusPause"])
        self.assertFalse(longer["fitsUnchanged"] or longer["fitsLivePosition"])
        clipped = control(18, None, 0)
        self.assertTrue(clipped["clippedOrMissing"])
        self.assertIsNone(clipped["fitsEarlierMinusPause"])
