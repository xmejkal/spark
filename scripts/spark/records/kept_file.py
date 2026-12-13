"""
The one reader of a kept file (P2037 #2894 PR 2a): the stored picture (`picture_makers`) and the stored model
(`kept_model`) read what a record's `documents` entry keeps through it.
"""

import hashlib

from spark.records import store
from spark.records.board_records import names_a_kept_file


def read(documents, key, roots, max_bytes=None):
    """
    (the bytes, None) or (None, the reason) of the kept file that `documents[key]` names, read from `roots` (each a call that gives
    a folder; a store that refuses is a root that holds nothing), each folder holding it under its sha256. The first root that
    holds it whole wins; else the first that holds one is refused, its bytes not the ones kept. A file over `max_bytes` is
    refused by its size before it is read (one stat), so a huge file is never held.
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
