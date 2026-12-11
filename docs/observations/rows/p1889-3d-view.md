# P1889: the first 3D view of the breadboard: rows

Card: [P1889 #2703](https://github.com/xmejkal/spark/issues/2703). Reviews of PR #2727: one lens and the refuter on Opus.
This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | every press of 3D makes a new WebGL2 context, and a lost context leaves a blank view | lens, refuter | acted | the probe runs once, and a lost context shows the no-3D box |
| 2 | the caption of a part drawn as a 3D shape stays on the plate | lens | acted | the plate drops every mark of that part |
| 3 | an older, slower `show` can replace a newer one | lens | acted | a counter: only the newest call adds a board |
| 4 | the picture is faint and the board fills one third of the frame | lens | acted | anisotropy at the maximum, a weaker sky light, a closer camera |
| 5 | the caption names parts by their ids | lens | acted | it names them as the 2D sheet does |
| 6 | a full or quick run without bun is not refused | lens | acted | it says could-not-run, with tests |
| 7 | the wire colour pattern can cross into the next wire group | lens | rejected | dropped because the refuter showed that every wire group holds both end circles |
| 8 | the scene and the picture prepare a non-dict record differently | lens | acted | `_family` passes a record only when it is a dict |
| 9 | the 3D button leaves the tab order, "Show 2D" loses the focus, zoom needs a scroll wheel | refuter | acted | `aria-disabled` only, focus moves to the 2D button, Zoom in and Zoom out |
| 10 | with 3D on, the arrow keys step the hidden flat board | spark-artifact | acted | the key handler returns while the 3D stage is shown |
| 11 | nobody opened this bundle in Claude Desktop, and a refusal there takes the 2D screen too | plan | raised | the PO tries it after a restart of Claude, on [P1887 #2701](https://github.com/xmejkal/spark/issues/2701) |
| 12 | the XIAO is flat, and a perfboard has no 3D | build | raised | [P1893 #2710](https://github.com/xmejkal/spark/issues/2710) for shapes, [P1894 #2711](https://github.com/xmejkal/spark/issues/2711) for the perfboard |
