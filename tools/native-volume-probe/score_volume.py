#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Offline compact Watch logs, empirical volume increments and first requests."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import reduce
from itertools import combinations, groupby
import json
from math import gcd
from pathlib import Path
import re
import sys
from typing import NamedTuple


# Integer billionths preserve both steps, six-place logs and finer phone inputs.
UNIT = 1_000_000_000
ROUNDING = 1_000
STEPS = {"timer": 375_000, "embedded": 390_625}
CLIENTS = {"TeachingTimer": "timer", "NanoNowPlayingViewService": "embedded",
           "NativeVolumeProbe": "probe", "SelectionCheck": "selection"}
PROCESS = re.compile(r"^(?P<time>.{23})\s+\S+\s+(" + "|".join(CLIENTS) + r")\[(\d+):[^]]+\]\s*(.*)")
KNOWN_PROCESS = re.compile(r"(?:^|\s)(?:" + "|".join(CLIENTS) + r")\[\d+:")
VALUE = re.compile(r"(setVolume to:|MPLogVolume volume:)\s*([01]\.\d{6})(?=\s|$)")
DISPATCH = re.compile(r"Sending UIEvent type: 7; subtype: (\d+); to windows: 1(?:;|\s|$)")
LABEL = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,39}")
CHECKS = ("supervised", "outsideClass", "quietLimitedOutput", "sameKnownOutput",
          "samePlayerAndTrack", "controlWorking", "samePageWristAndDelay", "ringAgreesWithPhone")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def level(value):
    require(isinstance(value, (str, int, Decimal)) and not isinstance(value, bool),
            "use a decimal level between zero and one")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError("invalid decimal level") from None
    require(number.is_finite() and 0 <= number <= 1 and number.as_tuple().exponent >= -9,
            "levels need 0 through 1 and at most nine decimal places")
    return int(number * UNIT)


def scalar(units):
    return format(Decimal(units) / UNIT, "f")


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d{3})?", value),
            "use local YYYY-MM-DD HH:MM:SS with optional milliseconds")
    return datetime.fromisoformat(value)


class Event(NamedTuple):
    time: datetime
    client: str
    pid: str
    kind: str
    value: int


def parse(line):
    match = PROCESS.match(line)
    if not match:
        if KNOWN_PROCESS.search(line) and any(marker in line for marker in (
                "setVolume to:", "MPLogVolume volume:", "Sending UIEvent type: 7;")):
            raise ValueError("expected a compact Watch log with millisecond timestamps")
        return None
    when, name, pid, message = match.groups()
    value = VALUE.search(message)
    if value:
        kind = "setter" if value[1] == "setVolume to:" else "model"
        units = int(value[2].replace(".", "")) * 1000
        require(units <= UNIT, "out-of-range native volume")
    elif "setVolume to:" in message or "MPLogVolume volume:" in message:
        raise ValueError("unreadable native value, expected six decimal places")
    else:
        dispatch = DISPATCH.search(message)
        if not dispatch:
            return None
        kind, units = "dispatch", int(dispatch[1])
    return Event(timestamp(when), CLIENTS[name], pid, kind, units)


def read_exports(streams):
    """Deduplicate overlapping exports. Preserve within-file dispatch multiplicity."""
    unique, raw = Counter(), Counter()
    for stream in streams:
        current = Counter()
        for line in stream:
            event = parse(line)
            if event is not None:
                raw[event.kind] += 1
                current[event] += 1
        for row, count in current.items():
            unique[row] = max(unique[row], count) if row.kind == "dispatch" else 1
    return dict(sorted(unique.items())), raw


def nearest(delta, step):
    quotient, remainder = divmod(abs(delta), step)
    if 2 * remainder > step or (2 * remainder == step and quotient % 2):
        quotient += 1
    signed = -quotient if delta < 0 else quotient
    return signed, delta - signed * step


def burst_changes(events):
    """Exploratory association. Measure the second minus first request only."""
    setters, dispatches = defaultdict(list), defaultdict(list)
    for row in events:
        key = row.client, row.pid
        if row.kind == "setter":
            setters[key].append(row)
        elif row.kind == "dispatch":
            dispatches[key].append((row.time, row.value))
    results = defaultdict(lambda: defaultdict(lambda: {"down": 0, "up": 0}))
    second = timedelta(seconds=1)
    for key, requests in setters.items():
        inputs = dispatches[key]
        for index, (first, following) in enumerate(zip(requests, requests[1:])):
            if index and first.time - requests[index - 1].time <= second:
                continue
            if not timedelta(0) < following.time - first.time <= second:
                continue
            if index + 2 < len(requests) and requests[index + 2].time == following.time:
                continue  # the next two different values share a timestamp
            if not 0 < min(first.value, following.value) < max(first.value, following.value) < UNIT:
                continue
            lower = bisect_left(inputs, (first.time - second,))
            upper = bisect_left(inputs, (first.time,))
            types = {subtype for _, subtype in inputs[lower:upper]}
            group = str(next(iter(types))) if len(types) == 1 else ("mixed" if types else "none")
            results[first.client][group]["up" if following.value > first.value else "down"] += 1
    return results


def increments(events, start=None, end=None, excluded=()):
    if start is not None and end is not None:
        require(start < end, "empty interval")
    totals = Counter()
    deltas = defaultdict(list)
    dates = set()
    collisions = Counter()
    previous = {}
    selected = [e for e in events if (start is None or e.time >= start)
                and (end is None or e.time < end) and e.time.date() not in excluded]
    changes_by_subtype = burst_changes(selected)
    setters = (e for e in selected if e.kind == "setter")
    for (when, client, pid), group in groupby(setters, key=lambda e: e[:3]):
        group = list(group)
        totals[client] += len(group)
        dates.add(when.date())
        key = client, pid
        if len(group) != 1:
            # Two different requests within one timestamp have no reliable order.
            previous.pop(key, None)
            collisions[client] += 1
            continue
        row = group[0]
        old = previous.get(key)
        previous[key] = row
        if (old and timedelta(0) < row.time - old.time <= timedelta(seconds=1)
                and 0 < min(row.value, old.value) < max(row.value, old.value) < UNIT):
            deltas[client].append(abs(row.value - old.value))
    clients = {}
    for client, count in totals.items():
        changes = deltas[client]
        fits = {}
        for label, step in STEPS.items():
            misses = [delta for delta in changes if abs(nearest(delta, step)[1]) > ROUNDING]
            fits[label] = {"step": scalar(step), "fits": len(changes) - len(misses),
                           "misses": len(misses), "exampleMissDeltas": [scalar(v) for v in sorted(set(misses))[:3]]}
        clients[client] = {"uniqueSetters": count, "pairs": len(changes), "ambiguousMilliseconds": collisions[client],
                           "exactGCD": scalar(reduce(gcd, changes)) if changes else None, "tests": fits,
                           "secondMinusFirstByPrecedingSubtype": changes_by_subtype[client]}
    return {"dates": len(dates), "uniqueSetters": sum(totals.values()), "clients": clients}


def overlaps(values, step):
    return [[left, right] for left, right in combinations(values, 2)
            if abs(nearest(values[left] - values[right], step)[1]) <= 2 * ROUNDING]


def compare(request, candidates, step=STEPS["timer"]):
    require(step > 2 * ROUNDING, "step too small for measurement tolerance")
    result = {"request": scalar(request), "step": scalar(step), "tolerance": scalar(ROUNDING),
              "overlappingGrids": overlaps(candidates, step), "scores": {}, "fits": []}
    if request in (0, UNIT):
        return {**result, "status": "boundary_unscored",
                "baselines": {name: scalar(v) for name, v in candidates.items()}}
    for name, baseline in candidates.items():
        delta = request - baseline
        count, residual = nearest(delta, step)
        fit = abs(residual) <= ROUNDING
        result["scores"][name] = {"baseline": scalar(baseline), "delta": scalar(delta),
                                  "nearestSteps": count, "residual": scalar(residual), "fit": fit}
        if fit:
            result["fits"].append(name)
    fits = result["fits"]
    result["zeroStepFits"] = [name for name in fits if result["scores"][name]["nearestSteps"] == 0]
    if not candidates:
        status = "no_candidates"
    elif not fits:
        status = "no_fit"
    elif len({candidates[name] for name in fits}) > 1:
        status = "ambiguous_baselines"
    elif len(fits) > 1:
        status = "same_level_multiple_sources"
    else:
        status = "single_fit"
    result["status"] = status
    return result


def named_levels(values):
    require(isinstance(values, dict) and len(values) <= 20, "use up to twenty named levels")
    require(all(LABEL.fullmatch(k) and not k.startswith("prior_") for k in values),
            "use simple, distinct candidate labels outside the reserved prior_ namespace")
    return {name: level(v) for name, v in values.items()}


def prior_levels(events, start, process, pid, seconds):
    """Only pre-window samples. Never use the same burst as its own baseline."""
    clients = {process, "timer" if process == "embedded" else "embedded"}
    prior = defaultdict(list)
    first = start - timedelta(seconds=seconds)
    for row in events:
        if (row.client in clients and row.kind != "dispatch" and first <= row.time < start
                and (row.client != process or row.pid == pid)):
            prior[f"prior_{row.client}_{row.kind}"].append(row)
    levels, ages, ambiguous = {}, {}, []
    for label, samples in prior.items():
        last = samples[-1]
        if len({e.pid for e in samples}) > 1 or (len(samples) > 1 and samples[-2].time == last.time):
            ambiguous.append(label)
            continue
        levels[label] = last.value
        ages[label] = round((start - last.time).total_seconds(), 3)
    return levels, ages, ambiguous


def handoff(events, trial):
    require(isinstance(trial, dict) and set(trial) <= {"name", "start", "end", "process", "pid",
                                                       "candidates", "historySeconds", "step"},
            "unexpected trial fields")
    require(isinstance(trial.get("name"), str) and LABEL.fullmatch(trial["name"]), "use a short trial name")
    start, end = timestamp(trial["start"]), timestamp(trial["end"])
    require(start < end, "empty trial")
    process = trial.get("process", "timer")
    require(process in CLIENTS.values(), "unknown Watch client")
    step = level(trial["step"]) if "step" in trial else STEPS.get(process, STEPS["timer"])
    require(step > 2 * ROUNDING, "step too small for measurement tolerance")
    seconds = trial.get("historySeconds", 3600)
    require(type(seconds) is int and 0 <= seconds <= 86400, "history must be 0 to 86400 seconds")
    candidates = named_levels(trial.get("candidates", {}))
    pid = str(trial["pid"]) if "pid" in trial else None
    require(pid is None or pid.isdecimal(), "invalid process ID")
    rows = [r for r in events if start <= r.time < end and r.client == process and (pid is None or r.pid == pid)]
    pids = {r.pid for r in rows}
    result = {"name": trial["name"], "process": process}
    if len(pids) > 1:
        return {**result, "status": "multiple_processes"}
    observed = Counter()
    setters = [r for r in rows if r.kind == "setter"]
    for row in rows:
        if row.kind == "dispatch":
            observed[str(row.value)] += events[row]
    result.update(dispatches=dict(observed), setters=len(setters))
    if not setters:
        return {**result, "status": "dispatch_without_setter" if observed else "no_dispatch_or_setter"}
    first = setters[0]
    if len(setters) > 1 and setters[1].time == first.time:
        return {**result, "status": "ambiguous_first_millisecond"}
    prior, ages, skipped = prior_levels(events, start, process, first.pid, seconds)
    if (len(setters) > 1 and (len(setters) == 2 or setters[1].time != setters[2].time)
            and setters[1].time - first.time <= timedelta(seconds=1)
            and 0 < min(first.value, setters[1].value) < max(first.value, setters[1].value) < UNIT):
        result["secondMinusFirst"] = scalar(setters[1].value - first.value)
    before, concurrent = Counter(), Counter()
    for row in rows:
        if row.kind == "dispatch" and row.time <= first.time:
            bucket = before if row.time < first.time else concurrent
            bucket[str(row.value)] += events[row]
    offset = round((first.time - start).total_seconds(), 3)
    result.update(firstAt=first.time.isoformat(timespec="milliseconds"),
                  priorAgeAtFirstSeconds={label: round(age + offset, 3) for label, age in ages.items()},
                  omittedAmbiguousHistory=skipped, dispatchesBeforeFirstMS=dict(before),
                  dispatchesSameMS=dict(concurrent))
    return {**result, **compare(first.value, {**prior, **candidates}, step)}


def preflight(card):
    """A pre-turn consistency check only. It cannot inspect or authorize an output."""
    require(isinstance(card, dict) and set(card) == {"levels", "order", "trial", "timer", "phone", "checks"},
            "incomplete preflight, stop")
    labels = {"lower", "equal", "higher"}
    levels = named_levels(card["levels"])
    order, index = card["order"], card["trial"]
    require(set(levels) == labels and isinstance(order, list) and len(order) == 3 and set(order) == labels
            and type(index) is int and 1 <= index <= 3, "declare three arms, order and trial 1 through 3")
    arm = order[index - 1]
    checks = card["checks"]
    require(isinstance(checks, dict) and set(checks) <= set(CHECKS), "unexpected check, stop")
    reasons = [key for key in CHECKS if checks.get(key) is not True]
    if not 0 < levels["lower"] < levels["equal"] < levels["higher"] < UNIT:
        reasons.append("interiorOrderedLevels")
    if overlaps(levels, STEPS["timer"]):
        reasons.append("overlappingGrids")
    timer, phone = level(card["timer"]), level(card["phone"])
    if timer != levels[arm] or phone != levels["equal"]:
        reasons.append("observedLevelsDiffer")
    return {"arm": arm, "status": "stop" if reasons else "checks_recorded",
            "reasons": reasons, "candidates": {"timer": scalar(timer), "phone": scalar(phone)}}


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate label or field")
    return result


def load(path):
    return json.loads(path.read_text(), parse_float=Decimal, object_pairs_hook=unique_keys)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    stats = commands.add_parser("increments", help="score adjacent setter pairs from logs or stdin")
    stats.add_argument("--start", type=timestamp)
    stats.add_argument("--end", type=timestamp)
    stats.add_argument("--exclude-date", type=date.fromisoformat, action="append", default=[])
    batch = commands.add_parser("handoffs", help="score predeclared windows from logs or stdin")
    batch.add_argument("plan", type=Path)
    for command in (stats, batch):
        command.add_argument("logs", type=Path, nargs="*")
    direct = commands.add_parser("compare", help="score a single recorded request")
    direct.add_argument("request")
    direct.add_argument("candidates", nargs="+", help="label=level")
    direct.add_argument("--step", default="0.000375")
    commands.add_parser("preflight", help="check a supervised trial card").add_argument("card", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "preflight":
            result = preflight(load(args.card))
        elif args.action == "compare":
            pairs = [item.split("=", 1) for item in args.candidates]
            require(all(len(pair) == 2 for pair in pairs), "expected label=level")
            result = compare(level(args.request), named_levels(unique_keys(pairs)), level(args.step))
        else:
            def exports():
                for path in args.logs:
                    with path.open() as stream:
                        yield stream
            events, raw = read_exports(exports() if args.logs else [sys.stdin])
            require(events, "no matching events, check format, process and time range")
            result = {"exports": len(args.logs) or 1, "rawSetterRows": raw["setter"],
                      "uniqueSetterRows": sum(e.kind == "setter" for e in events)}
            if args.action == "increments":
                result["interval"] = increments(events, args.start, args.end, args.exclude_date)
            else:
                plan = load(args.plan)
                require(isinstance(plan, list) and plan, "expected a nonempty list of trial windows")
                result["trials"] = [handoff(events, trial) for trial in plan]
                require(len({t["name"] for t in result["trials"]}) == len(plan), "duplicate trial name")
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as error:
        parser.error(str(error) if type(error) is ValueError else "invalid input or unreadable local file")
    print(json.dumps(result, indent=2))
    if result.get("status") == "stop":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
