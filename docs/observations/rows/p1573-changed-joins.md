# P1573: edit-layout's changed names every wire whose path moves: rows

Card: [P1573 #2235](https://github.com/xmejkal/spark/issues/2235). The plan had a plan check: the refuter on Opus, and the small
council on the PO's night delegation (his to change). This file holds the acted, raised and rejected findings of that check and of
the build. 2026-12-04.

Timings of an edit-layout dry run (Epaper2in9BwrMhEtLive pin D/C to 20b.j, the same on both fixtures, two runs each, seconds):

- walk-c6, plain: 0.79 and 0.81 before this card; 4.71 and 4.79 with `join_ways` on every dry run; 0.79 and 0.83 after.
- walk-c6, `--svg`: 4.99 and 4.67 before; 4.80 and 4.61 after.
- epaper, plain: 0.82 and 0.90 before; 5.84 and 5.80 with `join_ways` on every dry run; 0.83 and 0.80 after.
- epaper, `--svg`: 5.89 and 5.43 before; 6.29 and 6.20 after.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | each plan makes its scene once, shared by `join_ways` and `--svg` | council | acted | `BreadboardJsonScene.made` keeps the scene by layout (the last four); a test counts one `make` for ways, picture and ways again |
| 2 | an epaper dry run takes over 2 s with `join_ways` on every run (5.8 s), so it runs only when `--svg` is asked | council | acted | `_answer(..., svg)`; the table above; a plain dry run keeps today's holes and says `moved: holes` |
| 3 | the rows interface is `{step, ends, before, after, moved}` | council | acted | `changed_between`; the two pinned whole-row compares of `TheChangedJoinsTest` gained `moved: holes` (listed in the PR) |
| 4 | the scene is kept in `PlannedLayout.scene`, as the council said | council | acted, differently | `PlannedLayout` is a namedtuple the kind cannot fill, so the scene is kept in the kind's `BreadboardJsonScene` by layout; same one-make effect |
| 5 | nothing in `screens/src` or `servers/mcp` reads `changed` | council | acted | grep found no reader; P1504 is the first |
| 6 | a join's tight pairs can change while its holes stay (perfboard) | council | raised | card P1589 #2258 (https://github.com/xmejkal/spark/issues/2258): the perfboard's `join_ways` stays `{}` |
| 7 | a plain dry run (Claude's, no `--svg`) does not list a wire whose way alone moves | build | raised | card P1590 #2261 (https://github.com/xmejkal/spark/issues/2261): a cheaper way, routing alone, or a faster scene maker; the MCP preview sets `--svg` and gets them all |
| 8 | the tell's count (P1496) takes the fix when it lands; steps 5, 6 and 9 count on button-light-xiao's 20b.f case | council | raised | P1496 #2127 (comment posted there): whichever of P1573 and P1496 lands second updates P1496's pinned sentences |
| 9 | the renumbered-step test did not kill the row that reads the before side by the after step | build | acted | the test holds another join's way under the new step number; row 6 of the table is KILLED |
| 10 | a plain dry run's answer did not say that it left the ways out | review | acted | `data.ways_compared` (true with `--svg`), the `--help` line and layout.md say it; a test pins it |
| 11 | the scene cache keys by the layout's id | review | acted | the docstring says a layout is never mutated after planning; a test: a second plan gives a fresh scene |
