# P2134: a power net is a net that the records name as a supply: rows

Card: [P2134 #3032](https://github.com/xmejkal/spark/issues/3032). The plan, then its council (lens on Sonnet, refuter on Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a signal net that tscircuit flags as power (VSDA) counted as a supply, so a pull-up to it passed and an input pulled to it read as held | card | acted | `Netlist.power_nets`: with records, only the named nets less a ground; with none, tscircuit's flag. Three failing-first tests |
| 2 | the plan's third mutation row (ground term) | council | rejected | dropped because the p1898 row 2 already proves the ground term; p1898 row 1 is re-anchored |
| 3 | a run with no project still counts VSDA as a supply | council | acted | never-assume.md and words.md say so; the card notes it |
| 4 | existing test renamed: `test_the_records_supply_joins_the_flagged_one` | council order | acted | the name said the flag joins the records; it now says the records decide. Body unchanged |
| 5 | `test_one_line_pulled_to_a_known_and_an_unknown_net_gets_both` flipped: its V5V was a supply only by `is_power` | plan step 3, run of the five modules | acted | its supply set is `{"MOTOR6V", "V5V"}`, as the XIAO's records name V5V. The only test of 605 that flipped; no golden moved |
