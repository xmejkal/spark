"""Which platform_base the MCP server runs on: the installed package when it stands at the manifest's commit, else spark's own public part.
No `mcp` package and no network: a made-up package in a temp folder."""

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
COMMIT = json.loads((ROOT / "tools" / "platform_copy.json").read_text())["commit"]
WHERE = "import spark_mcp, platform_base, spark; print(platform_base.__file__); print(spark.__file__)"


class TheServerPicksThePlatformTest(unittest.TestCase):
    def setUp(self):
        self.site = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.site, True)

    def installed(self, origin):
        """A made-up installed platform-base whose `direct_url.json` is `origin` (None: no such file, as from an index)."""
        info = self.site / "platform_base-0.2.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text("Metadata-Version: 2.1\nName: platform-base\nVersion: 0.2.0\n")
        if origin is not None:
            (info / "direct_url.json").write_text(json.dumps(origin))
        (self.site / "platform_base").mkdir()
        (self.site / "platform_base" / "__init__.py").write_text("")

    def folders(self, cwd=None):
        """The folders that `platform_base` and `spark` come from in a fresh process of the server's package, started in `cwd`."""
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "servers" / "mcp"), str(self.site)]))
        run = subprocess.run([sys.executable, "-S", "-c", WHERE], env=env, cwd=cwd, capture_output=True, text=True, timeout=60)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        return [Path(line).resolve().parent.parent for line in run.stdout.splitlines()]

    def test_the_package_at_the_manifest_s_commit_is_used(self):
        self.installed({"url": "file:///x", "vcs_info": {"vcs": "git", "commit_id": COMMIT}})
        self.assertEqual(self.folders(), [self.site.resolve(), ROOT / "scripts"])

    def test_with_no_package_the_public_part_is_used(self):
        self.assertEqual(self.folders(), [ROOT / "scripts"] * 2)

    def test_a_package_at_another_commit_or_of_unknown_origin_is_left_alone(self):
        for origin in ({"url": "file:///x", "vcs_info": {"vcs": "git", "commit_id": "0" * 40}}, {"url": "file:///x", "dir_info": {}}, None):
            with self.subTest(origin=origin):
                shutil.rmtree(self.site)
                self.site.mkdir()
                self.installed(origin)
                self.assertEqual(self.folders(), [ROOT / "scripts"] * 2)

    def test_a_platform_checkout_in_the_working_folder_is_never_the_package(self):
        self.installed({"url": "file:///x", "vcs_info": {"vcs": "git", "commit_id": COMMIT}})
        checkout = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, checkout, True)
        shutil.copytree(self.site / "platform_base", checkout / "platform_base")
        self.assertEqual(self.folders(cwd=checkout), [ROOT / "scripts"] * 2)

    def test_a_package_whose_files_are_gone_is_left_alone(self):
        self.installed({"url": "file:///x", "vcs_info": {"vcs": "git", "commit_id": COMMIT}})
        shutil.rmtree(self.site / "platform_base")
        self.assertEqual(self.folders(), [ROOT / "scripts"] * 2)


if __name__ == "__main__":
    unittest.main()
