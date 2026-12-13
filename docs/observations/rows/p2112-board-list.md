# P2112: board.py list prints every card from the saved read: rows

Card: [P2112 #2984](https://github.com/xmejkal/spark/issues/2984). The plan's refuter round (2026-12-13) overrode its steps; rows 1 to 4 are those findings. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a list after a status makes 0 GraphQL calls | plan refuter | acted | `test_a_list_after_a_status_asks_no_board_and_says_on_stderr_that_it_is_from_the_saved_read` |
| 2 | with nothing spent `_say_cost` prints nothing, so the list says the saved read's age itself, on stderr | plan refuter | acted | `board._from_saved` is shared by `_say_cost` and `_list_main`; the same test pins the line |
| 3 | JSON only: no text form, no sort; `--json` is accepted and changes nothing | plan refuter | acted | `LIST_HELP`; `test_the_list_prints_the_json_alone_with_each_card_s_fields_and_no_body` |
| 4 | the bin read in part leaves out its key, with its reason on stderr | plan refuter | acted | `test_the_bin_read_in_part_is_left_out_with_its_reason_on_stderr`, `test_a_bin_with_no_status_on_any_card_is_left_out_with_its_reason` |
| 5 | the plan names the bin's key "the bin", but `BOARDS` calls it `bin` | the builder | acted | the key is `bin`, from `BOARDS`: one word for one thing |
| 6 | the store's `flow/snapshot.py` still calls `gh project item-list` | card | raised | a comment on #2984, which stays open until the store's `snapshot.py` uses the list |
| 7 | `_say_cost` takes a `file`, and with nothing spent prints the saved read's age alone; the `redirect_stdout` and the double `_from_saved` call go | review, refuter and lens | acted | `board._say_cost`, `_list_main`; rows "the saved read's age is not said" and "the cost line goes to stdout" re-planted |
| 8 | one `_listable(name, project)` for the boards' checks, shared with `gather` | review, lens | rejected | `gather`'s wording is anchored by the P167 and P168 rows (they find its lines), and a shared helper would be as long as the repeat; one card of wording is kept in `_list_main` |
| 9 | `LIST_HELP` leads with the shape and the key names; the details of a board read in part move to the docs | review, lens | acted | `LIST_HELP`; `developing.md`, `scripts.md` |
| 10 | `list` gets its own bullet in `scripts.md`; the sentence leaves the saved-read paragraph in `developing.md`; the release manager names only `list --json` | review, lens | acted | `scripts.md`, `developing.md`, `release-manager.md` |
| 11 | the `--json` flag changes nothing | review | rejected | the card's own command names it, so it must be accepted |
| 12 | an error outside `FAILURES` ends `list` in a traceback | review, refuter | rejected | scripts call `list`, and a traceback stops them loudly; `status` must never fail at a session start, `list` may |
