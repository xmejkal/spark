# P1436: assign-pins is an Operation: rows

Card: [P1436 #2057](https://github.com/xmejkal/spark/issues/2057), under epic P1422 #2039. A code move onto the core, with no
plan. This file holds the acted, raised and rejected findings of the build. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the nine text goldens and `assign-pins-ok.json` pass byte for byte | build, `test_golden_design` | acted | no golden changed |
| 2 | under `--json` a refusal printed its sentence as text, no JSON | build | acted | `PinMapDocument` prints the envelope when a run has no data: exit code and Finding `code` as before, now machine-readable (`test_a_refusal_under_json_is_the_envelope_with_its_code`) |
| 3 | the library note (`LIBRARY_NOTE`) was printed before the JSON, which broke it | build | acted | it is a line of the text view only now |
| 4 | `--emit-pins` wrote with `Path.write_text` in the CLI | build, rule T1 | acted | the Operation writes through `TextFileWriter` (one atomic write); its folder is made as before |
| 5 | `data.tool` is `assign_pins` in the document, and no envelope names the op | build | raised | kept, so the golden stays; whether the document becomes the envelope is the PO's to choose, no card filed here |
| 6 | the four mutation rows on `scripts/assign_pins.py` | build, `mutate.py --anchors` | acted | re-anchored to `pin_assignment.py`, intent unchanged; `p1436-assign-pins.json` adds four |
| 7 | `assign-pins` is not on the MCP ALLOW list | the brief | raised | left to the builder of `servers/mcp` |
| 8 | a refusal dropped the library note (`refused()` built fresh lines) | review (refuter) | acted | `refused` takes the earlier lines; `test_a_refusal_keeps_the_library_note_before_it` |
| 9 | a write failure of `--emit-pins` was a crash | review (refuter) | acted | could-not-run with the code `pin_map_not_written` (design_codes), the file named; `test_a_pin_map_that_cannot_be_written_is_a_coded_refusal_naming_the_file` |
| 10 | `--json` help said "envelope"; parts.py's comment named only list-boards | review (refuter) | acted | help and comment say it |
| 11 | the file mode on rewrite; one envelope on success | review (refuter) | raised | cards P1669 #2380 and P1670 #2381 |
