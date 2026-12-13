"""
The one reader of a kept document (P2037 #2894 PR 2a): the stored picture (`picture_makers`) and the stored model
(`kept_model`) and the Wokwi definition (`board_records.read_simulated_part`) read what a record's `documents` entry keeps through it.
"""

import hashlib
import re

from spark.records import store

_SHA256 = re.compile(r"[0-9a-f]{64}")


def names_a_kept_file(entry):
    """
    True when a `documents` entry is a table whose `sha256` is 64 lowercase hex characters and whose `file` is a plain
    name (`store.file_name_problem`, and no backslash and no `..`): the only entries that name a place under the store's
    `sources`. Any other would be joined into a path that leaves it (an absolute `sha256`) or opens something else.
    """
    if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str) or not isinstance(entry.get("file"), str):
        return False
    name = entry["file"]
    return bool(_SHA256.fullmatch(entry["sha256"])) and not store.file_name_problem(name) and "\\" not in name and ".." not in name


def read(documents, key, roots, max_bytes=None):
    """
    (the content, None) or (None, the reason) of the kept file that `documents[key]` names, read from `roots` (each a call that gives
    a folder; a store that refuses is a root that holds nothing), each folder holding it under its sha256. The first root that
    holds it whole wins; else the first that holds one is refused, its content not the one kept. A file over `max_bytes` is
    refused by its size before it is read (one stat), so a huge file is never held in memory.
    """
    entry = documents.get(key) if isinstance(documents, dict) and isinstance(key, str) else None
    if not names_a_kept_file(entry):
        return None, "the document %r names no kept file" % (key,)
    found, over = False, False
    for root in roots:
        try:
            path = root() / entry["sha256"] / entry["file"]
            if max_bytes is not None and path.stat().st_size > max_bytes:
                over = True
                continue
            data = path.read_bytes()
        except (OSError, store.StoreError):
            continue
        if hashlib.sha256(data).hexdigest() == entry["sha256"]:
            return data, None
        found = True
    if over and not found:
        return None, "the kept file is over %d bytes" % max_bytes
    return None, "the kept file's bytes are not the ones kept" if found else "the kept file is not in the store"
