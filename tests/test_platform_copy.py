"""The files copied from platform-base are what `tools/platform_copy.py` wrote: a hand edit is refused."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import platform_copy  # noqa: E402

CHANGE_IT = "a copy from platform-base: change it there, then run python3 tools/platform_copy.py --commit <new commit>"


#: A mutation changes a copy's bytes on purpose, so under `tools/mutate.py` the hashes would catch every one and hide a test's gap.
not_mutating = unittest.skipIf(os.environ.get("SPARK_MUTATION"), "a mutation run changes the copies")


class TheCopyTest(unittest.TestCase):
    @not_mutating
    def test_every_copied_file_is_what_the_tool_wrote(self):
        self.assertEqual(platform_copy.mismatches(), [], CHANGE_IT)

    @not_mutating
    def test_a_changed_byte_a_missing_file_and_a_new_file_in_the_library_are_refused(self):
        root = Path(tempfile.mkdtemp())
        for name in (platform_copy.MANIFEST, *platform_copy.manifest_of(ROOT)["files"]):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)
        self.assertEqual(platform_copy.mismatches(root), [])
        (root / "scripts/platform_base/core/codes.py").write_bytes((root / "scripts/platform_base/core/codes.py").read_bytes() + b" ")
        (root / "scripts/platform_base/server/token_store.py").unlink()
        (root / "scripts/platform_base/server/extra.py").write_text("")
        self.assertEqual(platform_copy.mismatches(root),
                         ["scripts/platform_base/core/codes.py", "scripts/platform_base/server/token_store.py", "scripts/platform_base/server/extra.py"])

    def test_the_copy_is_the_platforms_file_writes_the_hash_and_a_second_run_changes_nothing(self):
        source, root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        (source / "platform_base" / "core").mkdir(parents=True)
        (source / "platform_base" / "core" / "a.py").write_text("from platform_base.core import codes\n")
        for arguments in (["init", "-q"], ["add", "."], ["commit", "-qm", "a"]):
            subprocess.run(git + arguments, check=True, capture_output=True)
        commit = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        (root / "tools").mkdir()
        (root / platform_copy.MANIFEST).write_text(json.dumps({
            "commit": "none",
            "folders": {"scripts/platform_base/core": "platform_base/core"}, "files": {"scripts/platform_base/core/a.py": ""}}))
        self.assertEqual(platform_copy.copy(source, root, "HEAD"), ["scripts/platform_base/core/a.py"])
        self.assertEqual(platform_copy.manifest_of(root)["commit"], commit)
        self.assertEqual((root / "scripts/platform_base/core/a.py").read_text(), "from platform_base.core import codes\n")
        self.assertEqual(platform_copy.mismatches(root), [])
        before = (root / platform_copy.MANIFEST).read_bytes()
        self.assertEqual(platform_copy.copy(source, root), [])
        self.assertEqual((root / platform_copy.MANIFEST).read_bytes(), before)

    def test_a_held_file_stays_at_its_own_commit_and_the_others_follow_the_manifests(self):
        source, root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        commits = []
        for age in ("old", "new"):
            for name in ("a.ts", "b.ts"):
                (source / name).write_text(age + "\n")
            for arguments in (["init", "-q"], ["add", "."], ["commit", "-qm", age]):
                subprocess.run(git + arguments, check=True, capture_output=True)
            commits.append(subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip())
        (root / "tools").mkdir()
        (root / platform_copy.MANIFEST).write_text(json.dumps({
            "commit": "none", "held": {"screens/a.ts": commits[0]}, "folders": {"screens": "."},
            "files": {"screens/a.ts": "", "screens/b.ts": ""}}))
        platform_copy.copy(source, root, "HEAD")
        self.assertEqual([(root / "screens" / name).read_text() for name in ("a.ts", "b.ts")], ["old\n", "new\n"])
        self.assertEqual(platform_copy.manifest_of(root)["held"], {"screens/a.ts": commits[0]})
        self.assertEqual(platform_copy.mismatches(root), [])


if __name__ == "__main__":
    unittest.main()
