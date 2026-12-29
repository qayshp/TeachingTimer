# SPDX-License-Identifier: MPL-2.0
"""Check the portable sample offline with no private files or Apple device operations."""
import hashlib
import importlib.util
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/volume-focus-reproducer"
SPEC = importlib.util.spec_from_file_location("focus_export", TOOL / "export.py")
pack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pack)
SWIFT = {"FocusedVolumeApp.swift", "CompanionVolumeControl.swift", "VolumeRefreshState.swift",
         "VolumeControlDiagnostics.swift"}
PROJECT = "FocusedVolume.xcodeproj/project.pbxproj"
EXPECTED = {"VolumeFocus/" + name for name in SWIFT | {PROJECT, "LICENSE", "README.md", "Info.plist"}}


class VolumeFocusReproducerTests(unittest.TestCase):
    def setUp(self):
        work = ROOT / "work/volume-focus-preserve"
        work.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = tempfile.TemporaryDirectory(dir=work)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.out = self.folder / "VolumeFocus.zip"

    def require_history(self):
        found = subprocess.run(["git", "--no-replace-objects", "cat-file", "-e", pack.REVISION], cwd=ROOT,
                               capture_output=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
        if found.returncode:
            self.skipTest("Historical build 76 source unavailable in this checkout")

    def test_reviewed_files_and_watch_target_without_history(self):
        manifest = (TOOL / "SHA256SUMS").read_bytes()
        self.assertEqual(hashlib.sha256(manifest).hexdigest(), pack.MANIFEST_SHA256)
        hashes = {name: digest for digest, name in (line.split("  ") for line in manifest.decode().splitlines())}
        self.assertEqual(set(hashes), EXPECTED)
        source = TOOL / "source"
        for name in ("FocusedVolumeApp.swift", "VolumeControlDiagnostics.swift", "Info.plist", PROJECT, "README.md"):
            path = TOOL / "REPRODUCE.md" if name == "README.md" else source / Path(name).name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), hashes["VolumeFocus/" + name])
        project = plistlib.loads((source / "project.pbxproj").read_bytes())
        objects = project["objects"]
        target_id, = objects[project["rootObject"]]["targets"]
        target = objects[target_id]
        self.assertEqual(target["name"], "FocusedVolume")
        phase_id, = target["buildPhases"]
        phase = objects[phase_id]
        self.assertEqual(phase["isa"], "PBXSourcesBuildPhase")
        self.assertCountEqual([objects[objects[f]["fileRef"]]["path"] for f in phase["files"]], SWIFT)
        config_id, = objects[target["buildConfigurationList"]]["buildConfigurations"]
        settings = objects[config_id]["buildSettings"]
        self.assertEqual(settings["PRODUCT_BUNDLE_IDENTIFIER"], "com.example.FocusedVolume")
        self.assertEqual(settings["SDKROOT"], "watchos")
        self.assertNotIn("DEVELOPMENT_TEAM", settings)
        self.assertTrue(plistlib.loads((source / settings["INFOPLIST_FILE"]).read_bytes())["WKWatchOnly"])

    def test_deterministic_archive_with_exact_reviewed_payload(self):
        self.require_history()
        (self.folder / "private.log").write_text("not part of the sample")
        digest = pack.export(self.out)
        self.assertEqual(digest, "15e5e9a8dbce0d5fffb80abe4c94a930f5482622203f7187413ee12309359acc")
        self.assertEqual(pack.export(self.folder / "second.zip"), digest)
        with zipfile.ZipFile(self.out) as archive:
            self.assertEqual(archive.namelist(), sorted(EXPECTED))
            self.assertEqual(archive.comment, b"")
            for member in archive.infolist():
                self.assertFalse(member.extra or member.comment)
                self.assertEqual(member.external_attr >> 16, 0o100644)
            manifest = "".join(f"{hashlib.sha256(archive.read(n)).hexdigest()}  {n}\n" for n in sorted(EXPECTED))
            self.assertEqual(manifest.encode(), (TOOL / "SHA256SUMS").read_bytes())

    def test_missing_history_produces_no_output(self):
        with patch.object(pack, "REVISION", "0" * 40), self.assertRaisesRegex(ValueError, "history"):
            pack.export(self.out)
        self.assertFalse(self.out.exists())

    def test_source_allowlist_and_unreviewed_changes(self):
        self.require_history()
        copy = self.folder / "fixture"
        (copy / "source").mkdir(parents=True)
        for name in ("REPRODUCE.md", "SHA256SUMS", "source/FocusedVolumeApp.swift",
                     "source/VolumeControlDiagnostics.swift", "source/project.pbxproj", "source/Info.plist"):
            shutil.copyfile(TOOL / name, copy / name)
        (copy / "source/private.log").write_text("unrelated")
        with patch.object(pack, "HERE", copy):
            self.assertEqual(set(pack.archive_files()), EXPECTED)
            for file in ("REPRODUCE.md", "source/FocusedVolumeApp.swift", "SHA256SUMS"):
                (copy / file).write_text("unreviewed")
                with self.subTest(file=file), self.assertRaisesRegex(ValueError, "reviewed"):
                    pack.export(self.out)
                self.assertFalse(self.out.exists())
                shutil.copyfile(TOOL / file, copy / file)

    def test_confine_output_and_preserve_existing_files(self):
        alias = self.folder / "alias"
        alias.symlink_to(self.folder, target_is_directory=True)
        for invalid in (ROOT / "outside.zip", alias / "new.zip", self.folder / "wrong.txt"):
            with self.subTest(path=invalid), self.assertRaisesRegex(ValueError, "work/"):
                pack.export(invalid)
        self.out.write_bytes(b"preserve")
        with patch.object(pack, "archive_files", return_value={}), self.assertRaises(FileExistsError):
            pack.export(self.out)
        self.assertEqual(self.out.read_bytes(), b"preserve")

    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift for the isolated state checks")
    def test_extracted_focus_and_supersession_state(self):
        self.require_history()
        pack.export(self.out)
        with zipfile.ZipFile(self.out) as archive:
            for name in ("VolumeRefreshState.swift", "VolumeControlDiagnostics.swift"):
                (self.folder / name).write_bytes(archive.read("VolumeFocus/" + name))
        checks = self.folder / "Check.swift"
        checks.write_text("""@main struct Check {
    @MainActor static func main() {
        var state = VolumeFocusState()
        precondition(state.update(wantsFocus: true, generation: 1)?.settlingSeconds == 0)
        precondition(state.update(wantsFocus: true, generation: 1) == nil)
        precondition(state.update(wantsFocus: true, generation: 2)?.settlingSeconds == 0.25)
        precondition(state.update(wantsFocus: false, generation: 2)?.settlingSeconds == 0)
        precondition(state.update(wantsFocus: true, generation: 2)?.settlingSeconds == 0)
        let diagnostics = VolumeControlDiagnostics(record: { _, _ in })
        let delayed = diagnostics.requested(true, source: "refocus", settlingSeconds: 0.25)
        let away = diagnostics.requested(false, source: "update")
        precondition(!diagnostics.canInvoke(delayed) && diagnostics.canInvoke(away))
        diagnostics.removed()
        precondition(!diagnostics.canInvoke(away))
    }
}
""")
        subprocess.run(["swiftc", "-swift-version", "5", "-warnings-as-errors", "-parse-as-library",
                        "-module-cache-path", "cache", "Check.swift", "VolumeRefreshState.swift",
                        "VolumeControlDiagnostics.swift", "-o", "check"], cwd=self.folder, timeout=90, check=True,
                       env={**os.environ, "TMPDIR": str(self.folder)})
        subprocess.run([self.folder / "check"], timeout=10, check=True)
