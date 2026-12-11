# P469 #637: the look names its two resets: rows

Card: [P469 #637](https://github.com/xmejkal/spark/issues/637). The plan was read on main c771904d1; the build is on main
841c33203. A "row" in the last column is a row of `tests/mutations/p469-look-without-restart.json`, counted from 1.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | The look's esptool line carries `--before default-reset --after hard-reset`, so `ESPTOOL_BEFORE` and `ESPTOOL_AFTER` do not change it | plan, steps 1 and 2 | acted | `test_it_asks_esptool_for_its_two_resets_so_no_esptool_variable_leaves_the_board_in_download_mode`. Rows 1 and 2 |
| 2 | `test_it_runs_flash_id_with_the_resets_after_the_port` expects the new argv | plan, step 1 | acted | changed on purpose, the card orders it: old `[..., "--port", C6_PORT, "flash-id"]`, new `[..., "--port", C6_PORT, "--before", "default-reset", "--after", "hard-reset", "flash-id"]` |
| 3 | `test_grant.py` asserted `ran[-1][-3:] == ["--port", PORT, "flash-id"]` | refuter's fix 1 | acted | now checks the port after `--port` and the last word `flash-id`. It pins the port pick, not the resets |
| 4 | The row "the reader leaves the port out of its line" (p239-pr7.json) anchored on the old line | plan, step 3 | acted | re-anchored on the line with `self.RESETS` |
| 5 | The flasher's erase takes `--after` from `ESPTOOL_AFTER` | plan risk R-b | rejected | dropped because the next command, the write, runs with esptool's default `--before default-reset` and ends with an explicit `--after watchdog-reset` (`flasher.py:79-81` passes only AFTER), which overrides the variable. A deploy does not end in download mode, and after a failed write the board is dark whatever the erase's `--after` was |
| 6 | esptool's config file (`custom_reset_sequence` and `custom_hard_reset_sequence`) replaces `default-reset` even when it is given | refuter's fix 3 | acted | the test, the comment and the docs name only `ESPTOOL_BEFORE` and `ESPTOOL_AFTER`. Nobody here sets that option |
| 7 | P469 #637 B1: `mpremote devs` serial equals the XIAO's base MAC (U3) | plan, bench tries | raised | destination: the PO's bench try (P469 #637) |
| 8 | P469 #637 B2: `ESPTOOL_AFTER=no-reset look.py --json` on the XIAO, then `mpremote devs` and `reach.py`, on the branch only (U4). Optional: the plan's Done-when (refuter's fix 4) leaves it out | plan, bench tries; refuter's fix 4 | raised | destination: the PO's bench try (P469 #637) |
| 9 | P469 #637 B3: two `live.py` runs 10 s apart, `ticks_ms` under 10000 means the open restarted the XIAO (U1, U2) | plan, bench tries | raised | destination: the PO's bench try (P469 #637) |
