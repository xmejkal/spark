# The layout as data: `layout.py show`, `layout.py edit`, `layout.py add`, `layout.py undo` and `layout.py redo`

`layout.py show` (op `show-layout`, P1237) gives the layout the next build draws on a project's breadboard, as data:
each part's holes and step, each join and each step. It reads the project and writes nothing. `layout.py edit`
(op `edit-layout`, L3 and L4) keeps one part, or one join (a jumper), where you put it, in the layout record `.spark/layout-edits.json`; see below.
`layout.py add` (op `add-surface`, P1500) adds a perfboard to that record as one more surface, and `show --surface ID` then places each part
of the build on its pads; see the last section. `layout.py undo` and `layout.py redo` (ops `undo-layout-edit` and `redo-layout-edit`, P1485) step a kept edit back and forward; see
[Undo and redo](#undo-and-redo-layoutpy-undo-and-layoutpy-redo).

```
python3 scripts/layout.py show --project . --json
python3 scripts/layout.py show --project . --holes all --svg --json
```

It plans as the build does, in the project folder: after you move a part in Wokwi and before the next build, it
shows the moved part, as the next build will draw it. The sheet, `breadboard.md`, still says the last build's holes
until that build.

## The keys of `data`, schema 1

| Key | Holds |
| --- | --- |
| `schema` | `1`. A key added later keeps it; a key renamed, removed or given another meaning raises it. |
| `surface` | `{id, kind, record}`. `id` is the surface's name in the project, `kind` the sort of board; on a breadboard both are `breadboard`, and `record` is `null`. |
| `surfaces` | The project's other surface ids: `breadboard` and each entry of the layout record, but this one. `[]` on a project that has only its breadboard. |
| `holes` | `[{name, group, at, taken_by}]`. By default only the holes a pin or a join takes; with `--holes all`, every hole. `at` is `[x, y]`, the hole's centre in the picture's px, with or without `view_box`. `taken_by` is `{"part": ID}`, `{"join": STEP}` or `null`, and see below. |
| `parts` | `[{id, step, turn, words, picture?, pins: [{pin, hole, step}]}]`. `step` is the part's first step; `turn` its turn in degrees. `words` (P1483) is what a person reads and Claude is told when the part is picked. Each pin has its own `step`. `picture` comes with `--svg`. See below. |
| `joins` | `[{kind, holes, ends, step}]`, and on a perfboard `tight`: `[{hole, beside_hole}]`, the pairs of tight pads this trail makes, below (`[]` for a jumper). `kind` is the sort of join (`jumper` today). `ends` holds one or two names, of an end or a rail. `step` is the join's key. |
| `steps` | `[{number, words, spotlight?}]`, every step from 1, as the sheet numbers them. A breadboard's step after the first holds `spotlight` ([P1549](https://github.com/xmejkal/spark/issues/2206)) `{holes, parts}`: what it puts in, for the App only (the MCP text to Claude drops it). |
| `view_box` | `[left, top, width, height]` of the picture, in the same px as `at`, with `--svg` only. It holds the note lines under the board, so it is taller than the holes. |
| `svg` | The picture's text, with `--svg` only. On a breadboard it is byte for byte the sheet's `breadboard.svg` after the next build; on a perfboard it is the board's own picture (see the last section). |
| `edits` | `[{part, pin, hole, turn, kept}]`, the layout record's part edits of the surface in its order (L3). `kept` is `true` or `false`, and `null` when the plan stopped. `[]` with no record. |
| `join_edits` | `[{ends, holes, kept}]`, the record's join edits of the surface in its order (L4). `kept` is `true` or `false` (a perfboard's is a trail held through one pad, P1552), `null` when the plan stopped, as no router ran. `[]` with no record. The plan's `joins` hold the held join at its holes. |
| `fingerprint` | The sha256 (64 hex digits) of what the scene is drawn from (P1579), below. Only on an answer with no finding, and not when a file cannot be read. |
| `history` | `{last, undo, redo}` of the shown surface (P1579, P1485): `last` is the words of the newest edit that `layout.py undo` would undo (`null` with none), `undo` and `redo` how many edits each side holds. |

`fingerprint` (P1579) hashes the layout record, the files that the surface's kind reads (a breadboard's and a perfboard's: `requirements.json`, `dist/board/circuit.json`, `dist/board/built-from.json`, `breadboard.json`, `wiring-record.json`, and every layer of part and board records that the design loader reads: the project's `parts/` and `boards/`, the store's shelf and spark's own `parts/` and `boards/`) and the view (`--surface`, `--holes`, `--svg` and a setting not at its default). A frontend that holds the scene sends the fingerprint back as `--seen`.

`parts[].picture` (P1450 L4, with `--svg` only) is `{made_by, likeness, credit, missing}`: the part's top view in the picture, so that you tell a drawn part from a missing one without reading the SVG. For a part that is drawn, `made_by` is the maker's name (`family`, `features`) for spark's own drawing and the record block's author for a kept picture (the FireBeetle's is `the PO`), `likeness` says how near it is, `credit` is its credit, and `missing` is `[]`. A part that no maker draws has `made_by`, `likeness` and `credit` all `null` and its `missing` lists, in order, each field to fill, command that gives it a top view or reason a kept picture was refused (`parts.py --keep-picture FILE --part ID --project .`, `research.py --part ID --project .`, `physical.header.doubtful_pads`); the picture shows it as a dashed box with the words "no top view". A `null` `made_by` means there is none: never fill it in.

`parts[].words` (P1483) is the id, the record's whole name and each pin in its hole (`A in 18b.f, K in 17b.f`), joined by ` · `. A part with no record name has no title, a part with no pins no list, and a part with more than 8 pins gives their count (`32 pins`). The pin words are the text view's part lines' own.

A pin's `pin` is the record's name of it (`K`, `A`; P1482), the one `edit-layout --pin` takes; a pin the record does not name keeps Wokwi's. A pin's `step` (P1464) is the number of the first step that puts that pin in: a resistor's two legs go in together, at one step (P1503), and so carry the same step, unless a leg bound for a rail has its own step and jumper; every pin of another part has the part's step. With no such step it is `null`, never filled from the part's.

With `--holes all`, a hole under a part's body has `taken_by` `{"part": ID, "body": true}` (P1237 L2); the default
call leaves those holes out.

`surface.id` is the name, `surface.kind` the sort of board: the same word on a breadboard, two words later. `surface.title` is the board's name for a person (P1545): `Breadboard` on a breadboard, which the kind gives, and absent on a perfboard for now; with a `name` in `.spark/project.json` ([P1616](https://github.com/xmejkal/spark/issues/2293)) show-layout puts it after the board's title, `Breadboard · <name>`, and a project with no name keeps the plain title (the whole brief, the name included, is part of the scene's `fingerprint`); the App shows it at the left of its top row, and a missing title is not a value to fill in. In the
SVG, `data-part` matches `parts[].id` and `data-step` matches `joins[].step`. A part's body group (`class="part"`),
its caption, its pad labels and each of its pin dots carry `data-part`, so pick the body with `g.part[data-part]`. Each pin dot also carries `data-pin`, which matches `parts[].pins[].pin`.

A `null` is not a value to fill in. When the plan stops, `holes`, `parts` and `joins` are `null`, never `[]`, and
with `--svg` so are `view_box` and `svg`; the `problems` or `unchecked` item says why.

## `--seen`: ask whether the scene you hold is current (P1579)

`layout.py show --seen FINGERPRINT` (with the same flags that gave the scene) asks again with the `data.fingerprint` that you hold. When nothing the scene is drawn from has changed, `data` is `null`, the status is `ok`, and a note with the code `scene_current` says that the layout is as you hold it. Nothing is planned. Any other `--seen`, an older fingerprint or text that is no fingerprint, gives the whole scene as with no `--seen`, and a record that cannot be read is refused as ever. The viewer App sends it on its own, and the MCP server leaves it out of the tool's listed schema: Claude does not fill it. A `null` here is not "no layout": read `notes`.

## Size

Claude's default call, the taken holes and no picture, is 4.8 to 8.3 KB on the four record fixtures (P1237 L2).
`--holes all` makes it 29 to 64 KB, with 36 to 239 holes under a body marked, and `--svg` adds 20 to 124 KB (a perfboard's, with both faces). The text
view's count leaves out the holes under a body, so it is the same in both modes. A call for Claude leaves both out; the screen asks for both. `--holes` and `--svg`
change only the `--json` answer: the text view lists the parts and the joins.

## Findings, notes and exit codes

- Exit 0: the layout is planned and joins the points as the steps do.
- Exit 1, `problems`: the board has no room (`no_hole_left`, `row_full`), or the drawing joins an end differently
  from the points (`not_joined`, `joined_to_other`, `joined_to_unused`). Wire from the steps in `breadboard.md`.
- Exit 2, `unchecked`: nothing is built (`not_built` and the other build codes of [the JSON page](json.md)), a part
  spark cannot draw (`no_drawing_fact`, its fix names the research step), an unknown `--surface`
  (`unknown_surface`; on a surface with no entry its fix names `layout.py add`), the requirements, the store or a file cannot be read (`requirements_unusable`,
  `store_problem`, `file_unusable`), or an argument is wrong.
- A move of yours that the next build cannot keep is one `notes` entry: `{subject, code, sentence}`, with the code of
  the sheet's kept moves, such as `pin-off-holes`. It changes no status.

- A layout edit the next build cannot keep is one `notes` entry too, with its place code (`hole_taken` and the rest)
  and the sentence `your layout edit is not kept, so spark placed it:` and the filled fix. A layout record that cannot
  be read is exit 2 (`layout_record_unreadable`, `layout_record_newer`, `layout_record_key_unknown`); its fix says to
  move `.spark/layout-edits.json` aside, never to delete it.
- Two sessions on one project: `edit`, `undo`, `redo` and `add` write the record only when the file is still the text
  the run read. If another session wrote in between, the run is exit 2 with `layout_record_changed`, nothing is
  written, and its fix says to run it again (P1608). Run it again: it reads the other session's edit and plans on it.
  The check and the write happen under a lock on `.spark/layout-edits.lock`, which stays in the project and is never deleted.

Its paths are masked as the audit's and the flow's are: the project as `<project>`, the store as `<store>` and the
home folder as `~`.

## `layout.py edit`: keep a part or a join where you put it

```
python3 scripts/layout.py edit --project . --part TactileButton --pin A --hole 50t.e --turn 90 --dry-run --json
python3 scripts/layout.py edit --project . --clear --part TactileButton --dry-run --json
python3 scripts/layout.py edit --project . --join "board D3" "TactileButton A" --holes 20b.j 32t.c --dry-run --json
python3 scripts/layout.py edit --project . --surface perfboard --join "board D3" "TactileButton A" --through e11 --dry-run --json
python3 scripts/layout.py edit --project . --clear --join "board D3" "TactileButton A" --dry-run --json
```

A move needs `--part`, `--pin` and `--hole` (`--turn` 0, 90, 180 or 270; default: the turn it has now, after any kept edit, and `--turn 0` turns it to 0). A pin is named as the part's record names it (P1482): `K` and `A` on the LED, `A` and `B` on the button, the names the scene's `parts[].pins[].pin` and the SVG's `data-pin` carry. Wokwi's name for the same pin (`C`, `1.l`) is still read from an older layout record, and a pin the record does not name (the button's `1.r`, `2.r`) keeps Wokwi's. `pin_unknown` lists the record's names. `--clear --part` puts one part
back in spark's place, `--clear` alone every part and join. A join move (L4) needs `--join`, the one or two `ends` of one of the plan's joins
(a join's `ends` in the scene: `board D3` and `TactileButton A`, in either order), and `--holes`, its two holes (on a perfboard `--through PAD` in their place, below). On a breadboard a join is a jumper:
one hole in each of the two rows it joins, both free. `--clear --join END [END]` puts one join back. On a perfboard a join is a solder trail (P1552): `--through PAD` names the one free pad it runs through, the record keeps it as the join edit's one hole, and `--holes` with `--join` there is refused as `through_one_pad`. Each kind takes one argument (`SurfaceKind.join_edit_argument`): `--through` on a breadboard is refused as `join_holes_not_through`, and its fix names `--holes HOLE HOLE`. The tell of a trail says `through pad e11`. Spark lays the trail from each end to the pad by its weighted search and routes the rest round it: a point of three ends or more routes its other ends to the kept trail. One point takes one edit: a second on the same point is `join_not_in_plan`. A `data-ends` on each trail's group of the picture holds its ends, as the edit's subject says them (`board D3 to TactileButton A`), because the steps move when a trail is kept. A `data-hole` on each pad circle of the back face (P1636) names the pad it draws, so a viewer finds each pad's place on the mirrored face from the picture and does no geometry; the front face's circles carry none. The join is held at those holes and the
rest of the plan is routed round them: a jumper that would end in a held hole takes the nearest free hole of its row, and `changed` names it.
`--svg` (P1491) adds `svg` and `view_box` to `data.scene`, drawn from the plan after the edit, or from the plan as it stands when the place check refuses the edit (an edit refused before any plan has no picture; 20 to 124 KB; the MCP server sets it on the preview tool, never a model, and leaves it out of Claude's text). A join is keyed by its ends, never by its step. What is kept is the holes: a moved wire keeps its holes, not its Wokwi bends (`route` is empty). Run with `--dry-run` first: it reads only, and `next[0]` is the
exact write, the same values with no `--dry-run` (`needs_yes` false). After a write, `next[0]` is `show-layout` (it reads the layout record, so its picture and data hold the edit at once, and
spark's MCP server serves it). On a breadboard `next[1]` is the build, which the MCP server does not serve, and `notes` says "show-layout
draws this edit already; the sheet's files (breadboard.md, breadboard.svg and the Wokwi diagram) are not rebuilt until the
build runs". On a perfboard no build draws the board (show-layout is all that draws it): `show-layout` is the only next step, there is no such note, and
the status line leaves out "the next build draws the sheet" (`SurfaceKind.rebuild_notes`). It plans twice, without and with the edit: 0.8 s on walk-c6 and on epaper, and 4.7 to 6.2 s with `--svg`, which makes each plan's scene once (P1573).

`data` holds `scene` (the scene above, with the edit when it stands, else the scene before), `edit` (the values),
`changed` (`{parts: [{id, before, after}], joins: [{step, ends, before, after, moved}]}`, the hole names of each part and join
that moves, each join found by its ends; `moved` is `holes` when the join's holes differ, and `way` when they are the same and the route that the picture draws is another, a row whose `before` and `after` are equal; a plain dry run compares holes alone, so every row says `holes`, and with `--svg` each plan's scene is made once and its wires are compared too, since a way alone costs 4 s more on walk-c6, P1573; a perfboard's join holds its whole trail in its holes, so it says `holes` only), `tell`, `written`, `ways_compared` (true with `--svg`, else false: without `--svg` a rerouted wire with the same holes is not listed), `history` (P1485: `{last, undo, redo}`, what `layout.py undo` and `redo` hold after this run; see Undo and redo) and `preview` (P1504; null unless the move stands and `--svg` drew both pictures). `preview` is what the viewer marks the move with on the finished board: `words` (the strip, P1593: a word of Python's, then one sentence for the person that Python writes from the edit and the tagged parts and joins, never the edit's `tell`, which is for Claude: "Preview: nothing is kept yet." on a dry run, "Kept. This move is now the layout." after a write and "Put back. This is now the layout." after a written `--clear`, then for example "TactileButton, pin A, moves to 16t.e, turned 90°. LedRed5mm and R1 move to fit, and 4 jumpers are rewired." and after a write "..., moved to 16t.e, ... moved to fit, and 4 jumpers were rewired." ("turned" only when that part's own turn changed, a turn to 0 included; a part that does not move "stays where it is", and a kept edit that moved nothing opens with "Nothing moved." and not "Kept. This move is now the layout." (the edit is kept, so it is not "Nothing changed"; a kept `--clear` that moved nothing keeps "Put back. This is now the layout.") (P1597); a turn that leaves the pin in its hole reads "LedRed5mm turns 180°, pin A stays in 18b.f." and after a write "turned 180°, pin A stayed in 18b.f."; a perfboard's joins are "trails", the surface kind's `join_noun`); a `--clear` says "TactileButton goes back to where spark placed it. LedRed5mm and R1 also move to fit."; no file path, the person's App has none to show), `written` (the edit is kept), `parts` (`[{id, tag, turned, before_box, after_box, ghost}]`, one per changed part, a box as `[x, y, w, h]` in the picture's units round the part's old or new holes, `ghost` the part's own group lifted from the picture before the edit, with no `data-part`, `data-pin` or `data-step`) and `joins` (`[{step, tag, way_before, way_after}]`, a way as a list of `[x, y]`; null for a join a side's plan draws no way of, as on a perfboard, P1589). A `tag` is a word of Python's: `moved` for the part or join you asked for, `moved to fit` for a part spark re-planned, `rewired` for a join whose holes moved, `re-routed` for one whose way alone did, `put back` for a `--clear`. Claude's text leaves `preview` out; the viewer draws it. A move stands when the place check keeps it, it adds no problem and it moves no
other kept part or join; `--clear` always stands. Only a move that stands is written. A pinned part, one that follows a part's row (R1 of the LED), keeps its far leg right of the followed leg whenever that fits, so one hole of the part's move does not turn it round (P1486); it goes left only where the right has no room.

`tell` is one sentence for Claude, ids only, the same bytes as the text view's line, and a second one when the edit moves more
than its own part or join (P1496): `Keep LedRed5mm, pin A, in hole 19b.f on breadboard, not turned. It also moves R1 and 1
jumper.` names each other part that moves (the first six, then `N more`) and counts the other joins whose holes moved, in the surface's word for a join (`jumper`, a perfboard's `trail`), those that end on the edited part
left out; a wire that keeps its holes and is only re-routed is not counted, so `--svg` does not change the tell. A move that moves nothing else has the one sentence, and clearing every part and join names none. The first sentence on a dry run is `Keep TactileButton, pin A, in
hole 50t.e on breadboard, turned 90.`, `I kept ... It also moved ...` after the write, `Put TactileButton back in spark's
place on breadboard.` or `Put every part and join on breadboard back in spark's place.` for a clear, `Keep the join board D3 to
TactileButton A in holes 20b.j and 32t.c on breadboard.` (`I kept ...` after the write) and `Put the join board D3 to TactileButton A back in spark's
place on breadboard.` for a join, and `null` when nothing stands. Claude does not know an edit until it reads `tell`; [Keep it] and [Not now] are the words of the editor's
screen ([P1397](https://github.com/xmejkal/spark/issues/2001)). `context` for the MCP App comes with P1412.

In Claude Desktop (stdio) and in claude.ai through a tunnel (Streamable HTTP, [the server's README](../../../servers/mcp/README.md)), spark's MCP server runs `show-layout` once with `svg` and shows the surface's picture (the sheet, or a perfboard's two faces) as an App; Claude's text is the envelope without `data.svg`, and the App gets the whole one. The tool's description, and the text of a call the viewer drew, say that the viewer shows the layout, so Claude knows that a picture is shown. Over MCP `project` is an absolute path or one that starts with `~` (the form that spark's answers show); a relative path is refused, and when the checkout the server runs from holds a folder of that name that holds `requirements.json`, the fix names its path ([the server](../../../servers/mcp/README.md)). The viewer draws only spark's own SVG vocabulary (`screens/src/svg_vocabulary.ts`: the elements and attributes that the renderers write, a link only to `#id` or an embedded png, jpeg or gif). A picture with any other element, attribute or namespace (a script, an iframe, an animation, an `on...` handler) is refused whole, and the shell's words (`data-unsafe`) show instead (the PO's D2 on #2139). The App's page also carries a content security policy that admits only its own inline script, by hash; the host's own default allows no nested frame. A preview that the place check refused (status `problems`) shows its findings, not a plan, and Claude's text then has no viewer sentence. A move that stands, a preview (`edit-layout-preview`) or a kept `edit-layout` (P1504), opens on the last step, the finished board, with the changes marked on that step only (the old place faint and boxed, the new place teal, a changed jumper amber on a white casing, each with the `tag` of `data.preview`) and a strip of its `words` above; the step line says "Preview · step 9 of 9" while a move that is not kept is shown, and plain "Step 9 of 9" after a write. Back still walks the steps and shows no marks. An unkept move keeps its strip and its line "Preview · step N of M" (P1594), and a kept one shows a plain line and no strip. A plain `show-layout` opens on step 1 with no strip. On a preview that is not kept, when the host can run a server tool, the App also shows one toggle, "Show the kept board" (P1592 #2265): a press runs `show-layout` with the `project` of the tool input and the move's own `surface` and shows the kept board with no marks, a press back shows the moved board again with no run, and each press tells Claude one line (the shell's `data-told-kept` or `data-told-move`, kept with the pick's line). The CLI has both views: `layout.py show --svg` (kept) and `layout.py edit --dry-run --svg` (moved). A box is the part's own drawing, which the App measures (the ghost for the old place, the live part for the new one); `before_box` and `after_box` are Python's fallback, round the part's holes. Because a kept move opens the viewer by itself, Claude need not call `show-layout` after a write to show it. The write's answer now draws both pictures and compares the ways, which costs about 5 s more on the e-paper board (0.8 s to 6 s, P1573's timings). The App lets a person pick a part (P1483): each part is a radio of one group, "Pick a part" (a click, Space or Enter picks, the arrows move between the parts and pick, a ring marks the pick). The pick is view state, never a record. It reaches Claude by `ui/update-model-context` with `Picked: <parts[].words>`, once per pick and an empty one when the pick is cleared (Back hides the part, or a new picture opens); "Tell Claude" sends the same line as a `ui/message`, and Copy puts it on the clipboard (the resource asks for `clipboardWrite`). A host that refuses the message makes the App say "Not sent, use Copy". Whether Claude Desktop takes `ui/update-model-context` from a local connector is unchecked until the PO's try. It serves `edit-layout` too, with the same `project` rule and no App, and its dry run as the tool `edit-layout-preview` (P1491): it reads only (`readOnlyHint` true, no `visibility` limit, no `dry_run` argument, the dry run is preset), its answer is `edit-layout`'s with `data.scene.svg` (Claude's text has no picture; the viewer draws it as the plan would stand, from `data.scene` (P1575 #2238), and the text of a call it drew starts with a sentence that says so), and its `next[0]` is the write. Two things are expected of the host, and the host enforces them, not spark's server, which serves any name in its allow-list to any caller: the client asks the person before the call (`readOnlyHint` false, so choose "Allow once", never "Always allow"), and the call is for Claude only (`_meta.ui.visibility` is `["model"]`, so the viewer should not be able to call it). Both are unchecked in Claude Desktop until the PO's try. After a kept move Claude calls `show-layout` again to draw it. The words of a result (`--dry-run`, `--part`) are the CLI's: over MCP the arguments of `edit-layout` are `dry_run`, `part`, `pin`, `hole`, `join` (a list of the ends), `holes` (a list) and `through` (a perfboard trail's pad). The App's drag of a perfboard trail (P1636) runs only where the host announces `serverTools`, and only in the Back face view: a trail is grabbed with the mouse or with the arrow keys and Enter, and each pad it rests on is one `edit-layout-preview` with `join` (the trail's ends) and `through` (the pad), run after 150 ms on a pad, one at a time. An allowed pad shows spark's words, and a drop on it draws the preview, still on the back face; a refused pad shows spark's own finding in red and a drop there springs back. The App sends the tool input's `project` and `trail_spacing`, writes nothing and writes no sentence. The drag of a breadboard (P1637) works the same on the last step only: a part is grabbed by one of its pins and a jumper by one of its ends, and each hole it rests on is one `edit-layout-preview` with `part`, `pin` and `hole`, or with `join` (the ends) and `holes` (the new hole first, then the other end's). A jumper's end snaps to any hole, and spark decides the row: a hole of another row is refused, in red, with spark's words. The App asks `show-layout` once for each project and surface with `holes: "all"` to know every hole (the scene holds only the taken ones). An allowed hole shows the preview's words in the readout (as on a perfboard), a refused one spark's finding (every hole of R1 is refused: "move the part R1 joins"). After each drop, once the answer is drawn, the App tells Claude one quiet line through `ui/update-model-context`: spark's `data.tell` for a drop that stands, the finding's words for a refused one. This holds for a perfboard trail's drop too. A run that could not run tells nothing, since its words would be the shell's. The readout at rest on the last step says how to move something (shell labels), and a pick's line ends with "Enter to move the picked part."; on an earlier step, Enter on a picked part says to go to the last step. The held part leaves a faint copy at its old place, and a jumper's dashed line runs from the end that stays. The keyboard path is the picker's: pick a part, Enter holds it by its first pin, an arrow moves it to the next hole within 45 degrees of that way (Shift five times), Enter drops it and Esc backs out; a jumper's end has no keyboard path yet. Keep waits on [P1577](https://github.com/xmejkal/spark/issues/2240).

Exit 1, `problems`: the place check's codes (`pin_off_hole`, `pin_off_group`, `hole_taken`, `group_shared`,
`left_of_bound`, `body_off_bounds`, `tall_row`, `no_free_hole_in_row`), `part_not_in_plan`, `pin_unknown`,
`hole_unknown`, `no_kept_edit` and `resistor_not_editable`; for a join `join_not_in_plan` (its `fix` lists the plan's joins),
`join_off_group` (the fix names the two rows the join joins and a free hole of each, such as `20b.j and 32t.a`), `jumper_holes` (not
two holes), `hole_taken` and `hole_unknown` again, and on a perfboard `through_one_pad` (not one pad, or `--holes`), on a breadboard `join_holes_not_through` (`--through`) and `no_trail_through` (no free way runs from both ends through the pad). Exit 2: `bad_argument` for a mix that is no part
move, no join move and no clear (a join of three ends too), and the three record codes. A part move that would leave a kept join
off its rows is refused with the fix "put the join ... back in spark's place first (--clear for that join), then move ...". Edits are claimed before spark's own parts, so a move loses a hole only to an
older edit.

A refusal of `edit-layout` says "this edit is refused and the layout record is unchanged:" and the fix, since an earlier
edit of the part stays kept. For `hole_unknown` the fix names the holes the surface takes (`Surface.hole_words`): on a breadboard the rows (`a` to `e` on the top half `t`, `f` to `j` on the
bottom half `b`), on a perfboard its pads ("the pads are a1 to z36: rows a to z from the top, columns 1 to 36"; a rail hole takes no pin, so no rail is named), and on a breadboard it ends with a hole that is free and that the plan keeps for the pin (the nearest in column to the
hole named, at most six tried; each try is a whole plan of the layout, so a refused `hole_unknown` plans up to seven times, `MOST_TRIES` in `breadboard_kind.py`; a perfboard names none, `SurfaceKind.holes_that_may_stand`): `... 18b.e is none; the rows are a to e on the top half t and f to j on the bottom half b;
18b.i is free and the plan keeps it for pin A`. A rebuild's note keeps "your layout edit is not kept, so spark placed
it:", which is true there.

## Undo and redo: `layout.py undo` and `layout.py redo`

```
python3 scripts/layout.py undo --project . --dry-run --json
python3 scripts/layout.py undo --project . --json
python3 scripts/layout.py redo --project . --json
```

`undo` (op `undo-layout-edit`, P1485) puts the surface (`--surface`, default `breadboard`) back as it was before its newest kept edit: a part move, a
join move or a `--clear` (a clear is one step, and undoing it brings back every part and join it put back). `redo` (op `redo-layout-edit`) puts the
edit that was undone last forward again. A new kept edit drops what was undone, so a redo after one has nothing to do. Each surface keeps its own history.
Run with `--dry-run` first: it reads only, and its `next` is the same call with no `--dry-run`. After a write the `next` is `show-layout`, and a breadboard's build step
when a rebuild is owed. `--trail-spacing`, `--track-routing` and `--svg` work as they do for `edit`.

The history lives in the layout record: `.spark/layout-edits.json` gains a top-level `history`, `{"SURFACE": {"past": [rows], "future": [rows]}}`, the newest
row last, at most 20 rows on each side (the oldest drops). A row is `{"label": ..., "state": ...}`: the `label` has the keys of the edit that was kept (`part`, `pin`, `hole`, `turn`, or `join` and `holes`,
or `clear` with the `part` or `join` put back) and the `state` is the surface's `parts` and `joins` to put back, in the record's own form. The record's `schema` stays 1;
the key is written only when a history is not empty, and an older spark reads the key as unknown (`layout_record_key_unknown`, exit 2). Only `edit-layout` pushes a row, and only
when it writes and the surface's parts or joins change; a dry run, a refused edit, a clear of nothing and the same move again push none. `add-surface` keeps the history as it is.

`data` holds `scene` (show-layout's, as the step leaves it; null with nothing to step through), `edit` (the keys of `edit-layout`'s `edit`, of the edit that was undone or redone; null with none), `changed` (as `edit-layout`'s),
`tell`, `written` and `history`: `{"last": "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned", "undo": 1, "redo": 0}`, where `last` is the words of the newest kept edit that can
still be undone (null with none) and `undo` and `redo` count the rows of each side. `edit-layout`'s `data` carries the same `history` block, as the file holds it after the run. `show-layout`'s does not (its data is the scene the viewer reads, [P1485](https://github.com/xmejkal/spark/issues/2114)'s App half adds it). `tell` is one sentence, ids and holes only: `Undo the kept edit on breadboard: LedRed5mm, pin A, in hole 19b.f, not turned.` on a dry run, `I undid ...` after
the write, and `Redo the edit on breadboard: ...` and `I redid ...`; a put-back reads `every part and join put back in spark's place`.

The restored layout is planned as `edit-layout` plans a proposal, and it is written only when each part and join edit it brings back still places and adds no difference or move not kept (the plan can change
between the edit and the undo): else the answer is the place check's finding (`hole_taken`, `hole_unknown`, ...), `written` false, and the history is unchanged. With nothing to undo, or to redo,
the answer is exit 1 with a problem `nothing_to_undo` or `nothing_to_redo`, `data.history` still filled, and nothing written. Exit 2: an unknown `--surface` and the record codes. The MCP server serves both as write tools for the model only (no App, no preview tool).

## `layout.py add`: add a perfboard

```
python3 scripts/layout.py add --project . --record dfrobot-fit0193 --dry-run --json
python3 scripts/layout.py show --project . --surface perfboard --holes all --json
```

`--record` is the id of the board's part record: the project's `parts/` folder, then your shelf, then spark's library
(a person with no such record gets `no_such_part`). Spark's library holds one board, `dfrobot-fit0193`
(DFRobot's ProtoBoard Pro, 100x75 mm, P1528), so a fresh install adds it with no record of its own; your shelf's or the
project's copy of the same id wins when you have one (`parts.py --list` shows each id's layer). Its `kind` must be `perfboard`, and its facts `hole_pitch_mm` and
`holes` (a `grid` of `columns`, `rows` and `first_mm`, and the `rails`) must be there. Its fact `board_colour` is optional (P1522): the first word of its value, `green` or `black`, picks the board's look. `--surface` is the new id, by default
`perfboard`. Run with `--dry-run` first: it reads only, and `next[0]` is the exact write (`needs_yes` false). After a write,
`next[0]` is `show-layout` of the new surface. A second run with the same board and id is ok and writes nothing
(`written` false). `data` holds `surface` (`{id, kind, record}`), `tell` (one sentence, ids only: `Add the board
dfrobot-fit0193 as the surface perfboard.` on a dry run, `I added ...` after) and `written`. Spark's MCP server serves it
as `add-surface`, with no App.

Exit 1, `problems`: `surface_taken`, when another entry or another kind's name (`breadboard`) holds the id; its fix asks
for another `--surface`. Exit 2, `unchecked`: `record_not_a_surface` (the record is no board spark can add; the fix names
the kinds), `no_hole_facts` (the record lacks the pitch or the grid; the fix names `parts.py --fact-set`), `no_such_part`,
a part record that breaks the contract, `layout_record_unreadable` and its two siblings, or `bad_argument` (no `--record`).

`show --surface perfboard` places each part of the build on the board's pads (P1359 S2): schema 1 as above, with `surface`
`{id, kind: perfboard, record: the board's id}`, `holes` the 936 pads `a1` to `z36` (rows `a` to `z` from the top, columns
1 to 36 from the left) and the 68 rail holes `+1` to `+34` and `-1` to `-34`, and `parts` one entry for each component of
the build, in the catalog's order (the dev board `board`, the modules, the resistors), each with its `turn` and its pins in
pads. A rail hole is a hole and takes no pin; each hole is its own `group`. The scale is the breadboard's, 9.6 px per 2.54 mm.
It needs the build: a project that is not built with `--keep` is refused as the breadboard's view is, with `not_built` (exit 2;
the board's record is read first, so a missing record is named first). `joins` holds the solder trails (below).
`steps` holds step 1, which says to lay the perfboard on the bench, then one step for each part in the order placed ("Put R1
on the perfboard, its pins on pads a22 and a28."), then one for each solder trail and each jumper. A part's pads read as runs (P1529): a line of three or more neighbouring pads is "a1 to n1", the others are named, "pads" comes once and "and" before the last ("pads a1 to n1 and a10 to r10", "pad l21" for one). Each part's `step` and each of its pins' `step` is that part's step.
Spark places a part by first fit: the first turn of 0, 90, 180 and 270 and the first pads, row by row, where every pin lies
on a free pad, the body lies on the board and a pitch (9.6 px) from the body of every part placed before it. A part that fits
nowhere stops the plan: exit 1, `problems`, `part_does_not_fit` (its subject is the part; the fix says to use a perfboard
with more room), with `holes`, `parts` and `joins` `null`. A part with no drawing stops it as the breadboard's does, exit 2,
`no_drawing_fact`; a pin the geometry does not know is `no_pin_position`. A body off the board or too near another is the one
`body_off_bounds` of the place check, on both kinds. With `--svg` the `view_box` and `svg` give both faces side by side (124 KB for
button-light on the FIT0193; the view box is `[-14, -24, 811.906, 321.465]`, the two faces and a row above them for their labels), each a `g[data-face="front"]` or `g[data-face="back"]` with its label ("Front face", "Back face, turned over"). Each face group (P1524) carries `role="group"`, an `aria-label` that is its label, and its face box, `data-box="left top width height"` in the same px as `view_box`: for the FIT0193 the front box `-14 -24 405.953 321.465` and the back box `391.953 -24 405.953 321.465`, which side by side are exactly the `view_box`. The front group comes first and the back group last, as contract. A viewer shows one face alone by setting the picture's `viewBox` to its box, with no geometry of its own; the App opens on both faces, and its faces control ("Both faces", "Front face", "Back face", shown only when two faces have a box) shows one. The back face is the board turned over like a page, mirrored left to right, column 1 at the right and the row letters at the right edge; the scene's `holes[].at` stay in front-face px. The board is drawn in the look its record's colour names (P1522): green, or black with a dark rim, dark holes and gold rings (`#17181a`, `#5c5646`, `#0b0c0e`). On a black board the front face also gives the board, and any part drawn from its record, a light outline (`#8E969E`, 0.3 mm, opacity 0.85) as a `rect` inside its `g.part`, after its picture and before its title; a part placed by its pins gets none, and nor does the back face. The front face has the board's body, a circle for each of the 1004 holes, the row letters, every fifth column number
and the rails' signs, each part's picture as its `g.part[data-part]` (a resistor at true scale by its pins, the others filling
Wokwi's box) and a dot on each pin with `data-part` and `data-pin`, each trail dashed and grey under the parts as a `g.trail[data-step]`, and each jumper dashed in its own colour (the breadboard palette's blue wire, `#1668c7`) after the trails as a `g.jumper[data-step]`. The back face has no part picture, so nothing covers a joint or a jumper. It has the same body, 1004 holes and marks, each trail as a silver trail as a `g.trail[data-step]` (P1530: a darker edge and a body 0.625 and 0.525 pitch wide, then one light line by the trail's kind, a thin highlight on a solder-only `bridge` and the tinned wire's line down the middle of a `bare-wire`, then a bead of solder, one `circle` of 0.33 pitch, on each of its pads in one group), a domed solder joint on each pin (a circle of 0.31 pitch with a dark rim, with `data-part` and `data-pin`; it has no mark of the pin's form yet, P1535). The beads and joints are painted by one radial gradient, which stands in the root's one `<defs>` under a drawn id (`picture-<12 hex>-solder`), so a bare board has no `<defs>`. Then each jumper whole as a `g.jumper[data-step]`: one blue arc (`path`, 0.3 pitch wide, round caps) with a silver tip (a stripped end, as wide as the wire) on each joint, so an end that lies under a module on the front face is seen. These two are the only elements with a `data-step`, and each join has one group on each face, so the viewer shows both together.

The trails (P1501): each point of the circuit is joined by trails along neighbouring pads, one `joins` entry for each connection
(a point of n ends has n-1), each with `kind`, `holes` from its start pad to the pad it meets, `ends` (the end it starts at and the end
that owns the pad it meets) and `step`, the step that says it ("Solder a trail on the back face from pad d14 (LED1 A) to pad f21
(R1 end 1), turning at pads d21."). Every join of a perfboard is on its back face, and the front face draws it faint and dashed, a trail grey and a jumper in its own colour, and the back face draws the join itself. The `kind` is
`bridge` for a signal trail of up to four pads (both end pads counted), solder only, and `bare-wire` for a longer one and for every
ground, power or unknown trail: its step adds "Lay a tinned wire under it.". Every pin pad of every part is blocked, the board's unused pins
included; a trail never takes another net's pad and weighs a pad beside one (P1523). The router tries the points in the
order of the permutations of the points' order, the first 120 of them (every order for five points or fewer, else only the
orders that vary the last five points; the same input gives the same answer), keeps the order of the lowest score
(P1523: the connections left open, then the weight of its trails) and, on a tie, the earlier. Each trail is the best path of a weighted search (`JoinWeights`: a pad 10, a bend 8, a pad beside another net's trail 40, beside a pin of another net 15), so a trail takes few bends and keeps one free pad from another net where it can; a step names each tight pad that is left ("Pad d11 sits next to the board GND trail at d12: solder it small and check for a bridge.") and each part a trail runs under ("It runs under board."). A trail's `tight` lists each such pad as `{hole, beside_hole}`: a middle pad one pitch, straight, from a middle pad of another net's trail, each pair once, at the trail with the later step. A route takes about 0.3 to 0.4 s for four points and stops starting new orders after 200,000 states. Then the same-pins check runs on the trails and the contacts of the parts: a connection
that the trails cannot make is one more join of kind `jumper` (P1502): an insulated wire on the back face, from the joint at the
pin pad of the open end to the joint at the nearest pin pad of an end that the point already holds (never a trail's pad), `holes`
the two pads, `ends` the two ends, and its step says it ("Solder an insulated wire on the back face from the joint at pad d14 (LED1 A)
to the joint at pad f21 (R1 end 1)."). It always exists, so no connection stays open, and `joined_to_other` or `joined_to_unused` would be a fault of the router. Exit 0 means the parts are placed
and the trails join the points. The answer holds a `tight_pads` note when a trail leaves a tight pad ("4 tight pads, in steps 8 and 10: ..."), and six `assumptions` (seven when the board is drawn green because its record states no `board_colour`, one spark cannot read, or one it has no look for): the pad kind and the rails' copper are not
stated, a resistor's legs are bent to Wokwi's span of 6 pitches, a body's size is its drawing's box, not measured, a trail keeps one free pad from another net's trail where it can and a step names each tight pad that it cannot, that no blob of solder bridges two pads is not checked, and the bridge and bare-wire rule.
`--trail-spacing close|one-free-pad|strict` (a perfboard's setting `perfboard-trail-spacing`, for this run only: nothing is written to the layout record) picks how far trails keep from another net: `strict` never lets a pad lie beside another net's trail or pin, and when it leaves a connection to a jumper a `trail_spacing` note says how many and how long the trails are (its jumper not counted). `edit-layout` takes it too and repeats it in its next steps; it plans twice, so on a perfboard it takes about 0.85 s (show-layout about 0.4 s; measured on button-light after the speed step). A breadboard refuses the flag (`bad_argument`, exit 2), never ignores it.
`--track-routing rail-crossing|one-pass|bus-together` (a breadboard's setting `breadboard-track-routing`, for this run only: nothing is written) picks how the drawn wire runs. `rail-crossing` (the default, the PO's decision of 2026-12-03, P1559) lets a run along the rail hole's column pass straight over the other rail's hole in that column (never a hole that another wire ends in), with no mark on it: on the walk wire 8 goes from 4 bends to 0 and the picture has 50 bends in all, not 54. `one-pass` never passes over a rail's hole and stays as the way back. `bus-together` (P1587) is `rail-crossing` with two added costs: a cell of a bus wire, a signal wire between the same two parts (two or more, not the records' `bus` of spi, i2c or i2s), costs more when no wire of its bus runs one pitch beside it, and a cell of a power or ground wire costs more inside the box of a bus's ends. The picture groups a bus and keeps power and ground out of its way where the board has room; it draws the same holes, parts, joins and steps, and a project with no bus draws as `rail-crossing` does. It is not the default: the PO decides that after he sees both pictures. The sheet follows the default: `breadboard.svg`, the Wokwi diagram and the build draw `rail-crossing`, so `--track-routing one-pass` draws a picture that differs from `breadboard.svg`. `edit-layout` takes it too and repeats it in its next steps. A perfboard refuses it (`bad_argument`, exit 2), as a breadboard refuses `--trail-spacing`.
A point with a supply from off the board stops the plan with `not_drawn_yet` (exit 2).

A perfboard keeps a part edit (P1527): `edit-layout --surface perfboard --part TactileButton --pin A --hole k20` holds the part with pin `A` on pad `k20`, any part
and a resistor too, and the planner places the rest around it and routes the trails around it: on button-light the LED goes to d14 and d15, R1 to a18 and a24, and the five
connections are joined (four bare wires and one jumper) with the same-pins check passing. The edit goes through the one place check: a refused edit is `kept` false
in `edits` with its own code (`hole_taken` "k20 holds TactileButton A", `body_off_bounds` when its body lies off the board or within one pitch of a body kept before it,
`pin_off_hole`, `hole_unknown` (a rail hole too: its fix says a rail hole takes no pin), `pin_unknown`, `part_not_in_plan`), and first fit places the part (show-layout's exit stays 0, and its `notes` hold one entry for each edit not kept, with that code and the sentence "your layout edit is not kept, so spark placed it: ..."); `edit-layout` refuses it with that code and writes
nothing. Edits are claimed in the record's order, before spark's own parts, so an edit loses a pad only to an earlier one. An edit that leaves no room stops the plan (`part_does_not_fit`,
exit 1, `edits[].kept` null, no fresh plan in its place): the fix of show-layout names the kept parts ("or put one of the kept parts back in spark's place with layout.py edit --clear --part ID (kept: TactileButton)"), and
`edit-layout` refuses such a move before the write ("pick another place for TactileButton: the board has no room with it kept there"). A join edit on a perfboard is a trail held through one pad (P1552, `edit-layout --join ENDS --through PAD`): on button-light, the D3 trail through `e11` is kept (`join_edits[].kept` true, the same-pins check passes and the other four connections are joined), and a taken pad, a rail hole or a pad that no free way reaches from both ends is a note with its code (`hole_taken`, `hole_unknown`, `no_trail_through`) and first fit lays the trail. A plan that stopped runs no router, so its join edits have `kept` null and no refusal of their own. A `tight_pads` or `trail_spacing` note is no move not kept
(`SurfaceKind.moves_not_kept` is none on a perfboard), so it never refuses a move. A resistor's id is its order in the circuit, so after the circuit changes an edit of R1 can hold another resistor. A perfboard entry in the record does not stop the
breadboard build. A board whose record is gone or broken is refused by that record's own code, never a crash.
