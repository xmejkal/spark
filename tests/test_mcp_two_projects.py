#!/usr/bin/env python3
"""One server over stdio serves every listed project, each named in its call. The test
talks to the started server only, so it holds before and after the server's own code changes.
"""
import json
import shutil
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import test_mcp_server as mcp  # noqa: E402  (its stdio client, its scratch store and its golden project)
from platform_base.core.project_lock import ProjectWriteLock  # noqa: E402

NEEDS = [{"id": "soil", "does": "sense", "what": "soil-moisture"}]


@mcp.needs_mcp_venv
class TwoProjectsOnOneServerTest(mcp.ScratchStore):
    #: The module that starts the server.
    START = "spark_mcp"

    def setUp(self):
        super().setUp()
        home = Path(self.store.name).resolve()
        self.folders = {name: home / name for name in ("first", "second")}
        for folder in self.folders.values():
            shutil.copytree(mcp.GOLDEN, folder)
        (home / "projects.json").write_text(json.dumps({name: str(folder) for name, folder in self.folders.items()}), encoding="utf-8")
        self.client = mcp.Client(self.store.name, self.START)
        self.addCleanup(self.client.close)
        self.client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        self.client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(self, tool, **given):
        return self.client.request("tools/call", {"name": tool, "arguments": given})["result"]

    def test_the_list_names_both_and_each_name_reads_its_own_project(self):
        listed = self.call("list-projects")["structuredContent"]["data"]["projects"]
        self.assertEqual([row["name"] for row in listed], ["first", "second"])
        self.assertFalse(self.call("needs-set", project_and_items=["second", NEEDS])["isError"])
        read = {name: self.call("needs", project=name)["structuredContent"]["data"] for name in self.folders}
        self.assertIn("soil", json.dumps(read["second"]))
        self.assertNotIn("soil", json.dumps(read["first"]))

    def test_a_write_changes_the_named_project_alone(self):
        before = {name: mcp.tree_of(folder) for name, folder in self.folders.items()}
        self.assertFalse(self.call("needs-set", project_and_items=["second", NEEDS])["isError"])
        self.assertEqual(mcp.tree_of(self.folders["first"]), before["first"])
        self.assertNotEqual(mcp.tree_of(self.folders["second"]), before["second"])

    def test_a_call_that_names_no_project_or_an_unknown_one_runs_on_none_and_says_the_names(self):
        for given in ({}, {"project": "third"}):
            with self.subTest(given=given):
                result = self.call("show-flow", **given)
                self.assertTrue(result["isError"])
                self.assertIn("first, second", result["structuredContent"]["unchecked"][0]["fix"])

    def test_a_write_in_one_project_does_not_hold_the_other(self):
        """Stdio takes no write lock today, only `--web` does. The test is for the server that takes one: a lock for all projects fails here."""
        done, taken = threading.Event(), threading.Event()

        def hold():
            lock = ProjectWriteLock(self.folders["first"])
            lock.take()
            taken.set()
            done.wait(30)
            lock.release()
        holder = threading.Thread(target=hold)
        holder.start()
        self.addCleanup(holder.join)
        self.addCleanup(done.set)
        self.assertTrue(taken.wait(5))
        self.assertEqual(self.call("needs-set", project_and_items=["second", NEEDS])["structuredContent"]["status"], "ok")


if __name__ == "__main__":
    unittest.main()
