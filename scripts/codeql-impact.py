# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Route complete Swift CodeQL scans without skipping unknown build inputs."""
import argparse
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
CODEQL_FILES = {
    "scripts/codeql-impact.py", "scripts/change-impact.py",
    ".github/workflows/codeql.yml", ".github/workflows/codeql.yaml",
    ".github/codeql-config.yml", ".github/codeql-config.yaml",
}
CODEQL_PREFIXES = (".github/codeql/",)
DEPENDENCY_FILES = {
    "Package.swift", "Package.resolved", "Cartfile", "Cartfile.resolved",
    "Cartfile.lock", "Podfile", "Podfile.lock",
}


def result(scan, reason):
    return {"swift_changed": scan, "reason": reason}


def classify_paths(paths):
    """Keep production coverage intact; only recognized non-app changes skip Swift."""
    paths = [path.replace("\\", "/") for path in paths if path]
    if not paths:
        return result(False, "empty-diff")
    # A malformed or mis-cased input is not evidence that app inputs are unchanged.
    for path in paths:
        if (path.startswith("/") or any(part in {".", ".."} for part in path.split("/"))
                or any(character in path for character in "\r\n\0")):
            return result(True, "unknown-inputs")
        if (path.lower() in {item.lower() for item in CODEQL_FILES}
                or path.lower().startswith(tuple(item.lower() for item in CODEQL_PREFIXES))):
            return result(True, "codeql-inputs")
        if Path(path).name.lower() in {item.lower() for item in DEPENDENCY_FILES}:
            return result(True, "dependency-inputs")
    try:
        spec = importlib.util.spec_from_file_location("change_impact", ROOT / "scripts/change-impact.py")
        classifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(classifier)
        for prefix in classifier.APP_PREFIXES:
            if any(path.lower().startswith(prefix.lower()) and not path.startswith(prefix)
                   for path in paths):
                return result(True, "unknown-inputs")
        if any(path.lower() in {item.lower() for item in classifier.APP_FILES}
               and path not in classifier.APP_FILES for path in paths):
            return result(True, "unknown-inputs")
        values = classifier.classify_paths(paths)
    except (OSError, ImportError, SyntaxError, AttributeError, TypeError, ValueError):
        return result(True, "classifier-unavailable")
    if values["unknown_changed"]:
        return result(True, "unknown-inputs")
    if values["app_changed"]:
        return result(True, "production-inputs")
    return result(False, "no-production-inputs")


def changed_paths(base, head):
    """Resolve commits first and retain deleted/renamed paths using a NUL-safe diff."""
    commits = []
    for ref in (base, head):
        commits.append(subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
            cwd=ROOT, text=True, stderr=subprocess.PIPE, timeout=30,
        ).strip())
    output = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", *commits, "--"],
        cwd=ROOT, text=True, stderr=subprocess.PIPE, timeout=30,
    )
    return [path for path in output.split("\0") if path]


def classify_range(base, head):
    if not base or not head:
        return result(True, "missing-range")
    try:
        return classify_paths(changed_paths(base, head))
    except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
        # Unavailable history must trigger a scan, never an apparently clean diff.
        return result(True, "diff-unavailable")


def actions_api(path, **fields):
    arguments = ["gh", "api", "--method", "GET", path]
    for name, value in fields.items():
        arguments.extend(["-f", f"{name}={value}"])
    return json.loads(subprocess.check_output(arguments, text=True, stderr=subprocess.PIPE, timeout=15))


def classify_weekly_retry(repository, head, ref, now=None):
    """Skip only a redundant recovery scan with recent same-source proof."""
    if (ref != "refs/heads/main" or not re.fullmatch(r"[\w.-]+/[\w.-]+", repository)
            or not re.fullmatch(r"[0-9a-f]{40}", head)):
        return result(True, "weekly-retry-evidence-unavailable")
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=48)
    try:
        runs = actions_api(
            f"repos/{repository}/actions/workflows/codeql.yml/runs",
            event="schedule", status="success", branch="main", head_sha=head,
            created=f">={cutoff.isoformat()}", per_page=5,
        )["workflow_runs"]
        for run in runs[:5]:
            if (run["head_sha"] != head or run["head_branch"] != "main"
                    or run["head_repository"]["full_name"] != repository
                    or run["path"] != ".github/workflows/codeql.yml" or run["event"] != "schedule"
                    or run["status"] != "completed" or run["conclusion"] != "success"):
                continue
            run_id, attempt = run["id"], run["run_attempt"]
            if type(run_id) is not int or type(attempt) is not int or min(run_id, attempt) < 1:
                continue
            # Pin the attempt so a rerun cannot swap the inspected jobs underneath us.
            jobs = actions_api(f"repos/{repository}/actions/runs/{run_id}/attempts/{attempt}/jobs")["jobs"]
            for job in jobs:
                if (job["name"] != "Analyze swift" or job["status"] != "completed"
                        or job["conclusion"] != "success" or not any(
                            step["name"] == "Analyze and upload" and step["status"] == "completed"
                            and step["conclusion"] == "success" for step in job["steps"])):
                    continue
                completed = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
                if cutoff <= completed <= now:
                    return result(False, "weekly-swift-already-passed")
    except (AttributeError, KeyError, OSError, subprocess.SubprocessError, TypeError, ValueError):
        return result(True, "weekly-retry-evidence-unavailable")
    return result(True, "weekly-retry-needed")


def format_outputs(values):
    scan = "true" if values["swift_changed"] else "false"
    return f"swift_changed={scan}\nreason={values['reason']}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="base commit for git diff")
    parser.add_argument("--head", help="head commit for git diff")
    parser.add_argument("--all", action="store_true", help="force a complete Swift scan")
    parser.add_argument("--weekly-retry", action="store_true", help="check recent scheduled Swift coverage")
    parser.add_argument("--paths", nargs="*", help="classify explicit paths instead of a git range")
    parser.add_argument("--output", help="append GitHub Actions output variables to this file")
    args = parser.parse_args()
    if args.all:
        values = result(True, "forced-full")
    elif args.weekly_retry:
        values = classify_weekly_retry(os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_SHA", ""),
                                       os.getenv("GITHUB_REF", ""))
    elif args.paths is not None:
        values = classify_paths(args.paths)
    else:
        values = classify_range(args.base, args.head)
    output = format_outputs(values)
    if args.output:
        with open(args.output, "a", encoding="utf-8") as destination:
            destination.write(output)
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
