# P1608: the layout record's write lock and a write's own .part: rows

Card: [P1608 #2285](https://github.com/xmejkal/spark/issues/2285), expedited by the PO on 2026-12-04. No plan council ran: an
expedite fix of a lost write, built from the card's text. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the four writers reach one save, `edit_layout.save` | build | acted | edit-layout, undo, redo (`undo_redo.py`) and add-surface (`add_surface.py`) all import it; `test_add_surface_and_undo_reach_the_one_save` pins that |
| 2 | the lock is optimistic: the record keeps the text it read (`LayoutEdits.source`), and `save` compares it with the file | build | acted | a record built and never read (`NOT_READ`) is written as before, so no existing caller or test changes |
| 3 | `store.write_file`'s fixed `.part` let a second writer's `_clear_part` delete the first's live `.part` | card | acted | `part_name.part_of` (store re-exports it): process id and a random word, in a new leaf module because store.py was at 599 of its 600 lines (R1); the old fixed name is still checked by `_clear_part`, so the P1054 tests of a link, a folder, a FIFO and a killed write's leftover hold unchanged |
| 4 | `keep` (the document store) writes the fixed `.part` in a folder of its own digest | build | rejected | dropped because the name is the digest's file, the bytes are checked after the write and two keeps of one digest write the same bytes |
| 5 | the check and the rename are two steps, so a write between them is still lost | build | raised | dropped because the window is microseconds against seconds of planning; a lock file if it ever shows (a `shortcut:` comment in `save`) |
| 6 | a killed write now leaves its own `.part` and nothing removes it | build | raised | dropped because it is a stray file in `.spark` and never read; a card if a person meets one |
| 7 | `test_layout_connected` pins `CODES` as the union of the tuples | build | acted | the new `CHANGED_CODES` is added to that union: a bigger set, no weaker assertion |
| 8 | add-surface has no seam to interleave a write in a test | build | raised | dropped because its `save` is the identical function (row 1) and the interleaving is proven on edit-layout and undo |
| 9 | the hook's first run refused two anchors of p1485-undo-redo (U12, U13): their `find` text moved with `source` | hook | acted | each keeps its intent on the new text (U12 drops the history in `_of`, U13 ignores the history in the reader); `--anchors` on all tables is clean |
| 10 | the hook second run: `store.py` was 609 lines, over R1 of 600 | hook | acted | `part_of` moved to a new leaf module `records/part_name.py` (with `PART_SUFFIX`); store re-exports it and is 598 lines. Two pinned lists gain the new name, no assertion weaker: `test_architecture` records `MODULES` gains `part_name`, and `docs/guide/map.md` is regenerated |
