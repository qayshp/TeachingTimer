# SPDX-License-Identifier: MPL-2.0
"""Exercise recovery from tiny local histories, including on shallow CI checkouts."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


archive = load(TOOLS / "experiment-archive/restore.py")


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        (self.root / "nested").mkdir()
        self.file = self.root / "nested/file"
        self.file.write_text("preserved")
        self.git("add", "nested")
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "fixture")
        self.snapshot = archive.Snapshot(self.git("rev-parse", "HEAD"),
                                         self.git("rev-parse", "HEAD:nested"), "nested")
        self.file.write_text("in progress")
        sources = patch.dict(archive.SOURCES, {"example": self.snapshot})
        sources.start()
        self.addCleanup(sources.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def test_isolated_exports_never_read_or_replace_worktree_edits(self):
        first = archive.restore(self.root, "example")
        (first / "file").write_text("local test")
        second = archive.restore(self.root, "example")
        self.assertNotEqual(first, second)
        self.assertEqual((first / "file").read_text(), "local test")
        self.assertEqual((second / "file").read_text(), "preserved")
        self.assertEqual(self.file.read_text(), "in progress")
        self.assertFalse((second / ".git").exists())

    def test_mismatched_tree_and_symlink_stop_before_writing(self):
        with self.assertRaisesRegex(ValueError, "Unexpected tree"):
            archive.verify(self.root, self.snapshot._replace(tree="0" * 40))
        work = self.root / "work"
        self.assertFalse(work.exists())
        work.symlink_to(self.file.parent, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "local work"):
            archive.restore(self.root, "example")
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_diagnostics_refuses_an_unrecognized_source(self):
        config = self.root / "Configurations/TestFlight.xcconfig"
        config.parent.mkdir()
        config.write_text("a different version")
        with self.assertRaisesRegex(ValueError, "Unexpected diagnostic identity"):
            archive.separate_diagnostics(self.root)
        self.assertEqual(config.read_text(), "a different version")

    def test_diagnostic_identity_changes_only_the_three_inputs(self):
        for path, ids, labels in (
            ("Configurations/TestFlight.xcconfig", 2, 1),
            ("TeachingTimer.xcodeproj/project.pbxproj", 6, 4),
            ("TeachingTimer/CompanionInfo.plist", 1, 0),
        ):
            file = self.root / path
            file.parent.mkdir()
            file.write_text(("net.qays.TeachingTimer " * ids) + "Teaching Timer Beta " * labels)
        archive.separate_diagnostics(self.root)
        config = (self.root / "Configurations/TestFlight.xcconfig").read_text()
        self.assertEqual(config, "org.example.TimerDiagnostics " * 2 + "Timer Diagnostics Test ")
        self.assertEqual((self.root / "TeachingTimer/CompanionInfo.plist").read_text(),
                         "org.example.TimerDiagnostics ")
        self.assertEqual(self.file.read_text(), "in progress")


class ArchivePinTests(unittest.TestCase):
    def test_builds_are_unsigned_and_ignore_the_parent_checkout(self):
        folder = Path("/example/work/experiment")
        for name, expected in (("control-a", "f06755f3b2f9"), ("isolated-b", "8ef9379d8912"),
                               ("diagnostics", "f44805183407-identity")):
            with self.subTest(name=name):
                options = archive.build_settings(folder, name)
                self.assertIn("CODE_SIGNING_ALLOWED=NO", options)
                self.assertIn("CODE_SIGNING_REQUIRED=NO", options)
                self.assertIn("GIT_CEILING_DIRECTORIES=/example/work", options)
                self.assertIn(f"SOURCE_REVISION={expected}", options)
                self.assertNotIn("-allowProvisioningUpdates", options)
        self.assertNotEqual(archive.IDENTITIES["control-a"][0], archive.IDENTITIES["isolated-b"][0])

    def test_callback_matrix_uses_the_main_history_pin(self):
        matrix = load(TOOLS / "native-volume-probe/callback_matrix.py")
        self.assertEqual(archive.SOURCES["isolation"].commit, matrix.ARCHIVE)
