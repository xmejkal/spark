"""
`kept_document.read` (P2037 #2894 PR 2a): the one reader of a kept file, for the stored picture and the stored model.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_board_records
"""

import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.records import kept_document, store  # noqa: E402


class TheKeptDocumentTest(unittest.TestCase):
    """P1450 L4: a kept file is read from the roots in order, each under its sha256 (the cases of the stored picture's old `kept_bytes`)."""

    def setUp(self):
        self.first, self.second = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.first, True)
        self.addCleanup(shutil.rmtree, self.second, True)
        self.data = b"<svg/>"
        self.documents = {"k": {"sha256": hashlib.sha256(self.data).hexdigest(), "file": "a.svg"}}
        self.roots = (lambda: self.first, lambda: self.second)

    def keep(self, root, data):
        place = root / self.documents["k"]["sha256"]
        place.mkdir(parents=True, exist_ok=True)
        (place / "a.svg").write_bytes(data)

    def test_a_file_only_the_second_root_holds_is_read(self):
        self.keep(self.second, self.data)
        self.assertEqual(kept_document.read(self.documents, "k", self.roots), (self.data, None))

    def test_a_first_root_file_with_the_wrong_bytes_gives_way_to_the_second_root_s_whole_one(self):
        self.keep(self.first, b"broken")
        self.keep(self.second, self.data)
        self.assertEqual(kept_document.read(self.documents, "k", self.roots), (self.data, None))

    def test_a_file_that_is_whole_nowhere_gives_the_reason_its_bytes_are_not_the_ones_kept(self):
        self.keep(self.first, b"broken")
        self.assertEqual(kept_document.read(self.documents, "k", self.roots), (None, "the kept file's bytes are not the ones kept"))

    def test_a_missing_file_gives_the_reason_it_is_not_in_the_store(self):
        self.assertEqual(kept_document.read(self.documents, "k", self.roots), (None, "the kept file is not in the store"))

    def test_a_root_that_the_store_refuses_holds_nothing(self):
        def refused():
            raise store.StoreError("no home", code="test_refusal")
        self.keep(self.second, self.data)
        self.assertEqual(kept_document.read(self.documents, "k", (refused, lambda: self.second)), (self.data, None))

    def test_a_key_that_names_no_kept_file_is_refused(self):
        for documents, key in ((self.documents, "other"), (self.documents, None), ({"k": {"sha256": "x", "file": "a"}}, "k"), (None, "k")):
            self.assertEqual(kept_document.read(documents, key, self.roots)[0], None)
            self.assertIn("names no kept file", kept_document.read(documents, key, self.roots)[1])

    def test_a_file_over_the_limit_is_refused_by_its_size_and_its_bytes_are_not_read(self):
        self.keep(self.first, self.data)
        (self.first / self.documents["k"]["sha256"] / "a.svg").chmod(0)  # a read would fail, and give another reason
        self.addCleanup((self.first / self.documents["k"]["sha256"] / "a.svg").chmod, 0o600)
        self.assertEqual(kept_document.read(self.documents, "k", self.roots, max_bytes=3), (None, "the kept file is over 3 bytes"))

    def test_a_file_at_the_limit_is_read(self):
        self.keep(self.first, self.data)
        self.assertEqual(kept_document.read(self.documents, "k", self.roots, max_bytes=len(self.data)), (self.data, None))


if __name__ == "__main__":
    unittest.main()
