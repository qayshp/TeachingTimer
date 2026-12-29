# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Classify a commit range for lightweight checks, app verification and release."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
APP_PREFIXES = (
    "TeachingTimer/",
    "TeachingTimerComplications/",
    "PhoneSupport/",
    "TeachingTimer.xcodeproj/",
    "Configurations/",
)
# These inputs live outside the app folder but are embedded in its bundle or run
# by an Xcode build phase. Treating them as documentation/tooling would ship stale
# in-app Privacy/About content or revision metadata.
APP_FILES = {"Package.swift", "Package.resolved", "LICENSE", "docs/PRIVACY.md",
             "scripts/build-metadata.sh"}
APP_SUFFIXES = {".xcconfig", ".entitlements", ".xcprivacy"}
DOC_PREFIXES = ("docs/", ".github/ISSUE_TEMPLATE/")
DOC_FILES = {"README", "README.md", "CHANGELOG.md", "SUPPORT.md", "LICENSE", "LICENSE.txt"}
TOOL_PREFIXES = (".github/", "scripts/", "Tests/", "tools/")
TOOL_FILES = {"AGENTS.md", "SECURITY.md", ".gitignore", ".gitattributes", ".editorconfig",
              "TestFlight/WhatToTest.en-US.txt"}
MAC_TOOL_FILES = {
    "scripts/prepare-ci-watch-runtime.py", "scripts/simulator-smoke.py", "scripts/check.sh", "scripts/check-archive.sh", "scripts/verify-build.py",
    "scripts/prepare-testflight.sh", "scripts/prepare-testflight.py",
    "scripts/inspect-artifact.py",
    "scripts/check-control-outline.sh",
    "scripts/reuse-watch-verification.py",
}
# The phone UI check reuses the verification job's Simulator app. Include
# the companion's shared Swift files as well as packaging and the runner.
COMPANION_INPUTS = {
    "TeachingTimer/AppIdentity.swift", "TeachingTimer/DiagnosticCompanion.swift",
    "TeachingTimer/DiagnosticRequest.swift", "TeachingTimer/DiagnosticReportFormat.swift",
    "TeachingTimer/SongMode.swift", "TeachingTimer/SongTiming.swift",
}
NATIVE_PROBE_PREFIXES = (
    "tools/crown-event-probe/", "tools/watch-local-volume-probe/",
    "tools/physical-media/", "tools/journal-writer-probe/",
    "tools/phone-audio-probe/", "tools/native-volume-probe/",
    "tools/timeline-clock-probe/", "tools/diagnostic-share-probe/",
    "tools/now-playing-progress-probe/", "tools/watch-audio-probe/",
)
NATIVE_TOOL_FILES = {
    "scripts/check-simulator-tools.sh", "scripts/check-screen-text.swift",
    "scripts/check-control-outline.sh", "scripts/check-control-outline.swift",
    "tools/simulator-regression/ControlOutline.swift", "tools/simulator-regression/HubInput.swift",
    "tools/simulator-regression/MediaPixels.swift", "tools/simulator-regression/ScreenText.swift",
}


def classify_paths(paths):
    """Classify repository-relative paths; unknown paths fail safely as app inputs."""
    result = {
        "app_changed": False,
        "docs_changed": False,
        "tooling_changed": False,
        "workflow_changed": False,
        "unknown_changed": False,
        "mac_verify": False,
        "companion_ui": False,
        "native_tools_verify": False,
    }
    for raw_path in paths:
        path = raw_path.strip().replace("\\", "/")
        if not path:
            continue
        name = Path(path).name
        root_config = "/" not in path and Path(path).suffix in APP_SUFFIXES
        if path.startswith(APP_PREFIXES) or path in APP_FILES or root_config:
            result["app_changed"] = True
            result["mac_verify"] = True
            if path.startswith(("PhoneSupport/", "TeachingTimer.xcodeproj/", "Configurations/")) or path in COMPANION_INPUTS:
                result["companion_ui"] = True
        elif (path.startswith(DOC_PREFIXES) or name in DOC_FILES
              or name.lower().endswith((".md", ".mdx"))):
            result["docs_changed"] = True
        elif path.startswith(TOOL_PREFIXES) or path in TOOL_FILES:
            result["tooling_changed"] = True
            if (path.startswith((".github/workflows/", ".github/actions/"))
                    or path == ".github/actionlint.yaml"):
                result["workflow_changed"] = True
            if path.startswith("tools/companion-checks/"):
                result["companion_ui"] = True
                result["mac_verify"] = True
            elif path in NATIVE_TOOL_FILES or path.startswith(NATIVE_PROBE_PREFIXES):
                result["native_tools_verify"] = True
            elif (path in MAC_TOOL_FILES or path.startswith("tools/watch-face-checks/")
                    or (path.startswith(("Tests/", "scripts/", "tools/"))
                        and path.endswith(".swift"))):
                result["mac_verify"] = True
        else:
            # A new or unrecognized build input must not silently bypass release checks.
            result["unknown_changed"] = True
            result["companion_ui"] = True
            result["app_changed"] = True
            result["mac_verify"] = True
    # The full job already runs the native-tool stages.
    result["native_tools_verify"] = result["native_tools_verify"] and not result["mac_verify"]
    result["publish"] = result["app_changed"] or result["unknown_changed"]
    # Watch checks own full Mac verification for native tooling changes. The
    # release workflow requires exact-source evidence only for a candidate app.
    # Main pushes reuse Watch checks; manual rehearsals retain a fresh full pass.
    result["release_verify"] = result["mac_verify"] and result["publish"]
    return result


def changed_paths(base, head):
    output = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"],
        cwd=ROOT, timeout=30,
    )
    return [os.fsdecode(path) for path in output.split(b'\0') if path]


def write_outputs(values, destination):
    with open(destination, "a", encoding="utf-8") as output:
        for name, value in values.items():
            output.write(f"{name}={'true' if value else 'false'}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="base commit for git diff")
    parser.add_argument("--head", help="head commit for git diff")
    parser.add_argument("--all", action="store_true", help="force the full app verification/release path")
    parser.add_argument("--output", help="append GitHub Actions output variables to this file")
    parser.add_argument("--paths", nargs="*", help="classify explicit paths instead of a git range")
    args = parser.parse_args()
    if args.all:
        values = {"app_changed": True, "docs_changed": False, "tooling_changed": True,
                  "workflow_changed": True, "companion_ui": True,
                  "unknown_changed": False, "mac_verify": True, "native_tools_verify": False,
                  "publish": True, "release_verify": True}
    elif args.paths is not None:
        values = classify_paths(args.paths)
    else:
        if not args.base or not args.head:
            parser.error("provide --all, --paths, or both --base and --head")
        try:
            paths = changed_paths(args.base, args.head)
        except (OSError, subprocess.SubprocessError) as error:
            # Verification can request all checks. A release caller must fail closed.
            print(f"Unable to read Git comparison: {error}", file=sys.stderr)
            sys.exit(65)
        values = classify_paths(paths)
    if args.output:
        write_outputs(values, args.output)
    else:
        for name, value in values.items():
            print(f"{name}={'true' if value else 'false'}")


if __name__ == "__main__":
    main()
