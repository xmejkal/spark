# P2116 #2989: an input pulled to a signal net floats rows

Card: [P2116 #2989](https://github.com/xmejkal/spark/issues/2989). The plan council and the PR review of 2026-12-14: each a lens on the everyday model and the refuter on Opus, one round. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `supply_nets` drops the grounds, so a pull-down to a ground tscircuit does not flag (GROUND) floats | plan lens, plan refuter | acted | the held set adds the names in `GROUND_NETS`; `test_a_pull_down_to_a_ground_tscircuit_does_not_flag_holds` |
| 2 | the lone compare_design run now refuses a pull to MOTOR6V | plan lens | acted | a test pins it; the `--help` and never-assume.md say it |
| 3 | the button pull-up voltage needs a destination | plan lens, plan refuter | acted | folded in (the coordinator's word): a watched pin pulled above `power.io_volts` fails, one with no held voltage is unchecked |
| 4 | the tests miss a pull-down, a pin on two nets and a flagged net no record names | plan lens | acted | three tests in `AnInputPulledToASignalNetTest` |
| 5 | the rule repeats the resistor walk | plan lens | acted | it reuses `resistor_far_ends` |
| 6 | no fixture watches a pin pulled to a signal net | plan refuter | acted | the tests build their circuits; the check_all test uses `led_board_with_a_pull_up_to_5v` |
| 7 | tscircuit flags a signal net named like VSDA as power | plan refuter | raised | [P2134 #3032](https://github.com/xmejkal/spark/issues/3032), v0.11.2 |
| 8 | a fixture moves from ok to floating, or a firmware pull-up is lost | plan refuter, PR refuter | rejected | the probe over every fixture with its matched design found none; `run` drops the firmware's pins first |
| 9 | a watched pin wired straight to a 5 V supply is never compared | PR lens, PR refuter | acted | `pull_up_voltages` also counts the pin's own supply nets; `test_a_watched_pin_wired_straight_to_5v_is_refused` |
| 10 | a pin a person adds by hand that reaches no GPIO gets a false refusal | PR refuter | acted | the docstring says so: a false refusal, never a silent pass |
| 11 | the failure text "no resistor to a rail" should say supply or ground | PR lens, PR refuter | rejected | dropped because the text is the person's word and sits in two goldens, a page-words test and a screens fixture; the docstring says supply net and ground |
| 12 | no check_all test runs a rules file that names a signal net as a rail | PR lens | rejected | `test_an_input_pulled_to_a_signal_net_floats` runs such a rules file through `rules_check.run`, which RulesCheck calls; P1898's check_all test pins the supply nets reaching it |
| 13 | `pull_up_voltages` took six parameters, and compare_design's `main` grew past 15 lines | fast checks (R3, R1) | acted | `about` is `(rule, subject)`; the help text is the constant `DESCRIPTION` |
| 14 | two sprint-10-b13 rows pinned the rules file's rails | PR lens | acted | retired with the behavior; rows 1 and 2 of the P2116 table pin the new one |
