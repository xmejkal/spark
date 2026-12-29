# The breadboard codes, for AI agents

Part of [the scripts](scripts.md). When `breadboard.py` does not write a drawing, the sheet and stderr say
`breadboard.json not written:` and why. Its `code` in `kept`:

| code | subject | next step |
| --- | --- | --- |
| `no_header_fact` | the field the record lacks | research that field of the board's or the module's record (`physical.header`, `width_mm`, `body_mm`, `header_order`). Never guess it |
| `header_disagrees` | the field that does not fit | read that field of the record against its source and fix the record |
| `no_doubtful_pad_fact` | none | research `physical.header.doubtful_pads` of the board file: the pads whose net is in doubt. Write `[]` when none is doubtful, after checking. A `null` or an absent key is refused. Never guess it |
| `ground_not_one` | the ground pads left | no ground pad is left once the doubtful ones are out, or a ground pad of `power_pads` is no pad of the header. Fix `power_pads` or `doubtful_pads` from the board's schematic. With several good ground pads the drawing wires `GND` to the first one in `power_pads` |
| `duplicate_pad_label` | the label | fix `header_order` of the record |
| `no_hole_left` | the part or the end | the part does not fit with a free hole beside each pin, or a jumper finds no free row. A module's body covers the holes under it too. No command picks another breadboard yet: report it with the project's steps, and never drop a part the person picked. The sheet's steps stay right |
| `join_no_way` | the jumper's two ends | the router finds no way around the parts for that jumper, even with the undrawn jumpers routed first (P1717), so the sheet does not draw it (P1513, P1617). The fix is below the table |
| `power_joined_to_ground` | none: the sentence names both pins | one point joins a ground pin and a pin on another rail: wired, it shorts that supply, so no sheet is written. Decide which named pin is wrong, the ground pin or the other, and correct its rail in its record (`power[].rail`, `power_pads`), then build again. Never wire such a sheet |
| `power_rails_joined` | none: the sentence names both pins and both rails | one point joins pins on two power rails that name two nets (`5v` and `motor`): wired, it shorts them, so no sheet is written. Set `parts[].rails` in requirements.json for the wrong pin, or give both pins one rail name if they are one supply, then build again. Never wire such a sheet |
| `no_drawing_fact` | the part | the record has no Wokwi part and no `physical` block. The entry's `record` names it and `fix` says `research.py --part <id> --project .`, which asks for `physical.header`. Never guess it |
| `no_wokwi_pin` | the end | research the part's `simulation.wokwi.pins`, or a board's `wokwi_pin_naming`. A step to a doubtful pad (GND1 or GND3 of the FireBeetle) finds no pin: wire the pad the sheet names |
| `row_full`, `not_drawn_yet` | the row; the rail, the supply or the resistor | `row_full`: too many steps join one pin. Report it with the project's steps. `not_drawn_yet`: spark draws no unsigned rail, no third mark of one sign, no off-board supply and no resistor with both legs in rows. `expected` is `true`. Do not retry: tell the person to wire it from the sheet's steps |
| `no_pin_position`, `planner_fault` | the Wokwi type; the hole, the part or the end | `no_pin_position`: first make sure that the record's `simulation.wokwi.pins` names pins that Wokwi has, then report it. `planner_fault`: a fault in spark's planner. Report it. Do not retry |
| `no_wokwi_part` | none | none. It is by design, and `expected` is `true`. Do not retry. The `why` names each drawn part that Wokwi has no part for, the board or a module: `Wokwi has no part for the board and e-paper` |
| `file_unusable` | none | the file system refused to write this drawing. Fix the path, the folder or the permissions that `why` names, then build again. The drawings written before it stay, and so does an earlier `breadboard.json` that holds parts (the person's moves), which may then disagree with the new sheet (P1725) |

`join_no_way`: show-layout reports it as a problem and `edit-layout` refuses a move that adds one. A jumper that was already undrawn is no reason to refuse another edit: the edit stands and its `tell` says "The plan still holds a problem: ..." (P1662), and a preview that leaves one carries no fingerprint, so Keep waits for a fixing edit. The scene's `undrawn` (with `--svg`) says under the picture that the step still gives its two holes. The sentence says the step, the jumper's two ends and, when a part lies across the way between them, that part. The fix is in the finding: with a part named, move it away from the jumper's row or put a pin in another row; with none named, put a pin of the jumper in another row.

## The board's look and the space between parts

`breadboard.svg` shows the breadboard as the README's old wiring page did (P953): a white page, the board in its
`palette` (the colours and sizes in `data/breadboards.json`), the gap between rows e and f as a band, four rails with
their + and - signs, the letters a to j and the column numbers. On spark's 63-column board each part's body (its *body
box*) keeps 4 free columns (`body_gap_columns`) from the body before it. When the board is too full, the part goes
closer, the layout names it in `crowded`, and the sheet says once "The parts are closer than 4 columns because the
breadboard is full." That line is no failure: the drawing is right. A module with one row of pins whose body would reach
across the gap sits in the outermost row, so its body hangs off the board's edge. Wokwi's half board keeps the layout
Wokwi was shown.

Each wire in the picture goes around the parts, never over a part's body (P953): out of its hole along the column,
then only on tracks half a pitch between the rows and columns of holes, with at most 4 bends, one pitch from the wire
beside it, and across another only at a right angle. It keeps off the track spots closer than `TrackWeights`' end clearance (5.8 px) to another wire's end, where the picture
draws it, because a wire there would touch the end's dot. It also keeps off the 2 spots along that end's column. On
the grid, these are the 4 spots beside the end, and a turn at a diagonal spot is allowed. Off the grid, a diagonal spot
that close is kept too. A crossing stays a pitch from every end, also from a rail end off the grid. A
wire that needs more bends to get around is drawn dashed, may pass beside another wire's end on its last try, and
the note under the picture names it ("wire 7 bends more than 4 times to go around the parts and is drawn dashed"); a
wire with no way at all is not drawn, and the note says so. The steps and their holes are the same either way.
A wire leaves its hole half a pitch up or down its column, so the planner passes over a hole with a part's body over
both of those points and takes the next free hole of the same row (P1506); when every free hole of the row is walled in
so, the first is taken and the wire may find no way.

## Power and ground on the rails

Power and ground go through the rails, on every board (P953). A point that carries power (a record gives one of its ends
a rail other than ground) goes on a + rail, and a point that carries ground on a - rail. The first end's step says `a
free + rail. Mark it 3V3`, and each other end gets its own jumper to `the 3V3 rail`. The point's line ends with `— power:
join board 3V3 to a + rail and the other ends to that rail`. The drawing puts a mark on the rail of its sign with the
shortest wires (on a tie, the side of the board that holds most of its ends, then its first end's side), and a second mark of that
sign on the other rail (`spark/breadboard/rails.py`). Three marks of one sign and a rail with no sign (a signal point with more ends than
a row holds) are `not_drawn_yet`. A resistor leg on a rail goes in a free row close to the row of its other end. Its
step says the jumper from that row to the rail. Its holes give the leg's hole, then the jumper's two holes, `d39, then
from a39 to top + rail, hole 32` (P960). The wiring record keeps that step as kind `rail leg`. A rebuild that adds it
says the same words. A leg that sat in a free row before P953 stays there, and only its jumper to the rail is new. A
resistor covers the holes between its legs, so no other leg or jumper lands under its body. Each rail jumper takes the free rail hole nearest its end that no part's body covers, and the step names it
`bottom + rail, hole 5`. No jumper joins the top and bottom rails. A rebuild's line that marks a rail says its sign,
`a free - rail, which you mark GND`. A record from before P953 has no sign, and its line keeps `a free rail`.

Four named rules pick where a wire ends, before it is drawn around the parts (`spark/breadboard/short_wires.py`), so that wires stay
short. "Rail first": power and ground meet on a rail. "Near side": a part goes on the side of the gap where the board's pins that it is
wired to are, when it fits there. "Nearest rail": see above. "Nearest ground pin": a board whose record has more than one ground pin
that is not doubtful uses the one with the shortest wires, and a line of the sheet names it. The rules never cost a person what they
have: Spark lays a board that is wired already (the wiring record) or changed (moves and layout edits) in the way that keeps the most of it,
and a board that the rules find no room for as before them (`planned_layout.plan_once`).

## The pills and the wire colours

In `breadboard.svg` each jumper carries one pill (P953): its step's number in a white disc, then the two pads it joins,
the board's last (`6  CS to D3`), or the pad and its rail's sign (`3  3V3 to + rail`). The words are each end's `label`:
the board's printed label, the part's printed name, or a resistor's `R1 end 1`. A pill lies on its wire's longest run
across, else on its longest run along a column (turned), else beside a stub into a rail or past its end, else across at
the nearest free place within three pitches of its wire (P1512). On a run or beside a stub it touches no part's body, end dot,
other wire, other pill, letter, number or rail sign; at that nearest place it can lie over a letter, number or rail sign, and
it never touches a body, end dot, other wire or other pill. A pill never lies on a hole of a rail its wire does not end in (P2056): when no place off them lies within three pitches of its wire, it looks again within nine (P2124), and only when still none is free it keeps the place it would have had, is not `free`, and the sheet draws it there, over that rail, like any other pill. It sits in its jumper's `data-step` group. A part's caption has the
same last place, within nine pitches of its body, and never touches a wire. It keeps off every rail hole (P1955, #2784) and lies on a rail line only when no clear place is left, then its `free` is False (it is True for any caption that meets neither); inside the board's outline when the board has a record. Each wire is drawn in the hex of its colour word from `palette.wires` in `data/breadboards.json`,
each at least 4.5:1 with white; the sheet and Wokwi keep the word (cyan is drawn `#0b7fa8`).

## The labels, the captions and the note

A pad's label says the word the steps say for it (`circuit_ends.pad_word`, P953): `GND1` and `GND2` read `GND`, `NC3`
reads `NC` in a muted grey, and `3V3_2` stays `3V3_2`, as the steps say it. A used pad's label is bold yellow, a free
one dim, each with a thin dark outline. Every turned text reads bottom to top: a label's turn plus its part's is 0 or
-90. Each part has one caption outside its body (`class="caption"`): its record's `name` up to the first comma
(`DFRobot FireBeetle 2 ESP32-C6`), or, with no name, its id in grey. It sits above the body, else below it, at the
body's left edge, moving out a pitch at a time (up to 9) before it slides along the body, until no body, wire, end dot,
pill, mark or other caption is in its box. The captions, and a perfboard's part labels, are drawn hidden
(`opacity="0"`): the viewer's "Part names" button shows them (the PO, 2026-12-26). The note under the picture has one line per part with a fact not verified
(`class="note"`), named as its caption is, so a record id only where the record has no name: `MH-ET LIVE 2.9 Inch
E-paper Module: pads and header side not verified.`, then the part picture's own note, then the wires' line.

## A part's picture

`parts.py --picture-frame <id> [--project .]` prints the frame a part's picture is drawn on
([P946](https://github.com/xmejkal/spark/issues/1349)): an SVG in mm of the outline and the pads, with each pad's ring
and label in a `data-guide` group. It writes nothing. Draw the part on it in the real part's colours, with its main
parts at their places and no glow or shadow, take the guide group out, and keep it: `parts.py --keep-picture FILE
--part <id> --made-by WORD --likeness exact|near|rough --credit LINE --project . --dry-run` first. It keeps the file
in the store and names it in the record's `documents` and `pictures.breadboard-top` in one write, or keeps
nothing. `--part` is a part's record or a board's (a board's is found as `--features-set` finds it, and spark's library
board is `library_record`: copy it into the project's `boards/` first). `verified` follows the frame's size fact (`body_mm.verified`). The next build draws it, with spark's pads
and labels over it: the build asks the makers in the order `picture_makers.BUILD_MAKERS` (the kept picture, then
spark's drawing of the part's family, then of the measured features, below), else no picture: the part is drawn as a dashed box of its own size with the words "no top view" (`NoPicture`, P1450 L4), and its line of the note
names the next command, `<part>: no top view (<the field or command that gives one>)`, with the name the sheet shows the part by. A long line of the note wraps at the width of the board. The box is lightly filled with the page's colour, so its words read over the holes. spark has no icon for a part. A kept file is read from the
person's store, then from spark's own `data/sources/<sha256>/<file>` (the FireBeetle 2 ESP32-S3's top view is there).

A picture that holds its pins is placed by them ([P1450](https://github.com/xmejkal/spark/issues/2075)): at true scale, 96
px to the inch, its pins' mean on the mean of the part's holes and turned with the part, where a picture with none fills
Wokwi's box. A kept picture's pins are its record's frame pins. They must be the part's hole names, and each lies within
1 mm of its hole once placed, else the part gets the no-top-view box and the note `<part>: picture not shown (<why>)`. The
makers are asked for every part. A kept picture on a record with no frame reads `<part>: kept picture not shown (the
record has no frame; the record names no family; the record holds no measured features)`.

A part of a family is drawn by `FamilyPictureMaker` ([P1467](https://github.com/xmejkal/spark/issues/2093)), from the cited facts
of `data/part-families.json`. A part whose record names its `family` (`{id, parameters}`) is drawn by it, and a circuit's resistor, which has no
record, gives its ohms (the part's
`attrs.value`), so it is drawn at true size as a Yageo CFR-25, 1/4 W carbon film resistor: its body 6.3 x 2.4 mm, its leads on
its two holes six holes apart, and the four bands of its ohms in the datasheet's colours, the tolerance band gold (5 %)
last. The circuit names no wattage or tolerance, so the 1/4 W and the gold band are assumed, and the picture's credit says
so. Each band has a thin dark outline, a convention of the family file, so that the gold shows on the body. A value of three
figures or more gets no top view.

A record that names its `family` is drawn by it. The repository's red LED (`led-red-5mm`, `{"id": "led-round-5mm", "parameters":
{"lens_color": "red"}}`) is drawn as a Kingbright L-7113ID: its flange 5.9 mm across with its flat on the cathode side, its lens
5.0 mm with a radial gradient, and its two 0.5 mm leads 2.54 mm apart, each on its hole. The flat's side is read off the
datasheet's end view and is marked unverified in the family file: check it on the part. The drawing's pins are `A` and `K`, and
the maker renames them by the record's own Wokwi pin map (`K` is Wokwi's `C`). A record with no `family`, or a broken one, is
declined with "the record names no family", and a `lens_color` the family cannot draw is declined with the drawing's sentence: the
part gets the no-top-view box. The record's `family` is checked by `validate`: its id must be a family of the file, and its parameters
the ones the family names.

The repository's button (`tactile-button`, family `tactile-button-6mm`, no parameter) is drawn as an Omron B3F-1000, though its record
names no maker (its `//family` line says so): the body 6 mm square with four corner dimples, an ivory plunger 3.5 mm across and four
0.7 mm terminals, 6.5 mm by 4.5 mm apart. The build sets its legs in holes 7.62 mm by 5.08 mm apart, so each leg lies 0.63 mm
inside its hole, as a real one bends into them. The drawing's pins are the datasheet's terminals `1` to `4`: the record's
`simulation.wokwi.picture_pin_names` names the Wokwi pin of each (`4` is `1.l`, `3` is `1.r`, `2` is `2.l`, `1` is `2.r`, the pairs 4-3
and 2-1 joined), and the maker renames the picture's pins by the record's Wokwi `pins` and then by it. A name that is not a string
is ignored, and a mirror of the map is refused by the 1 mm rule (the part gets the no-top-view box).

To see what the build will draw for a part before it builds, run `parts.py --make-picture <id> --project .`: it asks the same
makers in the same order, holds the picture's pins to the part's holes by the same 1 mm rule (the part placed alone on an empty
breadboard, as the build's first fit places it), and prints the SVG alone, so `> part.svg` writes it. For a family with no record,
run `parts.py --make-picture --family <id> --parameter KEY=VALUE`, for example `--family resistor-axial-quarter-watt --parameter
ohms=330`; an unknown family lists the families and their parameters. With `--json`, `pins_on_holes` says whether the pins were
checked (`true`, `false`, or `null` for a family with no Wokwi part (only the resistor family has one, so its picture is checked), a picture with no pins and a board or a module drawn from its own
record: no check, and no pass), and `declines` says why each maker that did not answer did not. A picture the build would refuse
gives `svg` null and the code `no_picture`. A family that is not in `data/part-families.json` gives `no_such_family`.

`--make-picture` answers `data` with `svg` (one whole SVG file in mm, also the whole text output), `view_box` (`[x, y, W, H]`), `pins`
(`{name: [x, y]}` in the picture's mm, or null), `pins_on_holes`, `made_by`, `likeness`, `credit`, `declines` (`[{maker, reason,
missing}]`, the makers that declined before the one that answered) and `families`. `pins_on_holes` is `true` when spark placed the
part alone as the build does and the pins sit on its holes, `false` when they do not (the build would draw the no-top-view box, so `svg` is
null), and `null` when nothing was checked: it is no pass. With no picture the status is `problems` (exit 1) with one `no_picture` item
whose `fix` is the first `missing` entry. An unknown `--family` is `no_such_family`, and `families` then lists `[{id, title,
parameters}]` (the parameters' words carry the unit); it is null otherwise. A record that lacks a field of its frame is a problem with
the error's code and no `data`, an unknown part is `no_such_part`, and a bad argument (a PART and a `--family` together or neither, a
`--parameter` without `--family` or without `KEY=VALUE`, a key twice, `--family` with a `--maker` other than `family`) is
`bad_argument`, exit 2. It writes nothing.

A part's picture is checked by `picture_check.PictureCheck`
against the part's frame before `parts.py --keep-picture` keeps it, and again before the build draws it. Each problem
names its code and the element, as a path from the root: `svg/g[0]/image[0]`. A refused picture is not kept. A kept
picture that is refused at the build is drawn as the no-top-view box, with a note under the drawing:
`<part>: kept picture not shown (<why>)`. Draw the picture again in the frame (`parts.py --picture-frame <id>`) and keep it again.

| code | the picture breaks this rule |
| --- | --- |
| `picture_not_svg` | its bytes are UTF-8, parse, hold no DOCTYPE and no entity, and its root is an `svg` |
| `picture_view_box` | its `viewBox` is `0 0 W H`, with W and H the frame's size in mm, within 0.1 mm |
| `picture_element` | each element is a plain shape (as the page's), an `image` or a gradient (`defs`, `linearGradient`, `radialGradient`, `stop`), and none stands inside a `title` |
| `picture_attribute` | each attribute is one a picture holds (an `id` on a gradient only, `offset`, `stop-color` and `stop-opacity` on a `stop`; no `style`, no handler), and no value holds `url(`, `http` or the like but a `fill` or `stroke` that is exactly `url(#id)` of the picture's own gradient |
| `picture_link` | the one link is a JPEG embedded as base64 on an `image` (`href`, never `xlink:href`); no text holds a web address |
| `picture_jpeg` | an embedded JPEG is a whole JPEG with no APP1 segment (EXIF, which can say where a photo was taken) |
| `picture_guide_left` | the frame's guide group (`data-guide`) is left out: the pads are spark's to draw |
| `picture_pad_label` | no text is a pad's printed label: spark draws the labels over the picture |
| `picture_too_big` | at most 250000 bytes with no embedded JPEG, 400000 with one |

## A board's top view and drawing

`parts.py --find-documents <board> --project .` ([P952](https://github.com/xmejkal/spark/issues/1358)) finds a DFRobot
board's top view and dimension drawing on the maker's wiki page by its `sku`, keeps them in the person's store and lists
them in the board's `documents`. It draws nothing and writes no `pictures` block. The top view is the first picture in
the page's "Board Overview" section, and the drawing is the document that the page names "Dimension". A drawing in a
zip is listed with `kept: false`. A file that the record keeps already is not fetched again. The run reaches the
network, so Claude Code asks before it runs. spark does not check that the picture shows your board's revision: look
at it before you measure it.

| code | what the run did not find | next |
| --- | --- | --- |
| `no_vendor_finder` | a page: the board's `vendor` and `sources` name no DFRobot page | the photo step: `/spark:identify`, then `--features-set` |
| `no_sku` | the page's address: the board has no `sku` | write the `sku`, then run again |
| `no_top_view` | a picture in the page's "Board Overview" section | the photo step |
| `no_dimension_drawing` | a document on dfrobot.com that the page names "Dimension" | keep a drawing from another page with `parts.py --keep` |
| `no_picture` | a picture of the part that the build would draw: each maker declined, or the picture's pins do not sit on the part's holes (`parts.py --make-picture`) | read `declines`; each maker's `missing` entry says what it lacks |
| `no_such_family` | a family of that id in `data/part-families.json` (`parts.py --make-picture --family`) | one of the ids in `data.families` |

## A model's check

`parts.py --show-model PART --project .` ([the facts](json.md)) says `model_refused` when the kept 3D model or its seat breaks a rule of `sourcing/kept_model.py`; the sentence names the rule. The fix is the builder's: write the model and its seat again. No agent edits `models` by hand.

| code | the rule it names | what to do |
| --- | --- | --- |
| `model_refused` | a `models.rough` block, a kept file of at most 524,288 bytes that is a binary glTF 2 with no link and no picture, the counted triangles, a seat of the file's sha256 with a box that fits the outline | read the sentence, then the builder writes the model and its seat again |

## A board's measured features

A board's main features can be measured on the maker's top view and drawn in their real colours
([P956](https://github.com/xmejkal/spark/issues/1362)): the chips, the USB socket, the buttons, the LEDs, the battery
socket, the display connector, the crystal, the inductors, the groups of small resistors and capacitors, the mounting
holes and the silkscreen words that name no pad. Boards only in this version.

1. Keep the maker's top view in the record's `documents`: `parts.py --find-documents` for a DFRobot board (above). It
   must be a component-side top view, never a mirrored one.
2. Look at the picture and write a features file in its pixels: `{picture: {document, outline_px: [left, top, right,
   bottom], usb_edge}, measured_by, colour, anchors: [{pad, x_px, y_px}], features: [{name, kind, x_px, y_px, w_px,
   h_px, colour}]}`. `outline_px` is the PCB's outline in the picture. `usb_edge` is the picture's edge (`top`,
   `bottom`, `left` or `right`) where the USB socket is. Give two anchors or more at pads that are half the board apart.
   An anchor names its pad by the record's label (`RX`, not the silkscreen's `17`). A colour is `#rrggbb` in lower case,
   read off the picture. The kinds are `chip` (with `leads`: `four`, `top-bottom`, `left-right` or `none`), `usb`,
   `button`, `led`, `jst`, `fpc` and `passives` (with `count`, 2 by default, at most 64), `connector`, `crystal`, `inductor`,
   `hole` and `label` (with `text`, at most 24 characters). The file's order is the drawing's order, labels last.
   Leave out a silkscreen word that is a pad's label: spark draws those.
3. `parts.py --features-set FILE --part <board> --project . --dry-run`, then without `--dry-run`. Spark scales each
   axis by the outline and turns the picture so that the USB end is at the bottom. It never mirrors. It writes
   `physical.features` in mm in the board's frame and `physical.colour`, each with its source and `verified` false, and
   replaces the old ones whole. Its answer gives each anchor's offset from its pad.
4. Build. The build asks the kept picture first, then spark's drawing of the features (`features_picture`), then
   the no-top-view box. A record whose features cannot be drawn gets the box, with a note under the drawing:
   `<board>: measured features not shown (<why>)`.

Only the pads and the mounting holes can be checked against the maker's dimension drawing, through the record. A
mirrored or wrongly scaled picture fails at the anchors. A chip or a socket is checked only against the outline and the
pads, so a wrong place that is near no pad passes, and no check can tell a bad measurement from a real part beside a
pad. Look at the drawing next to the maker's picture, and let the person judge it by eye.

| code | the features break this rule |
| --- | --- |
| `feature_outside` | a box lies more than 0.5 mm past the outline (a box up to 0.5 mm past is pulled back inside); a `usb` box may hang up to 2 mm past the USB edge, and is drawn there |
| `feature_over_pad` | a box covers part of a pad's circle (`physical.header.pad_mm`, else 1.5 mm across) |
| `feature_off_drawing` | an anchor lies more than 0.5 mm from its pad; or a `hole` lies more than 0.5 mm from the nearest place that `physical.mounting_holes` gives, its width and height differ by more than 0.5 mm, or its width differs from `mounting_holes.diameter_mm` by more than 0.5 mm |
| `feature_no_anchor` | fewer than two anchors at pads half the board apart, or an anchor that names no pad |
| `feature_pad_label` | a label's text is a pad's label, which spark draws, or holds a web address (`http` or `www.`) |
| `feature_unreadable` | the features file is no JSON, lacks a field, or names a picture that the record's `documents` do not hold |

## A board's joined pads

A board record may say which pads its maker's schematic joins inside the board ([P962](https://github.com/xmejkal/spark/issues/1380)), as `physical.header.joined_pads`: a fact whose value is a list of groups of pad keys, such as `[["3V3", "3V3_2"], ["GND1", "GND2"]]`. It lists every group the schematic shows, not the power pads only. `source` names the document, its sha256 and page, and `cites` (optional) names an entry of the record's `documents` that is not marked `kept: false`. Spark does not check the store for the file. The field is optional, and a board with no field behaves as before. The pin assigner reads it ([P971](https://github.com/xmejkal/spark/issues/1392)): it gives one group to one signal at most, and refuses a second one with `pin_taken`, naming the group. The steps read it too ([P1009](https://github.com/xmejkal/spark/issues/1468)). A point that holds two pads of one group runs one jumper, from the group's first pad by name, and its step names the others: `board 3V3 (joined to 3V3_2 inside the board)`. The drawing draws that one jumper. No other check reads it yet. `boards.py --validate` refuses a broken field. Write it with a dry run first:

```
parts.py --fact-set '<board id>' joined-pads.json --project . --dry-run
```

`joined-pads.json` is `{"joined_pads": {"value": [[...]], "verified": false, "source": "...", "why_it_matters": "...", "cites": {"document": "...", "at": "..."}}}`. Write `verified: true` only for a meter reading on the bench. A doubtful pad (`doubtful_pads`) is in no group.
