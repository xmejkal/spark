# P1466: the tool's text says that the viewer shows the layout: rows

Card: [P1466 #2092](https://github.com/xmejkal/spark/issues/2092). Claude read only the tool's description and the text
of the result, and neither said that the viewer already shows the layout, so it drew a second picture. This file holds
the acted, raised and rejected findings of the review. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the round-trip test read `content[0]` as the JSON, which is now the sentence | build | acted | the test reads the sentence at `content[0]` and the JSON at `content[1]`; no assertion was weakened |
| 2 | the sentence also goes out on a stopped plan, whose `svg` key is null | refuter | acted | `drawn` needs a string `svg` and a status that is not could-not-run |
| 3 | no test pins the svg condition: the mutant `drawn = isinstance(data, dict) and name in APP_SAYS` survived | refuter | acted | `test_a_stopped_plan_has_no_picture_so_its_call_gets_no_sentence` and a fourth mutation row |
| 4 | "Do not draw another picture of it." is an order, not a fact | refuter | acted | the sentence says what the viewer shows and plays; the test of the description's end follows it |
| 5 | the README says a run with no picture has the envelope only, which was false for a stopped plan | refuter | acted | it names the stopped plan; fixed with finding 2 |
| 6 | the README's diagram still showed `content` as the envelope only | refuter | acted | the diagram names the sentence's text block |
| 7 | the docs say "so Claude draws no other picture", which nothing checked | refuter | acted | they say "so Claude knows that a picture is shown" |
| 8 | a reader of `content[0]` as JSON breaks | refuter | rejected | the spike branch of PR #2052 does not use the MCP server, so no such reader exists |
