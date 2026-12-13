# P2112: board.py list prints every card from the saved read: rows

Card: [P2112 #2984](https://github.com/xmejkal/spark/issues/2984). The plan's refuter round (2026-12-13) overrode its steps; rows 1 to 4 are those findings. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a list after a status makes 0 GraphQL calls | plan refuter | acted | `test_a_list_after_a_status_asks_no_board_and_says_on_stderr_that_it_is_from_the_saved_read` |
| 2 | with nothing spent `_say_cost` prints nothing, so the list says the saved read's age itself, on stderr | plan refuter | acted | `board._from_saved` is shared by `_say_cost` and `_list_main`; the same test pins the line |
| 3 | JSON only: no text form, no sort; `--json` is accepted and changes nothing | plan refuter | acted | `LIST_HELP`; `test_the_list_prints_the_json_alone_with_each_card_s_fields_and_no_body` |
| 4 | the bin read in part leaves out its key, with its reason on stderr | plan refuter | acted | `test_the_bin_read_in_part_is_left_out_with_its_reason_on_stderr`, `test_a_bin_with_no_status_on_any_card_is_left_out_with_its_reason` |
| 5 | the plan names the bin's key "the bin", but `BOARDS` calls it `bin` | the builder | acted | the key is `bin`, from `BOARDS`: one word for one thing |
| 6 | the store's `flow/snapshot.py` still calls `gh project item-list` | card | raised | the store-drawer session changes it after the merge; the card's close comment says so |
