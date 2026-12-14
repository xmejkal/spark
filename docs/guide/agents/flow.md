# Where a project stands, for AI agents

Part of the [guide for AI agents](../agents.md). `flow.py show` says where a project stands, phase by phase
([P825](https://github.com/xmejkal/spark/issues/1183)). The phases go from the idea to the deploy. It reads the project's
files and the store, and writes nothing. `flow.py` with no verb shows too. `flow.py page` writes the same phases as a page ([below](#the-page)).
`flow.py run-request` runs the step the page asked for ([a page request](#a-page-request)). `show`'s `next` holds the
step to take now ([the next step](#the-next-step)).

```sh
python3 "$CLAUDE_PLUGIN_ROOT/scripts/flow.py" show --project . --json
```

With `--json` it prints the envelope, as `parts.py` does, with `tool` `flow` and `op` `show-flow`. Its `data` is one reading of the flow (`reading_of`, [P1060](https://github.com/xmejkal/spark/issues/1558)), the one `flow.py page` draws, in nine keys:

- `name`, `title`, `stamp` and `artifact` (P1060): the project folder's name; the page's title, which names the published Artifact; `stamp.newest`, the newest change time of the fingerprint's three files (`null` with none), the page's `data-written`; the id of the Artifact the page is published as, from `.spark/page.json` (`null` with none kept, or an id that is no Artifact id). `goal` (P1257) is the brief's goal as the person wrote it (`Brief.read`, the reader of the idea phase), or `null` for no goal, a blank one or a brief that cannot be read. Read it here, never parse the idea's line. The `--web` home shows it under the title.

- `phases`: the nine phases in order, `idea`, `needs`, `parts`, `requirements`, `build`, `breadboard`, `firmware`,
  `simulate` and `deploy`. Each is `{phase, status, mark, by, says, offers, needs}`.
- `fingerprint`: the sha256 of the current offers (each `key`, `effect` and `makes_stale`, and a pick's `notes` when it
  has some, as canonical JSON) and of `.spark/needs.json`, `requirements.json` and `.spark/build.json`. It changes when
  one of these files changes, or when an offer changes: a pick's effect changes with the drawer count, and its notes
  with an unsure entry or a store record. No other file of the project changes it, except through an offer. The page carries its first 12 hex digits ([P829](https://github.com/xmejkal/spark/issues/1187)).
- `stands_at`: the phase of `guide.now`, kept for old readers. Read `guide.now.phase`: it is the same phase, by one rule
  ([P1030](https://github.com/xmejkal/spark/issues/1510)). It is `null` when no phase is open (the deploy is `ok`), or with a phase list a test swaps in.
- `guide` ([P977](https://github.com/xmejkal/spark/issues/1407)): what the person does now. `now` is `{phase, by, says,
  offer, chat_offer, needs, steps, changes, with_wiring, command, no_command, design_checks, open_questions}`: the phase to act on, who acts (a list: `["you", "claude"]` when the firmware and the wiring are two jobs, or when a rewire is open ([P1270](https://github.com/xmejkal/spark/issues/1829)), else one item), one sentence for the person, `offer`, for the
  parts, the needs with no pick, and `steps`: the number of wiring steps when wiring is part of now (the two jobs of the
  firmware), else `null`; `changes` ([P1270](https://github.com/xmejkal/spark/issues/1829)) is the count of the changes `breadboard.md` lists under `Changes since`, while the firmware is written, the sheet is current and no follow-up came after the sheet that last changed the list (a board log or a check-firmware record later than it): the breadboard is then `now`, the sentence says `breadboard.md lists N changes`, and `next` is the `check-firmware` step. Spark never says the wiring changed or was made: it states what the sheet lists. A rebuild of the same design keeps the time of the sheet that last changed the list, so a check or a board log after it keeps the rewire closed ([P1363](https://github.com/xmejkal/spark/issues/1956)). `changes` is `null` on every other now; `with_wiring` is true when the job now holds the wiring (those two jobs, the deploy beside a current sheet, P1062, or an open rewire: the breadboard now with no status, P1270). `offer` is the key of the now offer: the now phase's one offer of a kind the page sends (a
  pick, the parts list or the build), else `null`. With one pick offer for the parts, `offer` is that pick. A
  breadboard now names no offer, because the build's offer is in the build phase, and a stale sheet's `next` is the build step ([P1413](https://github.com/xmejkal/spark/issues/2028)). `chat_offer` ([P1122](https://github.com/xmejkal/spark/issues/1652)) is the key of the *chat offer* whose job the sentence asks Claude for, else `null`. The keys are `write-firmware`, `run-simulation` and `look-at-board`. A chat offer is a job only Claude does, with one sentence that names it, its tell (`docs/guide/design-basis.md` lists each). It is no `offer` and has no step, and the page never sends it. `command` ([P1286](https://github.com/xmejkal/spark/issues/1852)) is the line a person types in their own terminal for the deploy's step, the look, with their home folder written as `"$HOME"` and the rest shell-quoted, else `null`. `no_command` is the one sentence why the deploy has no line, else `null`: spark gives it only when spark's scripts lie in the person's home folder, so the line holds no path outside it, the step needs no env (the default store's `SPARK_HOME` is dropped), its script is a file, and `printable`, the page's mask and the paste rule leave the line as it is: the mask changes a project outside the home folder. Both are `null` on every other now. `flow.py show` adds them to the guide it read (`show_flow.with_command`), and the text view prints the line or the sentence under NOW. Run a step from `next` (argv and env), never from this line. `design_checks` ([P1341](https://github.com/xmejkal/spark/issues/1924)) is the design checks text while the firmware, the simulate or the deploy is now, the last build built more than the board alone, and no check-design record is current, else `null`. Its head is `The design checks have not run yet.` with no record, `The design checks ran before their files changed.` with an older one, or `Design checks: <why>.` with one that cannot be read. Then come `They compare the circuit with the facts of the board, its parts and the project's rules.` and `Ask Claude to run the design checks.` It means: run `check_all.py --project <folder>`. A current record of ok gives `null`, and the build phase says its status. A current record of problems (P1795) says its problem instead: `The design checks found 1 problem, in <the part>.` (or `3 problems, the first in <the part>`, with the check's name on the page when no part is named, and `The design checks found problems.` for an older record that kept no count), then `In Claude Code, Claude fixes it and runs the checks again.` (`them` for several). A current record of a run in which a check could not look (P1827: status `could-not-run`) says it the same way: `1 design check could not look, for <the part>, so the design is not fully checked yet.` (`2 design checks could not look, the first for <the part>`; the check's name on the page when no part is named; `The design checks could not look, ...` for an older record that kept no count), then `In Claude Code, Claude helps you fix it.` (`them` for several). It never quotes the refusal. On the `--web` page (`design_checks_on_page`) the last sentence is `Press Check the design to read it, fix it, and run the checks again.` (`... to read why.`, then the Claude sentence, after a check that could not look) only while Check the design is the home's first step (it stays first after a problem or a check that could not look until the free checks of the firmware pass) and the simulate gives the free steps; else it is the Claude sentence. `open_questions` ([P1118](https://github.com/xmejkal/spark/issues/1647)) is the line for the keys that the project's `.spark/research-replies.json` holds with no value, `1 question that spark asked may still wait on a reply: <key> (in .spark/research-replies.json). Ask Claude to run the step that asked it again: ...` (the keys that start with `requirements.`, and `project.name` when the brief holds a name, are left out; a file that cannot be read gives its own line), absent when there is none; `open_questions_on_page` has no key and no path: the chat line (the keys and the file) is for Claude, the page line (the published page and `--web`) is for the person, and both are made in Python. It is its own line under NOW in the text view and on the published page, and a null in the file is the file's fact, not a certain open question. `guide_of` adds this key, where `flow.py show` adds `command` and `no_command`, so the page and the build's last line hold it too. `says` stays the sentence of the phase. `wired` ([P1044](https://github.com/xmejkal/spark/issues/1534)) is `{sheet_at, deploy_at}`, the witnesses of a board that can be wired, each a time with its zone or `null`: the last change of the kept sheet `breadboard.md` (current or stale), and `data.deploy.at`. Read `guide.wired`, not an effect. `null` means that spark saw no witness, never that the board is not wired. A board log that cannot be read is no witness (the deploy phase is `could-not-run`). A build that does not finish, or whose `dist/` copy fails, leaves the old sheet as an earlier build's, so the witness stays (P1093). A board-only build removes it.
- `deploy` ([P1043](https://github.com/xmejkal/spark/issues/1533)): the newest board log in `sim/runs/board/`, or `null` with none or with one that cannot be read (the deploy phase says why). `at` is its time as written, with its zone; `image` the whole sha256 of the image it wrote; `verdict` `ready seen`, `ready not seen`, `ready unknown` (also after a crash or a Ctrl-C in the verify, P1110: `read_back` null) or `flash not finished` (a flash that did not finish after the yes: a failed command, a crash or a Ctrl-C, P1092, P1096: the board may be erased, `read_back` false); `cause` the code of the cause, from the log's reason line or its sentence's fixed start; `fact` `current`, `image-differs`, `firmware-newer` or `no-image` (what the image the project holds now says of it); `read_back` whether spark read the board's files back after the write (`null`: the log cannot tell). A `null` `cause` means ready seen, or a cause not recorded: never fill it in. To answer "is the new firmware on the board", read `fact`, `read_back` and `verdict` together: `fact` `current` says only that the log's image is the image the project holds now. `gate_a` ([P1220](https://github.com/xmejkal/spark/issues/1769)) is gate A's one free condition, a row `{shut_by, fact, says}` from the On the board station on, else `null`: `shut_by` is `["run-failed"]` while a run failed on the current image. Relay `says`. An empty `shut_by` never means that gate A is open. [Gate A](gate-a.md) has each `fact` and what Claude does.

  While no need is written, `now` is the idea, or the needs once the brief holds a goal ([P1142](https://github.com/xmejkal/spark/issues/1677)). `now` is `null` when the deploy is `ok`, and then `no_open_phase` holds one sentence that says nothing waits (else it is `null`), or with a phase list a
  test swaps in. `done` names the phases before `now` that were done. With no picks behind the parts list (a
  requirements.json written by hand, or a project whose last need was dropped), `needs` and `parts` are left out and
  `done` says `requirements (no needs or picks behind it)`.

  With every need set aside, the parts phase is `ok` (nothing is left to pick), but no pick can make the parts list, so `now` is `parts` and tells the person to bring a need back and pick a part. The requirements phase has no offer then (no board is picked, P993): ask the person which need to bring back. A requirements phase that could not run stays `now`. The breadboard is in `done` only once `now` is past the firmware's two jobs (or a rewire that a follow-up closed) and the sheet is current, as `breadboard (spark cannot see it)`. `later` names the phases after `now`; one whose status is `ok` carries the suffix ` (done, may change)`, because a change before it can make it stale. A stale phase before it gives ` (a step before it is out of date)` in its place ([P1741](https://github.com/xmejkal/spark/issues/2477)). An item of `done` or `later` can carry a suffix in parentheses: match on the name before it.

  `stations` ([P1119](https://github.com/xmejkal/spark/issues/1648)) holds one `{phase, place, note}` per phase, in the phases' order. `place` is `done` before the now phase, `now` for it and `later` after it (a `not-done` station is `later` too); with no `now`, every phase is `done`. A simulate with no Wokwi model is `later` wherever it stands, and beside the firmware's two jobs the breadboard is `now` too, with no note; on an open rewire it is the `now` phase itself. `note` is `null` or one of eight codes: `no-picks` (the requirements before now with no needs or picks behind them), `not-done` (the needs and the parts then, and an idea with no goal before the now phase, which nobody did: its `place` is `later`, its `word` and `note_says` are `not started` with ○, and `said` is empty; an idea whose brief cannot be read is not one, P1965), `no-model` (the build or the simulate counted for a board Wokwi has no model of), `unseen` (a breadboard before now with a current sheet, which spark cannot see), `no-sheet` (a breadboard before now with no current sheet), `may-change` (a later phase whose status is `ok`), `after-stale` (a later phase whose status is `ok`, after a stale phase: shown ↻ out of date, though its phase stays `ok`) and `start-not-seen` (the firmware before now, while the deploy is `partial` and not a lost board after ready: the firmware was written to the board, and spark did not see it start; its item is `firmware (written)`, and its words on the page are `written`). Each station also holds the words a screen draws ([P1732](https://github.com/xmejkal/spark/issues/2466)), so no screen computes them: `name` (its plain name, `flow_codes.PHASE_NAMES`), `shown_mark` (its mark; a phase whose status is not `ok` never shows the tick, nor a station after a stale one), `word` (its status word, `not checked by spark` for no status; a station with `after-stale` shows the stale word while `data.phases` keeps the phase's own `ok`, on purpose) and `note_says` (its note's words, else `null`; the Parts station's adds the line that names each part to get, P1900) and `said` (its place and word, for a screen reader). `guide.unbuilt` lists the steps spark has not built, each `{key, name, said}`, and `guide.now.heading` is the NOW box's head as the page writes it. `guide.now.button_says` is the NOW sentence for a screen that draws the step's button (`flow_codes.NOW_BUTTON`), else `null`; `flow.py show` adds it with `command` (`show_flow.with_command`). `now.says_on_page` and `now.heading_on_page` ([P1733](https://github.com/xmejkal/spark/issues/2467)) are the same sentence and head in the words of the `--web` page, which names no chat, no slash command and no script (`flow/page_words.py`; `says_on_page` is absent where the page has no words yet); `--web` puts each in the place of `says` and `heading` (the convention is `<key>_on_page`, put in place of its key by `host_words.on_page` over the whole answer; the needs note "no needs yet" has `sentence_on_page` too, and only a string sibling counts; `now.design_checks_on_page` and `no_open_phase_on_page` are the same for those two lines; on `--web` a step whose op the page draws as a button also carries a short `label`, `page_words.STEP_LABEL`), and the CLI and stdio leave both beside them. On a simulate now, `says_on_page` names the next free step by the op of the first step (`page_words.NEXT_FREE_STEP_ON_PAGE`, [P1758](https://github.com/xmejkal/spark/issues/2497)): the firmware checks, then the image; the Wiring and Perfboard stations before a build hold `note_says_on_page`, "Build the board first.", beside the chat's `note_says`.
  `done` and `later` are built from `stations`: each lists the stations of its place, a phase with a note in its parentheses, and a phase with `not-done` or `no-sheet` in neither. Read the place from `stations`, not from the words of `done`. The page draws `stations` as its station line.

  `set_aside` lists the needs
  the person set aside (`aside: true`). To bring one back, the person tells Claude, which writes `{"id", "aside": null}`
  with `--needs-set`, or picks a part for it (a written pick clears the aside, P1731).

  A build whose only stop is a simulation stage with the code `board_not_in_wokwi` is counted as
  done: `done` says `build (no simulation)`, a simulate with no status or not started is in `later` as `simulate (no
  Wokwi model of this board)`, and `no_simulation` says why (else `null`). Since [P1207](https://github.com/xmejkal/spark/issues/1756) the build ends that stage `skipped`, so the build phase has no status and `flow.py show` exits 0.
  `simulation` ([P1209](https://github.com/xmejkal/spark/issues/1758)) is `{line, grey, check}`. `no_simulation` is the flag (`look --no-simulation` reads it), and `simulation.line` is the line: a renderer reads only the line. `check` is the check record `.spark/check-firmware.json` as read (`name`, `state`, `why`, `at`, `current`, `status`, `data`, `lines`, `inputs`): `none-recorded` with no record, `not-checked` with `why` for one that cannot be read (`the check record cannot be read (<error>)`), is no JSON, is of another shape (a line that is no text, a `schema` of `true`, an input `.` or outside the project and its roots) or names no input, or whose files cannot be read, else `recorded`, and then `current` is false when a file under its `inputs` changed since, never true. A file that Finder makes in an input folder, such as `.DS_Store`, makes the record older too: the walk leaves out only `__pycache__` and the secrets files. The line is the free checks' sentence (`Free checks: not run yet. Ask Claude to run them, for free.`, whose command the build phase's paragraph below names, `Free checks, <time>: <the two result lines>.`, the status word after the time when the run did not end ok, `Free checks, <time>, on older firmware/ or tests/: ask Claude to run them again.` with no counts, or `Free checks: <why>. Ask Claude to run them again.`), then the `no_simulation` sentence when Wokwi has no model of the board. With no firmware written and no record there is no free checks' part, and with neither part the line is `null`. `grey` is true only with no Wokwi model and either no free checks' part or a current record whose status is `ok`: a failed, older or unread check is never grey. `flow.py show` runs no check: it reads the record and the input files only.
  An older record has the stage `could-not-run`: its build phase keeps `could-not-run`, and the exit stays 2 until the next build. Else the simulate is `now` while a run failed on its image, a file under `firmware/` changed after the
  image, or no run tested it, each with its own sentence and who acts (`claude` for the first two, which name the failed log
  or ask for a new image). Relay `now.says` as it is, then `now.design_checks`, while it holds a text.

The words of a phase:

| key | holds |
| --- | --- |
| `status` | `ok`, `problems` or `could-not-run`, a phase word, or `null`. The phase words: `not-started` (nothing done yet), `partial` (some needs have no pick, or a build skipped a stage) and `stale` (done, but what it was made from changed after it: see the build, needs and idea below). See `null` below |
| `mark` | the glyph a page shows for the status |
| `by` | who does the phase: `you`, `claude` or `your terminal` |
| `says` | sentences for a person. A value nobody recorded reads `unknown` |
| `offers` | `{key, label, effect, makes_stale, part, have, notes, own_part}`: a next step, with the eight keys under this table. `flow.py` runs none |
| `needs` | the parts phase's needs that count, each `{need, picked, says}` (under the offer's keys); `null` on every other phase |

An offer has eight keys ([P829](https://github.com/xmejkal/spark/issues/1187)):

- `key`: the step, such as `pick:light:led-red-5mm`, `requirements` or `build`.
- `label`: the words of its button, such as `Build the board`.
- `effect`: plain sentences that name every write the step makes, such as `Uses 1 of your 3 “DFRobot FireBeetle 2 ESP32-S3” for the brain.` The part's name stands in quotes. A pick that lets a hold go says whose it was: "Frees what the old pick held." for the need's old pick, and "Frees a part this project held without a pick." for a hold given by hand.
- `makes_stale`: the phases the step can make out of date. It lists only the phases that hold something now. With requirements.json there, a pick names `requirements`. Write the parts list names `build` when `.spark/build.json` is there and `breadboard` when breadboard.md is there. A build names none.
- `part`: a pick's part by its name, else `null` ([P1067](https://github.com/xmejkal/spark/issues/1565)). The label quotes it, and a board's pick quotes its own part after it too: `Pick “LILYGO TTGO T-Display (ESP32, V1.1), its onboard button” for button` ([P1136](https://github.com/xmejkal/spark/issues/1671)).
- `have`: what the person has of a pick's part, in the breadboard sheet's words: `yours` (this project holds a piece and you own some), `in your drawer` (a count, `many` or a count nobody gave) or `to get`; else `null` ([P1135](https://github.com/xmejkal/spark/issues/1670)). The page's row of a pick says `<part> (<have>)`.
- `notes`: a pick's notes, plain sentences in this order, `[]` for none and for every other offer ([P1180](https://github.com/xmejkal/spark/issues/1722)): the board the person picked has it (`The board you picked has one.`, P1136), spark cannot build from it (no board file), its record lacks a fact the parts list needs, its record is broken, spark cannot simulate it yet, and the person may not have it. Pass them on and never parse them: their facts are on the `parts.py --match` row (`owes`, `broken`, `unsure`) and in the board-file refusal. `flow.py show` says them on a line of its own under the need's line, and the page says them muted under the pick.
- `own_part`: the board's own part that serves the need, such as `onboard button`, else `null` (P1136). Only a board's pick for a need that does not `compute` has one: of the board's words for the need's verb (its `what` on the `parts.py --match` row), the first that shares a word with the need's `what`, else the first. When a `compute` need picks that board and the board is a plausible pick for the need (its words hold the need's words or it scores above 0), its first note is `The board you picked has one.` A board that only another need picks, or that no `compute` need picks, gets no such note, and neither does another board's own part.

A need of `needs` (P1135) has its id, `picked` (its picks by name, `[]` for none; the text and the page join two with ", ") and `says`, its own lines, which are not in the phase's `says`. A parts phase with `problems` or `could-not-run` has `needs: null`, and one with no need `[]`. A need's pick offers are the phase's, by the need in their key. `guide.now.needs` is another key: a list of ids. `flow.py show --help` and `flow.py page --help` say each verb's job in its Operation's own words.

A `null` status means spark does not judge the phase, and `says` tells where it stands. The idea is `ok` and says the goal (`your goal is “…”`) when the brief (`.spark/project.json`) holds a goal that is not blank, whatever the rest of the brief holds ([P1142](https://github.com/xmejkal/spark/issues/1677)). It has `null` and says the brief holds no goal when there is none, and `null` and `the brief cannot be read (<why>)` when the file cannot be read. The goal is shown as the brief writes it, and `Privacy` masks paths and secret values only. A
hand-written project (requirements.json and no needs file) has `null` for its needs and parts, and says so. A project
whose last need was dropped (needs.json holds no need, requirements.json stays) has `null` too, and says "no need is
left: the last one was dropped" for its needs and "no need or pick is behind the parts list" for its parts. Written firmware has `null`, unless the current check record names a pin name that `firmware/pins.py` lacks: then `problems`, the pin line first ([what the check does not read](firmware-codes.md#the-pin-map)). It is `stale` when an older check record kept other `pin_map.names` than `firmware/pins.py` binds now ([P1270](https://github.com/xmejkal/spark/issues/1829)): the line says what pins.py gained or lost, and `next` is the `check-firmware` step. A pin that moved keeps its name, so it is not `stale`, and a record from before `names` never makes it so. Written firmware is `ok` ([P1758](https://github.com/xmejkal/spark/issues/2497)) when the current check record says ok and names no missing pin name: the free checks passed on this firmware, which the page shows as the Firmware station's tick. An older record, one with `problems` and one that `could-not-run` leave it `null`. A simulated image has `null`, because you judge it. Without firmware/main.py, or without an image, they are
`not-started`. A firmware line in sim/wokwi.toml that spark cannot use gives the simulate phase `problems`.

The hints of the simulate and deploy phases name the command and who acts, and hold no placeholder
([P979](https://github.com/xmejkal/spark/issues/1411)). The page masks every path, and the scripts live in the plugin, not
in the project. So a hint says "ask Claude" and never gives a path: you take the full lines from `commands/build.md`
(the scenario run) and `commands/deploy.md` (the dry run). The deploy line the person runs is the one `deploy.py` prints
(`commands/deploy.md`, step 2), and the image line comes from `look.py` and `deploy.py`. A
could-not-run line is the error's own sentence, masked.

A phase that spark did not judge is never a pass, and a skipped stage is not one either
([P878](https://github.com/xmejkal/spark/issues/1246)). These phases have `null` too, and their mark is the dot, not the tick:

- A requirements file with no needs beside it. Spark compared it with nothing.
- A breadboard sheet that is current. Spark does not judge the wiring.
- A build on the board alone, whose `build` stage is skipped. No board was built, and the breadboard phase has
  nothing to wire. A rebuild skips the same stages, so `stands_at` passes both phases and the build phase has no offer.
- A build that ended `ok` and skipped only its `simulation` stage, because every part is skipped from the simulation (`every_part_skipped`), because Wokwi has no model of the board (`board_not_in_wokwi`, P1207), or because the design wires a pin that the board's kept Wokwi definition lacks (`pin_not_in_wokwi_part`, [P999](https://github.com/xmejkal/spark/issues/1455)), or because the board is a stand-in whose record cites no kept Wokwi definition (`stand_in_definition_missing`, P744). The second one's build phase ends its `says` with the sentence of the guide's `no_simulation`, and the guide counts it as done. Any other code's build phase ends its `says` with that code's meaning (`build_codes.CODES`), such as `not simulated: the design wires a board pin that the board's Wokwi part has no pin for, so no diagram is written; the board built`, and `every_part_skipped`, or a code an older spark wrote, with `every part is skipped from the simulation, so spark did not judge the diagram`. The guide gives `pin_not_in_wokwi_part` no `no_simulation` and no `(no simulation)` note, because pinning each signal the build names fixes it. The build's stage `detail` names the pin, and the code's fix says how to move it.

A build that ended `ok` and skipped any other stage is `partial`. No build does that today. With no log in
`sim/runs/`, the simulate phase says to run a scenario. It blames an older spark only for a log that names no image.

The offer keys are `needs-drop:<need>`, `pick:<need>:<id or entry>`, `requirements` and `build`. A pick's effect says
how many the person has. With a witness in `guide.wired`, a pick's and a build's effect start with a fixed sentence: a new build can move pins, so compare the new sheet with the wiring before power ([P1044](https://github.com/xmejkal/spark/issues/1534)). It has no date, so only a witness that appears or goes away changes the fingerprint. A board-only project gets neither the sentence nor the line, because it has no part to wire. The parts phase's first line names each witness's day ("22 Nov 2026", the machine's zone), then the same step; with problems or could-not-run it is the last line, so the first stays the Finding's. In a person's line, an item that ends in a full stop is followed by a space, not a comma.

Since [P993](https://github.com/xmejkal/spark/issues/1446), the requirements phase has the `requirements` offer only
when the parts list's own rule (`need_requirements.requirements`) has no problems, so a click is never one that writes
nothing. With problems, the rule's lines are the phase's `says` (after `no requirements.json yet` when there is no file).
A pick whose record owes a fact is named with its need and the facts, such as `“Soil probe” for soil
still lacks what spark needs: footprint, pin_order. Ask Claude how to fill it in.` An owed `simulation` blocks
nothing ([P996](https://github.com/xmejkal/spark/issues/1453)): the parts list is offered, and the phase says it as a
warning, such as `Spark cannot simulate “MH-ET LIVE 2.9 Inch E-paper Module, …” for screen yet. The parts list and the
build go on, and a deploy asks your yes for firmware that no simulation tested.` Before a requirements.json, the status is
`problems` once every need that counts has a pick (exit 1, and the guide says the phase has problems), else
`not-started`: the parts phase is `now` and holds the blocker. The guide's NOW sentence of the parts list and of the build
names Claude (`Ask Claude in the chat to build the board. …`) in `flow.py show`, on the page from disk and for a viewer.
Where the published page's script adds the NEXT line's button for the owner, it puts the step and `Use the button.` in its
place (`Build the board. … Use the button.`, the NOW line's `data-button-says`, the guide's `now.button_says`). A pick's NEXT line stays as it is. Over the firmware's and the simulation's tells, NEXT on every page says the situation, where the tell goes and, for a scenario, the cost (`next_words.next_words`; the deploy's: P1338 [#1920](https://github.com/xmejkal/spark/issues/1920); [P1290](https://github.com/xmejkal/spark/issues/1856)) and the block holds the one ask; `flow.py show` keeps the whole sentence.

The parts phase offers at most three picks per need ([P976](https://github.com/xmejkal/spark/issues/1406)). They are
the need's plausible candidates in the order of `parts.py --match`: each holds the need's words or scores above 0 with
the matcher. A board is plausible for a `compute` need whatever its words. The need's current pick is never offered,
even when it is stored as the drawer entry of its record. Nor is a pick that the pick itself refuses
(`needs.PickPlan`): too few of the part are free. A need whose pick you own none of says `You have none yet, so it goes on the list to get. Say when you have it.` One line of the need's `says` (in `needs`) counts the rest and names each refused
pick, with "none free" or "too few free" and who holds it, other projects and this one (P991, P1869), such as `Not shown for
board: 3 more picks; refused: “DFRobot FireBeetle 2 ESP32-C6” (none free, held by p934-epaper). Claude can list them
with parts.py --match.` Two refused picks have "; " between them. A count of 0 is left out.
A need with candidates and none plausible gets no offers and the line `No pick fits <need> by its words. Ask Claude to
run parts.py --match.` When another need's pick cannot get its part, the need gets no offers, and its line holds that
problem's own sentence once, with the part by its name (its record's, else its drawer label), such as `Spark can save
no new pick for wet: the pick for soil cannot get “Soil probe” (…).` (P993: the picks already saved stay.)

Since [P991](https://github.com/xmejkal/spark/issues/1444), the order of `--match` puts a record the person owns before
an owned drawer entry with none, so the first offers are what spark can build from. A need's `picked` names a drawer
entry by the record it says it is, else by its label. A pick offer for a `compute` need whose candidate is no record
spark knows asks the parts list's own rule (`need_requirements.board_problems`) with the pick made. When that refusal
names the candidate, the offer's first note says `Spark cannot build from it: no board file.` (P1180). A board that
another need picks is the board the parts list places, so then the offer says nothing. An offer for a need that does not compute never says it, and a board's pick for one names its own part (`own_part`, P1136).

The build phase reads `.spark/build.json`. If the folder of `check_spine.py --keep` is a project, the build writes this
file and lists it under `kept`. It holds the build's `status`, its `stages`, the `requirements` file (`null` after a build of the reference design, and the build phase says so, P1095), its sha256, whether this build wrote `dist/` (`dist_written`, which `check_all` reads, P816; when it is false and a `dist/` is there, the build phase says the last build did not write it, P1088) and the
time. The file is named relative to the project when it is inside the project, else by its whole path. If the sha256 of that file is different now, the build phase is `stale`, and the breadboard phase is `stale` too. The build phase is also `stale`, saying "a part or board record changed after the build", when a part or board record differs from the one named in `records_sha256` of `dist/board/built-from.json` ([P2121](https://github.com/xmejkal/spark/issues/2995)). A build from before P2111, with no `records_sha256`, leaves the build phase as it was. The breadboard phase is also `stale` in two more cases ([P1413](https://github.com/xmejkal/spark/issues/2028)). In the first, the breadboard's layout edits in the layout record (`.spark/layout-edits.json`) are not those the last build drew (`layout_edits` in `dist/board/built-from.json`). In the second, that build kept no record of its edits, and the record holds an edit. Then `next` is the build, the step that `edit-layout` names after a kept edit. An undo back to the drawn edits makes the sheet current again. The breadboard phase is also `stale` when a part or board record differs from the one named in `records_sha256` of `dist/board/built-from.json` (the sentence names the record and its layer, P2111). It is `could-not-run` when that file has no `records_sha256` (a build from before P2111): build again. A layout record that cannot be read makes the phase `could-not-run`. After a build, or when a record exists, the build phase also says the Design checks' line, last of its notes (a board-only build with no record says none), read from the check record `.spark/check-design.json` of `check_all.py` ([P1255](https://github.com/xmejkal/spark/issues/1814)) in the free checks' words. The line holds its own status word, and the build's mark stays the build's. The page shows the line in the fold "Every phase, for developers". `not run yet` means: run `check_all.py --project <folder>` for the Design checks, and `check_firmware.py --project <folder>` for the Free checks. While no record is current, NOW says it too (`guide.now.design_checks`, P1341), and after a problem or a check that could not look it names the part (P1795, P1827).

A phase with problems adds one item to `problems`, with the code `phase_problems`. A phase that spark cannot read adds
one item to `unchecked`, with the code `phase_could_not_run`. A build that ended in `could-not-run` does the same. The
subject of each item is the phase. The exit is 0, 1 or 2 by those items. If both kinds are there, the status is
`problems` and the exit is 1, and the phase that could not run is still under `unchecked`. Every phase answers either way. For example,
a broken `.spark/needs.json` makes the needs, parts and requirements phases `could-not-run`, and the others still answer.
A `.spark/build.json` that is not JSON, or is no build record, makes the build phase `could-not-run` with one sentence, and
the breadboard phase too when the sheet exists ([P886](https://github.com/xmejkal/spark/issues/1256)).

The needs phase and the idea phase read `.spark/needs-basis.json` ([P1027](https://github.com/xmejkal/spark/issues/1506)):
the needs are `stale` when the goal or the must lines changed after them, and the idea is `stale` when a need was
dropped after the must lines were last gone through. [What the needs were written from](needs-basis.md) says how. The requirements phase reads `.spark/requirements-origin.json` ([P1140](https://github.com/xmejkal/spark/issues/1675)): when requirements.json differs from what the picks give and the file is not as spark last wrote it, the phase and `now.says` say it was changed by hand. With no record, or one from before P1140, they name no cause, and `stale` stays the status.

## The page

`flow.py page` writes `page.html` in the project ([P827](https://github.com/xmejkal/spark/issues/1185)). It draws the reading `show` prints (P1060), so a person reads the same facts from the disk, in a browser. Its one script does nothing there ([the page script](#the-page-script)). Under the title, the freshness line says the newest change of the fingerprint's files as "23 Nov 2026, 14:18", in the machine's zone, and a line says
what the page is and that every change goes through Claude in the chat ([P1062](https://github.com/xmejkal/spark/issues/1560)).

Under it stands the station line ([P1119](https://github.com/xmejkal/spark/issues/1648)), an `<ol class="stations" aria-label="Where the project stands">` that draws `guide.stations` as given. Each station is an `<li data-phase data-place>` with the phase's mark and its plain name: Idea, Needs, Parts, Parts list, Board files, Wiring, Firmware, Simulation, On the board (`flow_codes.PHASE_NAMES`, else the phase word). Each `now` station has `aria-current="step"` and an ink ring. The segment up to a station is solid up to now and dashed after it; a `not-done` station before now is dashed too. After the nine comes the Perfboard station (`guide.perfboard`, P1770), an `<li data-board="perfboard" data-place="later">` with the dashed segment and its note (how to add a perfboard, or to build first); it has no link in `page.html`, and on `--web` it is a button (below). Then come PCB and Case (`flow_codes.UNBUILT_STEPS`), each an `<li class="unbuilt" data-unbuilt>`, greyed with a dotted ring and no status mark; its "not built" is for a screen reader only. On the `--web` page a station that holds a step (`guide.stations[].step`, `guide.perfboard.step`) is a button that opens that step's tool: Wiring opens the breadboard board, Perfboard opens `--surface <id>`, Parts opens the needs screen (`needs`, P1823) and Firmware opens the free checks (`check-firmware`, P1831); the button's last line is the step's short `label` (`page_words.STEP_LABEL`), underlined. In the data, `guide.stations[].step` (P1770) is the show-layout step on the Wiring station after a fresh, good build (the build `show-layout` can read), else `null`, and that station's `note_says` then says to build first; the Needs station holds the `needs` step on every project (P1823, P1257: `needs` answers on a project with no needs too, and on a broken needs file it answers `could-not-run`), the Parts station only once a need is written, else its `note_says` says why (P1854), the Firmware station holds `check-firmware --project P` once the project has a `firmware/` folder, else `null` (P1831: the step runs the project's imports and own tests and writes `.spark/check-firmware.json`, so on `--web` it goes through the yes card), and every other station has `null`. `guide.perfboard` is `key`, `name`, `place` (`later`), `said`, `note_says` (and `note_says_on_page` when it says how to add a perfboard) and `step`: with no perfboard held, `add-surface --project P` after a fresh build (P1791: the page's add screen; `note_says_on_page` is "No perfboard yet."), else no step and `note_says_on_page` says to build first; with one held, show-layout `--surface <id>` when the layout record holds a perfboard and the build is fresh, and on `perfboard` for a record spark cannot read, so show-layout's own refusal names the fix. A step has the shape of a `next` step, and on `--web` the server adds `values` and `pressable` as it does to `next`. A station whose note is in a list shows the note's words, small and muted, under its name (`no needs or picks behind it`, `spark cannot see it`, `written`, ...); `not-done` shows `not started` and `no-sheet` shows none. On a phone the names and the notes are clipped, and the caption `<p class="stations-now">` under the line names the now stations. A guide with no `stations` draws no line. The page draws no DONE or LATER line above its folds, because the line shows them. The developer fold keeps them, and `flow.py show` keeps them in the terminal.

Under the line stands the guide
([P977](https://github.com/xmejkal/spark/issues/1407)), the section `id="guide"`: the NOW box (`class="now"`) with the now phase and who acts, ON THE BOARD (the last deploy's time in the machine's zone, verdict and cause from `data.deploy`, after a deploy only), TESTED BEFORE THE BOARD (`guide.gate_a.says`, from the On the board station on, and under the line that says nothing is open when `now` is `null`) and NEXT, the guide's sentence, or its words over a tell (`next_words`), and last the design checks text (`now.design_checks`, P1341), then,
muted, SET ASIDE, and a list with no item draws no line. A line the parts phase says twice stands once. On a board that can be wired, the parts fold's first line is the wired line, and a pick's or a build's confirm opens with its fixed sentence ([P1044](https://github.com/xmejkal/spark/issues/1534)).

When `now.steps` is set and the page holds wiring
steps, NEXT ends in the link "One at a time: start at step N", the wiring section's own link, to the first step's own `#step-N`. The simulation line, `guide.simulation.line` ([P1209](https://github.com/xmejkal/spark/issues/1758)), stands as a line of its own under NEXT and before SET ASIDE: `<p class="muted">` (grey) when `guide.simulation.grey` is true, else `<p class="simulation">`. The page decides nothing about it, and a guide with no `simulation` key draws no line. `flow.py show` prints the same line after LATER. A `now` that is `null` draws no NOW line: the box holds only the line that nothing is open, if any. With a guide the line "The
project stands at" is not drawn; a page from a caller that gives no guide keeps it.

Then come three folds, each a `<details class="fold" data-fold="NAME">` with a one-line summary, open only while its job is NOW: the parts
(`parts`: the parts phase's mark, word and lines, then one row per entry of `needs` with something to show: its name, `✓ picked “…”.` in `<p class="picked" id="picked-NEED">` when it is picked, its picks, each `<part> (<have>)` (a board's pick `<part>, its <own_part> (<have>)`, P1136) with its notes, muted, in `<p class="muted" id="note-KEY">` (P1180; a pick on the NOW line has its row there, under NEXT, and not in the fold), then the need's own lines, muted; then the parts list and the build, each its label alone, P1135), the wiring
(`wiring`, when the project holds a `requirements.json`, [P828](https://github.com/xmejkal/spark/issues/1186); open when `now.with_wiring` is true) and
the pictures (`pictures`, open with the wiring). Then the bench note, and last the developer fold (`developer`), always closed: the guide's DONE and LATER lines, muted, as `data.guide.done` and `later` say them (so every label of `show` stands in the page's text, D22), then each phase
closed under its heading (the phase name, a mark and a status word), with who does it, what it says and its offers' keys, labels, a pick's `have` in parentheses, and effects as
text, a pick's after its notes (a step's effect stands only here and in its Send box), then the marks and the line that names each record whole. No mark shows a tick for a status that is not ok. In "Before you power it", the host requirements of one part that
stand together are one item, with the part's name once. It has the lines "Before you power it" first, then
the wiring steps, one connection each, which a person can follow to wire a breadboard. When the project is not built, or
was built from other requirements, the section shows no steps and says why in the refusal's own words. A failure that is not the sheet's own refusal gives one fixed sentence: run the build again. The sentence about the Breadboard picture shows only when that picture is drawn. The pictures
follow, in one section. The breadboard comes first when the project holds `breadboard.svg`. The schematic and the PCB are
files too, `dist/board/schematic.svg` and `dist/board/pcb.svg`, which the build with `--keep` writes in a project, so
`flow.py page` alone shows them. It never runs `tsci`. The full rules are in `commands/build.md`. Until a build kept them, the two pictures say why they are not drawn. In a project,
the build writes the same page with all three pictures, after it kept the simulation project. A build that did not finish
removes `page.html` in a project, and `flow.py page` writes it again. If the flow page cannot be written, the build keeps
its own result and lists one `not written` entry. An ok `parts.py --pick` writes an existing `page.html` again, never published ([the next step](#the-next-step)). `flow.py page` replaces a `page.html` that is a link or a FIFO with a file: it never writes through the link and never waits on the FIFO.

The breadboard stands in the page as inline SVG ([P949](https://github.com/xmejkal/spark/issues/1353)), so a player can
find its parts. Each jumper's group carries `data-step`, the number of its step, and holds its wire, its end dots and
its pill (`class="pill"`: the number and the two pads it joins, P953), and each part's body group
(`class="part"`), its caption, its pad labels and its pin dots carry `data-part`, the part's id in the steps (the four keys
are `DATA_STEP`, `DATA_PART`, `DATA_PAD` and `DATA_PIN` in `part_pictures.py`; a pin dot also carries `data-pin`, its pin). A step that places a part has no jumper, so it has no `data-step`: the step's
part comes from the guide's own data. No key is an `id`. The page inlines the breadboard only when it is plain shapes:
it parses, has no DOCTYPE, uses only `svg`, `g`, `path`, `rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`,
`text`, `tspan` and `title`, and only attributes of geometry and colour that spark draws with, and its four keys
(`part_pictures.PLAIN_ATTRIBUTES`; no `style`, no `href`, no handler). No value may hold `url(`, `image-set`,
`javascript:`, `expression` or a backslash, read after the parse in any case, but for a gradient ([P1450](https://github.com/xmejkal/spark/issues/2075) L2): its `<defs>` hold gradients whose `id` is a drawn id, `picture-<12 hex>-<own id>` (an `id` stands on nothing else, so no picture takes an id of the page's), and a `fill` or `stroke` may be exactly `url(#that id)`. One more element may stand
([P946](https://github.com/xmejkal/spark/issues/1349)): an `image` whose one `href` is a JPEG embedded as base64
(`data:image/jpeg;base64,...`), the rule `picture_check.is_embedded_jpeg` that a kept picture of a part passed, with
only `x`, `y`, `width`, `height`, `preserveAspectRatio`, `transform` and `opacity` beside it. No element may stand
inside a `title`. Else the page shows it as an `<img>`, as
it shows the schematic and the PCB, so a script in a hand-edited `breadboard.svg` never runs, and nothing loads. The
dot on each pin is yellow when its row joins a wire or another part and gold when it is free. Under the picture a
legend names the states that the dots draw: "pad in use" and "pad free". "Pad held: do not use" shows only when a pad
is held, and spark draws none yet ([P950](https://github.com/xmejkal/spark/issues/1354)). Its colours are tokens, light and dark
([P1120](https://github.com/xmejkal/spark/issues/1649)): teal only fills a button that runs spark's step, edges the confirm and rings the focus, and a step out of date or with problems stands on an amber or a red plane beside its mark and word. It loads one thing from the web. The page loads the font's stylesheet (Instrument Sans) from fonts.googleapis.com, which then loads the font files from fonts.gstatic.com. Google gets each visitor's IP address and browser string (User-Agent), and from a published page its origin. With no network the page uses the system fonts.

```sh
python3 "$CLAUDE_PLUGIN_ROOT/scripts/flow.py" page --project . --json
```

With `--json` it prints the envelope with `op` `write-flow-page`. Its `data` holds `file` (`page.html`, relative to the
project), `did` (`wrote`), `stands_at`, `phases`, each only `{phase, status}`, `fingerprint` and `guide`, as `show`'s,
and `artifact`: the id of the Artifact the page is published as, or `null`. A page that cannot be written is one
`unchecked` item with the code `page_not_written`, and the exit is 2. A link, a folder or a FIFO at `page.html.part` is refused and left, never written through, and the item's `fix` says to remove it ([P1054](https://github.com/xmejkal/spark/issues/1551)).
A phase that holds problems does not change this status. Read it with `show`.

`--artifact ID` keeps the id in `.spark/page.json` before it writes the page: `{"artifact": ID}`, the id only, never a
path ([P829](https://github.com/xmejkal/spark/issues/1187)). An id that is no UUID in lower case is a `bad_argument`, exit 2, and nothing is
written. A record that spark cannot read, or that holds no such id, answers `null`.

For an agent or a later script, the page has hooks. Each phase's section in the developer fold has `data-phase` (the phase name) and
`data-status` (the flow's code, or `none` for no status). The `<body>` has `data-stands-at` (the guide's now phase, or `none`
when no phase is open). A sendable offer stands once, with `data-key` (its key): on NEXT when it is `now.offer`, else as an `<li>` in the parts fold; the developer fold shows each key as `<code>` text, with no hook. If `now.chat_offer` is set (over the firmware's and the simulation's tells NEXT says the situation, the tell stands in the block; the run block's Copy also says `not_copied` on a refusal), the NOW box holds `<div class="ask" data-key="KEY">` under NEXT (P1122). It holds the bold head "Ask Claude", never a button, and the tell in `<code>`, with no `data-makes-stale`. If `now.command` is set (the deploy), the NOW box holds `<div class="run">` between NEXT and that block (P1286): the bold label "In your own terminal" and the line in `<code>`, with no `data-key` and no `data-makes-stale`. The owner's script adds Copy to each block, which only writes the `<code>` text to the clipboard. With `now.no_command`, the box holds that sentence in `<p class="muted">` and no run block. With `now.design_checks`, the box ends with that text in `<p class="design-checks">`, after the ask block (P1341). The published page so shows the paths of the project and of spark's scripts below the person's home folder, never the home folder's own path. The `<body>` has `data-fingerprint` (the first
12 hex digits of the fingerprint) and `data-written` (the newest change time of the three files, with its zone, or `none`). All the pictures stand together in the section `id="pictures"`, inside its fold. The
wiring is in the section `id="wiring"`, inside its fold; a link to either opens its fold. Its steps are the items of `<ol id="steps">`,
each `<li id="step-N" value="N">`, the parts to get are a `<ul>` of their own under the heading "Parts for the steps below" (the breadboard and jumper wires, then `quantity × name` for each part and resistor, [P1267](https://github.com/xmejkal/spark/issues/1826)), and the lines before power are a `<ul>` of their own, never inside the steps. The steps and the lines before power call a part by its real name ([P1267](https://github.com/xmejkal/spark/issues/1826)); a component name stands only in the developer fold. A step that runs a jumper also holds `<dl class="from-to"><div><dt>From</dt><dd>j14</dd></div><div><dt>To</dt><dd>f47</dd></div></dl>` (its two holes, shown in the one-at-a-time view only). A step of the page ends with `Holes: …` as the sheet's step does: the page plans the layout as the next build would (`planned_layout.plan_in`, with the person's moves and edits), the plan that the sheet, `show-layout`, `--web` and the MCP server use, so after a move that no build has written yet the page already has the moved holes and the sheet is the stale one. When the plan stopped or cannot be made, the steps stand with no holes. In that list, a run of one record's host requirements is one `<li>` with the part's name in `<strong>` and a nested `<ul>` of its lines. Each phase's text is in `<div id="phase-NAME">` inside the phase's `<details>`.

One at a time lives in the URL. The link "One at a time: start at step 1" goes to `#step-1`. While a step is the target of
the URL, the page shows that step alone, with its menu, the element `class="nav"`. The menu says "Step N of M" and has the
links Back, Next, All steps and Picture. Picture shows only when the breadboard picture is drawn. So the browser's Back
button walks the steps. The links "Wiring", "Pictures", "All steps" and "Picture" leave that view, and the browser's Back
returns to the step. In a
browser that does not know the CSS `:has()`, every step shows. When the page prints, every step shows. In a published
Artifact, the fragment may not survive a reload of the outer page. The steps need no script, the page has no checkbox on a step, and
it never says that the board is wired.

The words on the page:

| status | word |
| --- | --- |
| `ok` | ok |
| `problems` | problems |
| `could-not-run` | could not run |
| `not-started` | not started |
| `partial` | partly done |
| `stale` | out of date |
| `null` | not checked by spark |

The page adds no tick. A phase that is not `ok` never shows the tick, whatever mark it carries. It shows the could-not-run
mark. A code that the flow does not know shows as itself. No color says a status. The page reads the project's files and its
board logs, and cannot see the wiring or what the board shows now: one line says so. Every text on it except a drawing's is masked, so no path of the home folder reaches the file, and no value of the project's secrets files (`firmware/*secret*.py`, values only, [P1060](https://github.com/xmejkal/spark/issues/1558)): `show` and `run-request` show each as `***` too. A secrets file that cannot be read or parsed keeps the page from being written (`page_not_written`), and `show` then answers with a note that the mask is off for it ([the secrets](../artifact-how-to.md#10-secrets)).

### The page script

The page ends with one script and its words ([P829](https://github.com/xmejkal/spark/issues/1187)): an inert block
`<script type="application/json" id="spark-words">`, then one `<script>` with no `src`, whose text is
`scripts/spark/flow/page_script.js`, compiled from `page_script.ts` (P1061). Python writes every word the script shows
into the block: per offer it may send its label and the lines of its confirm, the published page's intro, and the words
of the wait and of each answer. The script fills in only a time, a label or spark's own line, and never shows a key or
the fingerprint. Without the block the page is the page with no script, byte for byte, but its hooks (below). The markup
holds no `<button`, `<input`, `onclick` or `<iframe`.

From disk, or wherever `claude.use("db")` gives no database, the script does nothing. Nor does it for a viewer who is not
the artifact's owner (`(await claude.use("user")).isOwner()`), so the published page declares `db` and `user`. For the
owner it puts the published intro in place of the line under the title, and adds a button to each offer whose kind the
page sends: a pick, the parts list and the build, but a pick in a need's row gets a radio (below). A need's drop has none; it is asked in the chat. A chat offer's `.ask` block gets one Copy, which writes the tell to the clipboard, then says "Copied: paste it in Claude Code.", or, when the clipboard refuses or is missing, "Could not copy. Select the text and copy it." and can be clicked again. It never sends, and a waiting request leaves it as it is. A sendable offer's
`<li>` carries `data-makes-stale`, the phases it can make out of date, space apart. When `guide.now.offer` names such
an offer, NEXT carries its `data-key` and `data-makes-stale` in place of the parts fold's row, and gets the button. A click
shows the offer's label, its effect and "These steps may be marked out of date: …" when there are any, with Send and
Cancel. The box scrolls into view to its nearest edge as it opens, with no motion, and the focus stays on the clicked button ([P1136](https://github.com/xmejkal/spark/issues/1671)). The offer's own button and Send are teal, as spark runs that step, and Cancel, Copy and Withdraw are outlines (P1120). Send writes the row `requests/<id>` (`flow.py run-request --help` says its shape): a new UUID, the offer's key, the page's
`data-fingerprint` and the time. One request waits at a time: until its answer, the other buttons are grey, and Copy (it
copies `/spark:page`, the command that carries the request to spark) and Withdraw stand in the panel, last in the guide under the NOW box. A
write the database refuses puts the page back and says "Could not send. Nothing ran.". Withdraw deletes the row, and
only once the delete is done says "Withdrawn. If Claude had already started it, its answer shows here.": it keeps
watching that request's answer. The script watches the latest request by `at`, and ignores a snapshot older than the
page's own request, then the row `answers/<id>`.

Several picks go in one row ([P1067](https://github.com/xmejkal/spark/issues/1565)). Each need's row in the parts fold, `<li class="need" data-need="…">`, is a radiogroup named by the need: "not now" first and checked, then a native radio per pick, labelled by its row's text, `<part> (<have>)` (P1135), and described by its note line, `aria-describedby="note-KEY"`, when it has one (P1180). On a picked need the first radio reads "keep “…”" (the words block's `keep`), and the group's `aria-describedby` points at its `picked-NEED` line. Every other offer's `<li>` becomes its button alone, and the NOW line keeps its sentence. A pick's Send box opens with the wired sentence on a board that can be wired (P1044), then says its own sentences and its notes (P1180), then the others every pick of the project says (the list sentence and the history sentence); a Send of several picks says a shared one once, after the picks' own lines, but a note stays on its pick's line, because a note says "it". The browser keeps one choice per need, and a choice sends nothing. After the need rows one teal Send names the chosen picks, "Send 2 picks (display, button)", grey with "Choose a part first." under it while none is chosen.
Its box says each pick, a line two picks share once, and "Spark checks the picks together. If one fails, spark saves none." Its Send writes the row with `keys`, the chosen keys in the page's order, in place of `key`. While it waits the radios are grey and keep their choice, back after "Could not send" or Withdraw. The NOW line's pick keeps its one-click button.

The answer row holds `flow.py run-request`'s `data` unchanged ([a page request](#a-page-request)). The script says it in
the page's words, after "Your last request, <its time in the browser's zone>: <its offer's label, else its kind's words (`request_kinds`), else `request_other`; for picks their count and needs, else "your picks">." (the request lives in the page's database, not in `show`): what ran ok by its kind, the step's first problem (`line`), spark's line for a step that ran and could not run, or why it could not run. A refusal shows as
its code's own words only when `line` is exactly that code's meaning, in grey; any other `line` with `ran: false` shows
as could not run. Picks that ran ok say "Saved as the picks.", picks that ran with problems say first "No pick was saved.", and a `request_not_offered` refusal of picks says that spark cannot save one of them now. Never "done" alone.

To a person, an offer the page sends is a button (`flow_codes.BUTTON_WORD`), or a choice in a need's row for a pick. Name a button by its label, such as click **Build the board**, and say "button" alone only where no label exists. `offer` is spark's code and data word: never say it to the person.

Never take an offer only because `flow.py` lists it. A pick, a drop and a build change files, so say what the effect line says and ask the person first.

## The next step

`show --json` fills `next` with the step of the now offer ([P1030](https://github.com/xmejkal/spark/issues/1510)), else
with the now phase's own step ([P1034](https://github.com/xmejkal/spark/issues/1517)): `{op, argv, why, effects,
needs_yes}`, with `needs_person` and `env` when they apply ([their JSON](json.md)). An empty `next` means that spark has
no step to name: read `data.guide.now`. The `argv` and the `env` are raw, with the whole project path and the store
path, while `data` is masked. Run the step with the script that answers its op. An offer's key and its step's op are two
words on purpose:

| offer key | op | script |
| --- | --- | --- |
| `pick:<need>:<id>` | `pick` | `parts.py` |
| `requirements` | `requirements` | `parts.py` |
| `build` | `build-board` | `check_spine.py` |
| `needs-drop:<need>` | `needs-drop` | `parts.py` |

A pick is the person's choice. Its step has `needs_person: true`, and `why` names the part and the need: ask the person first. The offers in `data.phases` keep their four keys and no step. A phase's own step adds no offer:

| now phase | when | op (script) | `needs_person` |
| --- | --- | --- | --- |
| simulate | no `sim/wokwi.toml` | `build-board` (`check_spine.py`), the build's offer step | no key |
| simulate | no image, an image no run tested, or one older than `firmware/` | first the free step ([P1738](https://github.com/xmejkal/spark/issues/2474), below the table), then `run-scenario` (`run_scenario.py`), one per `sim/scenarios/*.scenario.yaml`. While none is written, it names `sim/scenarios/<name>.scenario.yaml`, and Claude writes that scenario first | the free step: no key; `run-scenario`: true |
| deploy | `not-started`, `partial`, `problems` or `stale` | `look` (`look.py`), with `--no-simulation` when `data.guide.no_simulation` is set | true |
| idea | `stale` (a need was dropped) | `init-project` (`init_project.py`), the brief step, with `needs_yes: true` and `--answers <answers.json>` | no key |
| parts | `not-started` or `partial`, and no one pick offer ([P1141](https://github.com/xmejkal/spark/issues/1676)) | `pick` (`parts.py`), one step with `<need>=<part>` for each need in `data.guide.now.needs`. Claude fills each `<part>` with the person's choice | true |

The simulate's free step is the first of these that is not done yet: `check-firmware` (`check_firmware.py`) while no current record says ok, then `flash-image` (`flash_image.py`) while the `sim/` folder holds no image or `firmware/` changed after it, then the look with `--no-simulation` (`look.py`, `needs_person` true: the person plugs the board in), then `deploy --no-simulation --dry-run` (`deploy.py`: it reads and runs the compile check, and flashes nothing; it writes no record, so the look comes first, or the home would offer the same dry run again). Only the look needs a person. `run-request` runs the build step from the page's button, and refuses `run-scenario` and `look`. The simulate's `next[0]` is the free step, so the NOW line ends `[next: check-firmware]` there, and an agent that reads `next[0]` as the paid run reads `run-scenario` as the step after it: never run it unasked, because it spends Wokwi CI minutes. A deploy ok on the image the project holds now closes the simulate (the home then says nothing is open), though no run tested the image, unless a run failed on it. Each op runs the script
in the table's brackets (`renderers.script_of`, [P1078](https://github.com/xmejkal/spark/issues/1582)). With
`needs_person`, the person acts first: they run a scenario in their own terminal, and it spends Wokwi CI minutes, so ask
before each run. Before a look, they plug the wired board into USB. After a look, `.spark/look.json` (the look's check record) puts one fact first in the deploy phase's lines, "The last look, <time>, <status>: <what it found>.", while it is current; one of another image says only that, and one that cannot be read says why. The page's NOW says the same in its own words (`data.guide.now.says_on_page`) while the look is the next step: no board on USB, did not pass, or read the board and it matches (P1758). Nothing older than the image is said of the board. After a deploy, the deploy phase reads the newest
board log (P1043). Ready seen on the image the project holds now is `ok`, and nothing is open. Ready unknown is `partial` (then, while the firmware is before now, `done` says `firmware (written)`, but not for a lost board after ready; a failed run keeps NOW at `simulate`), ready not seen is `problems`, and so is a flash that did not finish, which wins over `stale` (the board may be erased). Firmware newer than that image, another image or no image is `stale`, which wins over ready not seen; the says line keeps the verdict. Claude acts first on firmware newer than the image and on no image (`by` `["claude"]`), the person's terminal on another image. The cause's words are spark's own, by the code: the log's own sentence, port and console stay in the file. `sim/runs/` is in spark's section of the project's `.gitignore`, so a clone has no board log and shows the deploy `not-started`. The text's NOW line ends with `[<offer key>]`, `[next: <op>]` or `[next: <op>, needs you]`. With no tag, it ends with `now.design_checks` when that holds a text. With a tag, the tag stays last, and that text is its own line under NOW, after the line to type (P1341). The text starts with the guide's lines (NOW, or the line that says nothing is open, then DONE, LATER, the no-simulation line and SET ASIDE), then one line per phase, so its first line is the next step ([P1142](https://github.com/xmejkal/spark/issues/1677)). With neither NOW nor that line (only a test's swapped readers), the first line is DONE.

After an ok run that writes to a project, `parts.py --pick`, `parts.py --move-hold --apply` and `check_spine.py --keep` end `next` with the same steps
([P1035](https://github.com/xmejkal/spark/issues/1518)), after the command's own, and their text with one `next:` line each,
with `, needs you` after the command for a step with `needs_person` or `needs_yes`, as on the NOW line. A run that is not `ok`, a dry run, a build without
`--keep` and a step that runs the same again get none. When show names no step and something is open, `check_spine.py --keep` alone ends its text with show's NOW line, byte for byte, with show's mask ([P1292](https://github.com/xmejkal/spark/issues/1859)); `parts.py` and `run_scenario.py` do not. Claude fills a `<name>`, an `<answers.json>` or a `<part>` before the line runs. Each `next:` line keeps its whole paths and its why, through `flow.py run-request` too (only a token is masked), and a placeholder stands in single quotes, such as `'soil=<part>'` ([P1256](https://github.com/xmejkal/spark/issues/1815)). A follow-up that fails adds `follow-up: <class> raised, the result stands` on stderr. Then, after a run that writes and did not crash or get refused by the write lock (P1909), at any status, and after `deploy.py` too ([P1069](https://github.com/xmejkal/spark/issues/1567), not `--dry-run`, and with no step added), when the project already has `page.html` as a regular file (no folder, FIFO or link), spark writes it again on disk, whole or not at all, and never publishes it (the PO's D16): the text ends with `wrote page.html again: /spark:page publishes it`, and `--json` holds that sentence as a note with `subject` `page.html` (the build's flat `--json` holds no note). A build with `--keep` that kept files writes its own page; one that stopped before it kept anything gets the page written again. A write that fails adds `refresh: <class> raised, page.html not written again, the result stands` on stderr; the old page and the run's status, items, `next`, `data` and text stand.

## A page request

`flow.py run-request` runs the step that the person asked for on the page ([P829](https://github.com/xmejkal/spark/issues/1187)).
The request is one file, `.spark/page-request.json`: one offer, or several picks, one per need ([P1067](https://github.com/xmejkal/spark/issues/1565)).
`flow.py run-request --help` says its shape and its refusals. Write it as the page sent it: never a key or a `seen` of your own, and never join or split its picks.

```sh
python3 "$CLAUDE_PLUGIN_ROOT/scripts/flow.py" run-request --project . --json
```

It reads the file and deletes it at once, so one request runs once at most. A file it cannot delete, and anything that
is no regular file (a folder), runs nothing and is left. Then it reads the flow, as `show` does. It runs the step only
when `seen` is the fingerprint now, each key is one of the offers now, its kind is `pick`, `requirements` or `build`,
and its step's op is `pick`, `requirements` or `build-board`. Several picks run as one pick of all their needs, from the
offers' own steps: any problem saves none. The fingerprint comes first, so a second click on a pick, which is no offer
once it ran, is stale. It runs the offer's step, its argv parsed by the Operation of its op. A step whose argv does not
parse runs nothing. The values come from spark's offers, never from the request: a pick of each part for its need, the
parts list with no `--dry-run` and no `--replies`, so it removes nothing, and the build of the project's `requirements.json`
with `--keep` the project. The step writes what the offer's effect says. A deploy, a simulation, a look or a grant is never an offer here, so a request for one runs nothing. After any run, run `flow.py page`, so the page
carries the new fingerprint (only the build writes the page by itself), and `flow.py show` for the next step.

The envelope has `op` `run-request`. Its `data` holds:

- `for`: the request's id, so the page matches the answer to its click, or `null` when the id is no UUID.
- `key`, `keys` and `label`: the offer's key, the keys that ran in the request's order, and the words of its button. For
  several picks `key` is `null` and `label` joins their labels with `; `. Only an offer spark holds now is named (else `null` and `[]`), so a key that is no offer never reaches the answer.
- `ran`: `true` when the step ran, `false` when nothing ran.
- `status` and `mark`: how the step ended, as a phase's (`ok`, `problems` or `could-not-run`). A refusal is
  `could-not-run`.
- `line`: one sentence. For a step, its first problem or reason, or `ran <label>: ok` when it ended ok. For a refusal,
  the code's meaning below.
- `note`: `null`, or one sentence beside an ok answer. A build that skipped only its simulation, for
  `board_not_in_wokwi`, built the board, sheet and pin map, and the guide counts it done ([P1008](https://github.com/xmejkal/spark/issues/1467)). A build skipped for `pin_not_in_wokwi_part` (P999) or `stand_in_definition_missing` (P744) is `ok` with no `note` today; read its stage's `detail` for the pin or for what to keep.
  Its `status` is `ok`, `line` is `ran <label>: ok` and `note` is that code's meaning. Since [P1207](https://github.com/xmejkal/spark/issues/1756) the build itself is `ok`,
  so the envelope has no `unchecked` item for it and the run exits 0, not 2. A parts-list write's `note` is its notes joined by `; `, only when ok, such as the
  entries it kept that no pick explains ([P1139](https://github.com/xmejkal/spark/issues/1674)). A pick's notes never reach it.
- `fingerprint`: the fingerprint after the run, the whole sha256.

The text output starts with `ran <label>: <status word>`, the word of `data.status`. A step's own `problems` and `unchecked` items are the
envelope's. A refusal is one `unchecked` item, and its fix tells you what to do:

| code | meaning | what to do |
| --- | --- | --- |
| `request_malformed` | the request file is missing, is no regular file or no JSON object, holds an id, key or seen that cannot be read, or could not be deleted, so nothing ran | write the page's request to the file as the page sent it; if it was written that way, ask the person to click again |
| `request_in_chat` | the key is a need's drop or a chat offer, which are asked in the chat | tell Claude in the chat, for example: drop the light need |
| `request_stale` | the project changed after the page was read: `seen` is not the fingerprint now | write the page again with `flow.py page`, then click again |
| `request_not_offered` | spark cannot run a key now, the page never runs its kind or its step's op, the step's argv does not parse, or a request of picks names a key that is no pick or two picks of one need | write the page again with `flow.py page`; after a reload the page shows only the steps spark can run now |
| `request_secrets_unreadable` | a secrets file in `firmware/` cannot be read or parsed, so spark cannot mask its values; the item's subject names it | repair or remove that file, then click again |

A stale refusal is normal: a second Build from the same page is stale once the first one ran. The exit is 0 when the step
ran ok, 1 when it ran with problems and 2 when nothing ran or the step could not run, also for a build with a `note`. Only a wrong argument answers with no `data`.

## The published page

`/spark:page` publishes the page and carries its requests ([P829](https://github.com/xmejkal/spark/issues/1187),
[`commands/page.md`](../../../commands/page.md), [the how-to](../artifact-how-to.md)). It is the only command that publishes or republishes the page. It reads with `flow.py show --json` and takes no fact from `page.html`, which it reads only to publish. In this order:

1. The first time, `data.artifact` is `null`. On the person's yes: `flow.py page`, `publish_files` with `page.html` as `index.html` and `data.title`, then at once
   `flow.py page --artifact ID`, which keeps the id, so a step that fails after it never leaves a second Artifact. Then
   `declare_capabilities` with `{"db": {"rules": [{"path": "", "read": "view", "write": "owner"}]}, "user": {}}`
   (viewers read, only the owner writes, and the script asks who views).
2. The id from `show`'s `data.artifact`, then the ten newest rows of `requests` by `at`, and the rows of `answers` whose `for` is one of their ids. For each
   request with no answer, the oldest first: the row to `.spark/page-request.json` as the page wrote it,
   `flow.py run-request` in the foreground, `flow.py page`, the republish, and last the answer row `answers/<id>`,
   `run-request`'s `data` unchanged. A refusal goes on to the next request; a step that ran with problems or could not
   run stops the turn. With no request waiting, the page is still written and republished.
3. A republish is `get_artifact` (its version, and its `read` as `shared_live` when shared), `list_files`, then
   `publish_files` with that `base_version`. An Artifact that is not found is gone: the person is asked whether to
   publish again, and a new `--artifact` replaces the id.

The answer comes after the republish, so the page that shows it is already the new one when the person reloads. A
republish with `publish_files` keeps the database's rows and the declaration: checked on 2026-11-21, a row written before
the republish read back the same after it.
