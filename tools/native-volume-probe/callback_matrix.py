#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Prepare and audit a local copy of the archived fake-backend comparison. No device commands."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "219d6367b7ddc0e9461736d2f4f861fe423f4359"
BITS = ("capabilities", "availability", "volume", "muted")
TARGET = 0.625


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def arms(reverse=False):
    cases = [(seed, mask) for mask in range(16) for seed in (0, 0.25)]
    plan = []
    for seed, mask in reversed(cases) if reverse else cases:
        for phase, value, callbacks, expected in (
            ("seed", seed, 15, seed), ("withhold", TARGET, 0, seed),
            ("test", TARGET, mask, None), ("repair", TARGET, 15, TARGET),
        ):
            plan.append(dict(label=f"{seed}-{mask:02}-{phase}", volume=value, mask=callbacks,
                             available=True, notify=bool(callbacks), expected=[value, expected, expected]))
    return plan


def change(text, old, new):
    require(text.count(old) == 1, "Unexpected archived source")
    return text.replace(old, new)


def gate_callbacks(text):
    # Reuse the four existing invocations in their original order. Record
    # completed calls, including a zero mask if a selector was unsupported.
    text = change(text, "@property NSInteger revision;", "@property NSInteger revision;\n@property unsigned int mask;")
    text = change(text, 'self.revision=[json[@"revision"] integerValue];',
                  'self.revision=[json[@"revision"] integerValue]; self.mask=[json[@"mask"] unsignedIntValue];')
    text = change(text, "id d=self.delegate;", """unsigned requested=Manager.revision<1?15:Manager.mask, delivered=0;
    id d=self.delegate;""")
    pattern = r"(?m)^    if\(\[d respondsToSelector:c\]\) (.*;)$"
    require(len(re.findall(pattern, text)) == 4, "Need exactly four archived callbacks")
    bits = iter((1, 2, 4, 8))

    def gate(match):
        bit = next(bits)
        return f"    if((requested & {bit}) && [d respondsToSelector:c]) {{ {match[1]} delivered|={bit}; }}"

    text = re.sub(pattern, gate, text)
    text = change(text, 'Record(@"fake_delegate_notification",Snapshot(self.view));',
                  '''NSMutableDictionary *result=[Snapshot(self.view) mutableCopy];
    result[@"delivered"]=@(delivered);
    Record(@"fake_delegate_notification",result);''')
    text = change(text, "Manager.muted=value;", 'Record(@"native_outgoing_setMuted",@{}); Manager.muted=value;')
    # Unchanged state is an observation too. Preserve the original change log.
    return change(text, 'NSDictionary *snapshot=@{@"nativeViews":snapshots};',
                  '''NSDictionary *snapshot=@{@"nativeViews":snapshots};
    if(self.revision>0) Record(@"matrix_sample",snapshot);''')


def extend_runner(text, plan):
    text = text[:text.index("ARMS = (")] + "ARMS = " + repr(plan) + text[text.index("\n\ndef utc_now"):]
    text = change(text, '("label", "volume", "notify", "available")',
                  '("label", "volume", "notify", "available", "mask")')
    text = change(text, 'row.get("event") == "native_state_changed"]', 'row.get("event") == "matrix_sample"]')
    text = change(text, 'r.get("event") == "native_state_changed" for r in rows))',
                  'r.get("event") == "matrix_sample" for r in rows))')
    text = change(text, "if not all(math.isclose(actual, expected,",
                  "if not all(expected is None or math.isclose(actual, expected,")
    text = change(text, '"command_rejected", "native_outgoing_setVolume"',
                  '"command_rejected", "native_outgoing_setMuted", "native_outgoing_setVolume"')
    text = change(text, "time.sleep(.3)", "time.sleep(.4)")
    return text.replace("eight_measured_state_arms_passed", "matrix_collected")


def prepare(output, reverse):
    output = output.absolute()
    require(output == output.resolve() and ROOT / "work" in output.parents, "Choose an unused directory under work/")

    def source(name):
        return subprocess.check_output(["git", "show", f"{ARCHIVE}:tools/{name}"], cwd=ROOT, timeout=10).decode()

    hook = gate_callbacks(source("watch-media-lab/NativeBaselineHook.m"))
    runner = extend_runner(source("watch-media-lab/native-state.py"), arms(reverse))
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    lab = output / "tools/watch-media-lab"
    lab.mkdir(parents=True)
    (lab / "NativeBaselineHook.m").write_text(hook)
    (lab / "native-state.py").write_text(runner)
    probe = output / "tools/native-volume-probe"
    probe.mkdir()
    for name in ("NativeVolumeProbe.swift", "Info.plist", "build.sh"):
        (probe / name).write_text(source("native-volume-probe/" + name))


def near(a, b):
    return (type(a) in (int, float) and type(b) in (int, float)
            and math.isclose(a, b, rel_tol=0, abs_tol=1e-5))


def score(rows, plan):
    """Reconcile delivered callbacks and two final samples for every command."""
    require(rows and rows[0]["event"] == "hook_started" and rows[0]["simulatorOnly"] is True
            and rows[0]["realEndpoint"] is False and rows[0]["rawCapabilityOverride"] == 0, "Wrong fixture")
    startup = {"hook_started", "capability_discovery", "before_data_source_replacement", "fake_data_source_installed"}
    shared = {"fake_delegate_notification", "native_state_changed"}
    regular = {"command_applied", "matrix_sample"}
    revisions = {}
    last = -1
    for row in rows:
        index = row["revision"]
        require(type(index) is int and row["fakeBackend"] is True and row["mainThread"] is True
                and math.isfinite(row["uptime"]) and row["uptime"] >= last, "Unexpected source or clock")
        require(row["event"] in shared | (startup if index == -1 else regular),
                "Unexpected event or outgoing setter")
        last = row["uptime"]
        revisions.setdefault(index, []).append(row)
    require(list(revisions) == [-1, *range(1, len(plan) + 1)]
            and rows == [r for group in revisions.values() for r in group], "Missing or reordered revision")
    installed = [r for r in revisions[-1] if r["event"] == "fake_data_source_installed"]
    require(len(installed) == 1 and installed[0]["capabilities"] > 0, "Expected one configured backend")
    identity = (installed[0]["view"], installed[0]["controller"])
    require(all(v and v != "none" for v in identity), "Missing native identity")
    measured, results, lag, changed = [], {}, [], 0
    for revision, arm in enumerate(plan, 1):
        group = revisions[revision]
        start = group[0]
        require(start["event"] == "command_applied" and start["notify"] is arm["notify"]
                and sum(r["event"] == "command_applied" for r in group) == 1, "Unexpected command")
        require(all(r["feedback"] is False and r["available"] is True and near(r["modelVolume"], arm["volume"])
                    and r["label"] == arm["label"] and r["capabilities"] == installed[0]["capabilities"]
                    for r in group), "Changed source or incorrect conditions")
        notifications = [r for r in group if r["event"] == "fake_delegate_notification"]
        require([r["delivered"] for r in notifications] == ([arm["mask"]] if arm["notify"] else [])
                and (not notifications or group[1] is notifications[0]),
                "Unexpected, missing or duplicate callback batch")
        samples = [r for r in group if r["event"] == "matrix_sample"]
        require(len(samples) >= 2 and 0.25 <= samples[-1]["uptime"] - start["uptime"] <= 1
                and 0 < samples[-1]["uptime"] - samples[-2]["uptime"] <= 0.2, "No settled pair")
        for r in group[1:]:
            if r["event"] == "fake_delegate_notification":
                state = r
            else:
                require(len(r["nativeViews"]) == 1, "Wrong native view count")
                state = r["nativeViews"][0]
            require((state["view"], state["controller"]) == identity, "Native identity changed")
        values = [[r["nativeViews"][0][k] for k in ("nativeModel", "viewValue", "sequencerOffset")]
                  for r in samples[-2:]]
        require(all(type(a) in (float, int) and 0 <= a <= 1 and near(a, b) and (e is None or near(a, e))
                    for a, b, e in zip(*values, arm["expected"])), "Unstable or unexpected state")
        measured.append(values[-1])
        if arm["label"].endswith("-test"):
            seed = arm["label"].split("-")[0]
            results.setdefault(seed, {})[arm["mask"]] = values[-1][1:]
            lag.append(samples[-1]["uptime"] - start["uptime"])
            if notifications and any(not near(notifications[0][k], v)
                                     for k, v in zip(("viewValue", "sequencerOffset"), values[-1][1:])):
                changed += 1
    summary = {}
    for seed, outcomes in results.items():
        synced = sorted(m for m, pair in outcomes.items() if all(near(v, TARGET) for v in pair))
        stale = sorted(m for m, pair in outcomes.items() if all(near(v, float(seed)) for v in pair))
        require(15 in synced and 0 in stale, "Control condition failed")
        summary[seed] = dict(synced=synced, stale=stale,
                             other={m: v for m, v in outcomes.items() if m not in synced + stale},
                             sufficientAlone=[name for i, name in enumerate(BITS) if (1 << i) in synced])
    return measured, dict(seeds=summary, afterBatchDisagreements=changed,
                          lastTestSampleMS=[round(t * 1000, 1) for t in (min(lag), max(lag))])


def audit(folder):
    run = json.loads((folder / "run.json").read_bytes())
    require(run["fixtureBundle"] == "net.qays.TeachingTimer.VolumeProbe"
            and run["status"] == "matrix_collected" and run["executeRequested"] is True and
            run["cleanup"] == [dict(stage=s, acknowledged=True) for s in
                               ("terminate-injected-fixture", "restore-ordinary-fixture")], "Incomplete cleanup or run")
    plan = run["arms"]
    require(plan in (arms(), arms(True)), "Wrong comparison plan")
    raw = (folder / "NativeBaselineJournal.jsonl").read_bytes()
    prior = folder / "prior-NativeBaselineJournal.jsonl"
    prefix = prior.read_bytes() if prior.exists() else b""
    require(raw.startswith(prefix) and raw.endswith(b"\n"), "Truncated final journal")
    rows = [json.loads(line) for line in raw[len(prefix):].splitlines()]
    require(rows == json.loads((folder / "current-process-journal.json").read_bytes()), "Final journal mismatch")
    measured, summary = score(rows, plan)
    require([(r["revision"], r["label"], r["measuredGetterViewSequencer"]) for r in run["results"]]
            == [(i, a["label"], v) for i, (a, v) in enumerate(zip(plan, measured), 1)],
            "Live and final observations diverged")
    return dict(records=len(rows), commands=len(measured), outgoingSetters=0, **summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "audit"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--reverse", action="store_true")
    opts = parser.parse_args()
    if opts.action == "prepare":
        prepare(opts.folder, opts.reverse)
    else:
        if opts.reverse:
            parser.error("audit infers the order from the archived plan")
        print(json.dumps(audit(opts.folder), indent=2))
