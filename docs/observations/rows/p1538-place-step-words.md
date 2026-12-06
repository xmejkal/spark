# P1538: the perfboard place step names each pin, the module, the value and the LED's flat: rows

Card: [P1538 #2193](https://github.com/xmejkal/spark/issues/2193). The plan check was the Opus refuter. This file holds the
acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `marks` block is shaped like `body_mm`, with `verified` at its top | plan check 1 | acted | `provenance.list_unverified_facts` lists it with no change; `marks_of` reads the keys outside `BLOCK_NOTES` |
| 2 | a bad `marks` type is named | plan check 2 | acted | `AMarksTypeTest` in `tests/test_record_kind.py` |
| 3 | a module is a part with a pad run of `SHORTEST_RUN` pads or more, not "more than 8 pins" | plan check 3 | acted | `PartPlaceWords.words`; `ThePlaceWordsTest` has a 7-pin row, the button, LED and resistor keep the part step |
| 4 | `marks` in the record fields of scripts.md | plan check 4 | acted | docs/guide/agents/scripts.md, with the note that `--fact-set` does not write it (choice D) |
| 5 | the perfboard area may import only core, layout, breadboard and sourcing | `test_architecture` (found by the run) | acted | `marks_of` and `marks_unverified` sit in `sourcing/part_records.py`; the resistor words come through `wiring_steps` (`RESISTOR_END` is re-exported there) |
| 6 | the mark's fact is unverified: the drawing shows the flat, no words tie it to the cathode | the task | acted | `verified: false` in parts/led-red-5mm.json, with the page 1 reading in its `source`; the answer's seventh assumption says it |
| 7 | the datasheet's `sha256` and file stay out of the repository | the task | acted | the record cites the document by its key `l-7113id-ver29a`, which the record already holds |
| 8 | the step puts "a" before every name, so a part named "LED ..." reads wrong | plan, risks | raised | a later card if a part with such a name comes |
| 9 | `--fact-set marks` | plan, choice D | raised | not now: a person's part that needs it gets its own card |
| 10 | the scene's pin keys and `parts[].words` (spec item c) | plan, choice E | raised | one card beside P1537, to be filed by the coordinator |
