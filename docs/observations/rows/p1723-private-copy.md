# P1723: the deploy flashes a private copy whose sha256 it checked: rows

Card: [P1723 #2455](https://github.com/xmejkal/spark/issues/2455). The plan was written by the plan writer (Opus) and
checked by the plan council (a lens on Sonnet and the refuter on Opus). Rows 1 to 5 are the refuter's plan findings,
rows 6 to 10 the build's. The PR review's rows follow. This file holds the acted, raised and rejected findings only.
2026-12-08.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `token(data)` and the bytes in `board_facts.facts` break the anchors of `p219-reader.json` and `p215-facts.json` | refuter | acted | both rewritten to the new text, with the same mutation; `tools/mutate.py --anchors` proves them |
| 2 | `store.py` has 599 lines and R1 caps it at 600 | refuter | acted | "a str or bytes" is folded into an existing docstring line; `store.py` stays at 599 |
| 3 | the read before the token check and the copy's write must not crash on a deleted image or a full disk | refuter | acted | `deploy_service.image_unchanged` turns their OSError into a DeployError `image_changed` before the erase, with the strerror and no path; a deleted image is still found first by the plan's own check (`no_image`); tests `test_a_deleted_image_is_refused_before_any_command` and `test_an_image_that_cannot_be_read_or_copied_is_image_changed_without_its_path` |
| 4 | `golden_bench.scrub` has no mask for the temp folder, and the privacy test that names "a command a person runs" would hold the copy | refuter | acted | `IMAGE_COPY` masks the copy as `<image-copy>`; only the write line of `deploy-ok-ready-seen.txt` and `.json.stderr` changed; the assertion moved to `test_the_running_line_names_the_private_copy_that_ran` |
| 5 | `replace_file` makes a 0666-minus-umask file, and an image can hold the person's config (P1060) | refuter, the lane session | acted | `ImageFile.write` passes `private=True`, said in its docstring; the open-handle test checks 0600 |
| 6 | rebuilding the commands with `flasher.build_commands(copy, port)` drops the commands of a stubbed `plan()`, so three tests of `TheValuesOnOneLineTest` (not named by the plan) went red | build | acted | the deploy keeps the plan's commands and puts the copy's path in place of each argument that is the image's path (`with_copy`); no test changed; mutation row 5 finds `with_copy(...)` |
| 7 | three more anchors broke: `p239-pr7` (the DeployPlan fields), `p433-bench-codes` (`IMAGE_CHANGED` now found twice) and `p1638-reread-mac` (the indent of `require_same_board`, now in the `with`) | build | acted | each `find` rewritten to the new text with the same mutation; `--anchors`: every anchor present, once |
| 8 | a full disk at the private copy says `image_changed`, whose meaning ("the image changed after the person's yes") does not fit | build | raised | card: a code of its own for a copy that cannot be written (to file, the coordinator) |
| 9 | `verify`'s `expected_files` still reads the evidence of the file as it is now, so an image written again during the flash can give "not seen" for a board that holds the checked image | plan risks | raised | card: `verify` takes `expected` from the deploy (to file, the coordinator) |
| 10 | `with_copy` misses a path inside an argument (`--file=<path>`) | build | raised | dropped because EsptoolFlasher, the one Flasher, passes the path alone; a `shortcut:` comment says when to upgrade |
