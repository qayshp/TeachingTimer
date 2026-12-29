#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Check preserved sources or unpack one into a fresh ignored directory."""
import argparse
from pathlib import Path
import plistlib
import subprocess
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]


class Snapshot(NamedTuple):
    commit: str
    tree: str
    folder: str = ""


# The two drafts use the original PR trees but have independent archive commits.
# Review or continue implementation on the actual PR branch.
SOURCES = {
    "early": Snapshot("cd4b8bc6f044db84728d7bf357f8ed497234e21a",
                      "ffb689a868b4056564731f8eeab19522dbd0d3d6", "tools/historical-experiments"),
    "isolation": Snapshot("2e38da3d411317557970bdb666c9f1ace7a96a08",
                          "34ee6054b1d4fcad2c1ac77a4aeaea59024b72df"),
    "countdown": Snapshot("2c208dfabea44335164a9f6a1d77d4280eb4cd9c",
                          "37f647d5d04c476cda9d4e6092f72d92c79c87fa"),
    "control-a": Snapshot("f06755f3b2f9ea1c3df8645fa36114b0d87b4dfa",
                          "4a978309c7727356c883894944c571139b23f470"),
    "isolated-b": Snapshot("8ef9379d8912359648d470305e0d0939e9295a1e",
                           "e46d348c55cd3a655ec987638c249114b907e8c1"),
    "diagnostics": Snapshot("f448051834074caec574f5f23e43babf11f189e3",
                            "0b549e7c3884b4661a52d39052a04bae4faeccff"),
}


def git(root, *args, **kwargs):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, check=True, **kwargs)


def verify(root, source):
    git(root, "merge-base", "--is-ancestor", source.commit, "HEAD")
    tree = git(root, "rev-parse", "--verify", f"{source.commit}:{source.folder}",
               capture_output=True, text=True).stdout.strip()
    if tree != source.tree:
        raise ValueError(f"Unexpected tree for {source.commit}")


def separate_diagnostics(folder):
    # Reproduce only the three local identity edits, with a placeholder namespace.
    for name, ids, labels in (
        ("Configurations/TestFlight.xcconfig", 2, 1),
        ("TeachingTimer.xcodeproj/project.pbxproj", 6, 4),
        ("TeachingTimer/CompanionInfo.plist", 1, 0),
    ):
        path = folder / name
        source = path.read_bytes()
        if (source.count(b"net.qays.TeachingTimer"), source.count(b"Teaching Timer Beta")) != (ids, labels):
            raise ValueError(f"Unexpected diagnostic identity in {name}")
        renamed = source.replace(b"net.qays.TeachingTimer", b"org.example.TimerDiagnostics")
        path.write_bytes(renamed.replace(b"Teaching Timer Beta", b"Timer Diagnostics Test"))


IDENTITIES = {
    "control-a": ("org.example.ControlA", "Timer Control A"),
    "isolated-b": ("org.example.IsolatedB", "Timer Isolated B"),
    "diagnostics": ("org.example.TimerDiagnostics", "Timer Diagnostics Test"),
}


def build_revision(name):
    revision = SOURCES[name].commit[:12]
    return revision + "-identity" if name == "diagnostics" else revision


def build_settings(folder, name):
    identifier, label = IDENTITIES[name]
    if name == "diagnostics":
        options = ["-scheme", "TeachingTimerTestFlight", "-configuration", "TestFlight",
                   "-destination", "generic/platform=iOS"]
    else:
        options = ["-scheme", "TeachingTimer", "-configuration", "Release",
                   "-destination", "generic/platform=watchOS",
                   "-xcconfig", str(Path(__file__).resolve().with_name("VolumeAB.xcconfig")),
                   f"LOCAL_VOLUME_BUNDLE_ROOT={identifier}", f"LOCAL_VOLUME_DISPLAY_NAME={label}"]
    # The historical metadata phase consults git from SRCROOT. Stop discovery
    # before it reaches the enclosing checkout, even if that checkout is dirty.
    return [*options, "-derivedDataPath", str(folder / "Derived"),
            f"GIT_CEILING_DIRECTORIES={folder.parent}", f"SOURCE_REVISION={build_revision(name)}",
            "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO", "CODE_SIGN_IDENTITY=", "DEVELOPMENT_TEAM="]


def build_unsigned(folder, name):
    settings = build_settings(folder, name)
    with (folder / "build.log").open("x") as log:
        subprocess.run(["xcodebuild", "-project", "TeachingTimer.xcodeproj", *settings, "build"],
                       cwd=folder, stdout=log, stderr=subprocess.STDOUT, check=True)
    products = folder / "Derived/Build/Products"
    identifier, label = IDENTITIES[name]

    def check(file, **expected):
        actual = plistlib.loads(file.read_bytes())
        for key, value in expected.items():
            if actual.get(key) != value:
                raise ValueError(f"Unexpected {key} in {file}")

    if name == "diagnostics":
        phone = products / "TestFlight-iphoneos/TeachingTimerDistribution.app"
        check(phone / "Info.plist", CFBundleIdentifier=identifier, CFBundleDisplayName=label)
        watch = phone / "Watch/TeachingTimer.app"
        check(watch / "Info.plist", WKCompanionAppBundleIdentifier=identifier)
        identifier += ".watchkitapp"
    else:
        watch = products / "Release-watchos/TeachingTimer.app"
        check(watch / "Info.plist", WKWatchOnly=True)
    check(watch / "Info.plist", CFBundleIdentifier=identifier, CFBundleDisplayName=label)
    check(watch / "BuildInfo.plist", revision=build_revision(name))
    check(watch / "PlugIns/TeachingTimerComplications.appex/Info.plist",
          CFBundleIdentifier=identifier + ".complications", CFBundleDisplayName=label)


def restore(root, name):
    source = SOURCES[name]
    verify(root, source)
    work = root / "work"
    if work.is_symlink():
        raise ValueError("Expected a local work directory")
    work.mkdir(mode=0o700, exist_ok=True)
    # A tree ID selects tracked content only. Never copy from a working checkout.
    with tempfile.TemporaryFile(dir=work) as archive:
        git(root, "archive", "--format=tar", source.tree, stdout=archive)
        archive.seek(0)
        output = Path(tempfile.mkdtemp(prefix=f"experiment-{name}-", dir=work))
        subprocess.run(["tar", "-xf", "-"], cwd=output, stdin=archive, check=True)
    if name == "diagnostics":
        separate_diagnostics(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", choices=SOURCES, nargs="?", help="omit to check all pins without writing")
    parser.add_argument("--build", action="store_true", help="also compile an unsigned historical identity comparison")
    args = parser.parse_args()
    if args.build and args.snapshot not in IDENTITIES:
        parser.error("--build requires control-a, isolated-b or diagnostics")
    try:
        if args.snapshot:
            folder = restore(ROOT, args.snapshot)
            print(folder, flush=True)
            if args.build:
                build_unsigned(folder, args.snapshot)
        else:
            for name, source in SOURCES.items():
                verify(ROOT, source)
                print(name, source.commit, source.tree)
    except subprocess.CalledProcessError as error:
        if error.cmd[0] == "xcodebuild":
            parser.exit(1, "Unsigned build failed. Inspect build.log in the exported folder.\n")
        parser.exit(1, f"{error}\nUse a full main history and check that git and tar are available.\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
