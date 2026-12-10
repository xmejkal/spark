# P1335: the JST PH 2-pin header's size: rows

Card: [P1335 #1915](https://github.com/xmejkal/spark/issues/1915), from the review of PR #1914 under spike P1247 #1804.
Expedited by the PO (P1860 #2665). A "row" is a row of this table.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `B2B-PH-K-S` (top entry, 2 circuits) is 5.9 mm across and 4.5 mm deep | JST PH series drawing, https://www.jst-mfg.com/product/pdf/eng/ePH.pdf, page 3 of 5, sha256 447624f4f2f7d37c58c1eaa7ee314ad757fe7aff48f6186491ef6f69fbc00b96 | verified | read again with `pdftotext -f 3 -l 3 -layout` on the copy kept in the store (its sha256 equals the card's): header table B = 5.9 for 2 circuits, 7.9 for 3; the top-entry drawing is dimensioned 4.5 |
| 2 | The old 7.9 x 5.8 was the 3-pin header's width and the 2-pin plug `PHR-2`'s width | the card, and the same page | verified | page 3: `B3B-PH-K-S` B = 7.9, `PHR-2` B = 5.8 |
| 3 | `jst-ph-2-power-inlet` holds 5.9 x 4.5, verified, citing the kept drawing | the record | acted | `body_mm` width 5.9, height 4.5 (`height` is the depth), `cites` the new `documents` entry `jst-ph-series-drawing` |
| 4 | `speaker-terminal` holds 5.9 x 4.5 and stays not verified | the record | acted | its claim that the terminal is that header is not read; only the number is the drawing's. Its source says so |
| 5 | A test holds what the layout reads | the card | acted | `test_the_jst_ph_2_pin_header_is_5_9_wide_and_4_5_deep_as_the_layout_reads_it` in `tests/test_emit_board.py` reads `board_components.body_of` of both records; red on main (7.9, 5.8), green after |
| 6 | The unverified-outline test of `speaker-terminal` expects the new numbers | the build | acted | `tests/test_assign_pins.py`: the assumed value is 5.9 x 4.5; the test still asserts the part is unverified |
| 7 | The ten `button-light` scene and answer fixtures changed by their `data.fingerprint` only | `tests/test_screens_contract.py --write` | verified | a key-by-key comparison with main: only `/data/fingerprint` differs in each |
| 8 | `parts-index-passages-ok-dry-run.txt` goes from 317 to 319 passages | `SPARK_ACCEPT=parts` | acted | the only golden of `tests/golden-records` that changed. The cause (the new source text or `documents` entry) was not traced |
