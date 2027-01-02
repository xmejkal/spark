<!-- made by tools/need_map.py; change the notes or the marks in the code, then run it -->
# The map of needs

Each need of spark with its stories, and for each story the spec, the code, the screens and the tests that are there. 14 needs, 38 stories. 9 stories have no code, 14 no screen, 10 no test and 18 no spec.

A link says that a file is about the story. It does not say that the story works to its end: that is in [What works today](../../README.md#what-works-today), and the column "Still missing" says what is known to lack.

## What is missing, in the order of the releases

Inside a release, what has no code comes first. A story with nothing missing is not here. "In a chat" is what an AI runs for real through the MCP server. In a terminal it reaches every Operation. One Operation can run others: `check-design` runs the checks, and `build-board` runs each stage of the build.

### The basic journey: from an idea in words to a lit LED on a breadboard (v0.10 and v0.11).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [flash after my yes](../../notes/story-flash-after-my-yes.md) | the page offers the dry run only, because a flash erases the board |  | all 3 |
| [say what i own](../../notes/story-say-what-i-own.md) | only orders of DFRobot can be imported |  | 1 of 4, not `step`, `drawer-import`, `function-set` |
| [simulate first](../../notes/story-simulate-first.md) | the page and the chat offer the dry run only, because a real run spends Wokwi minutes |  | none of 1 |
| [wire from the sheet](../../notes/story-wire-from-the-sheet.md) | no record shows an external LED lit on a breadboard that was wired from the sheet |  | 1 of 2, not `write-breadboard-sheet` |
| [agent reads the same state](../../notes/story-agent-reads-the-same-state.md) |  | spec | all 1 |
| [build the design](../../notes/story-build-the-design.md) |  | spec | 1 of 5, not `list-boards`, `assign-pins`, `emit-board`, `emit-footprint` |
| [check my own design](../../notes/story-check-my-own-design.md) |  | spec | 1 of 2, not `compare-design` |
| [check the design](../../notes/story-check-the-design.md) |  | spec | 1 of 4, not `check-footprints`, `check-physics`, `check-vendor-pins` |
| [name a part from a photo](../../notes/story-name-a-part-from-a-photo.md) |  | screen, test, spec | nothing |
| [refuse a wrong board](../../notes/story-refuse-a-wrong-board.md) |  | spec | all 1 |
| [research a missing part](../../notes/story-research-a-missing-part.md) |  | screen | none of 13 |
| [run code live](../../notes/story-run-code-live.md) |  | screen | none of 6 |
| [shopping list](../../notes/story-shopping-list.md) |  | spec | all 1 |

### Each step of the journey tells the truth (v0.11.2, v0.11.3 and v0.11.4).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [every signal is driven](../../notes/story-every-signal-is-driven.md) | the check says that a pin name is imported, not that the firmware drives it | code, screen, test, spec | nothing |
| [look without a restart](../../notes/story-look-without-a-restart.md) | each look restarts the board | code, screen, test, spec | nothing |
| [keep my picks on the page](../../notes/story-keep-my-picks-on-the-page.md) | nobody has walked it from a goal to a kept file |  | all 2 |
| [sheet says out of date](../../notes/story-sheet-says-out-of-date.md) |  | spec | all 1 |

### The board turns: the breadboard and the perfboard in 3D (v0.12.0).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [turn the board in 3d](../../notes/story-turn-the-board-in-3d.md) | the perfboard has no 3D view, and a part moves only in 2D |  | all 2 |

### Pick my board, and simulate for free (v0.12.1).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [choose my breadboard](../../notes/story-choose-my-breadboard.md) | Spark picks the breadboard that it draws, and a person cannot | code, screen, test, spec | nothing |
| [simulate for free](../../notes/story-simulate-for-free.md) | a scenario runs only in the cloud of Wokwi | code, screen, test | nothing |

### My drawer shows what each part is (v0.13.0).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [find a part in the drawer](../../notes/story-find-a-part-in-the-drawer.md) | a row of the drawer has no detail with the 3D model of its part | spec | all 2 |

### One look, approved, with settings that I can find (v0.14.0 to v0.14.2).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [screen says why](../../notes/story-screen-says-why.md) | planned for v0.14.2, with no design yet | code, screen, test, spec | nothing |
| [settings in one place](../../notes/story-settings-in-one-place.md) | designed, and no pane is built | code, screen, test | nothing |
| [one next step](../../notes/story-one-next-step.md) | the walk of 2026-12-13 saw two next steps at once on the project screen | spec | all 1 |

### Beyond one terminal: the browser and claude.ai (v0.15 and v0.16).

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [whole journey in the browser](../../notes/story-whole-journey-in-the-browser.md) | research, the drawer import, a real simulation and the flash still need a terminal |  | nothing |

### Later: order a board, print a case, share parts, and a stranger's first install.

| story | still missing | has no | in a chat |
| --- | --- | --- | --- |
| [print a case](../../notes/story-print-a-case.md) | a trial made one case from one project, with heights typed by hand | code, screen, test | nothing |
| [stranger gets there](../../notes/story-stranger-gets-there.md) | no person outside the project has walked it | code, test, spec | nothing |
| [watch the ai do it](../../notes/story-watch-the-ai-do-it.md) | nobody has said yet what the person sees while the AI works | code, screen, test, spec | nothing |
| [change in the middle](../../notes/story-change-in-the-middle.md) | Spark says what is out of date after a changed need, and no version holds the rest | screen | none of 2 |
| [order a board](../../notes/story-order-a-board.md) | a tested project gets no order files | screen, spec | none of 1 |
| [share a module](../../notes/story-share-a-module.md) | a record goes into the project or into the library of Spark, and there is no shared store | screen, spec | none of 1 |

## Every need

### A person whom we do not know installs Spark and gets to running firmware from the README alone.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [install and start](../../notes/story-install-and-start.md): I install Spark in Claude Code, and it adds the tools that it needs after my yes. | [2026-10-03-tools-design.md](../../docs/2026-10-03-tools-design.md) | `manage-tools`, `init-project` | none on purpose: it happens in the terminal and in Claude | [test_clean_install.py](../../tests/test_clean_install.py), [test_init_project.py](../../tests/test_init_project.py), [test_tools.py](../../tests/test_tools.py) |
| [stranger gets there](../../notes/story-stranger-gets-there.md): A person whom we do not know gets to running firmware, with nobody to help. ([#159](https://github.com/xmejkal/spark/issues/159)) | none | none | none on purpose: a person walks it | none |

### I use Spark wherever I am: in Claude, in a browser or on a phone.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [whole journey in the browser](../../notes/story-whole-journey-in-the-browser.md): I go through the whole journey in a browser or in claude.ai. ([#2408](https://github.com/xmejkal/spark/issues/2408)) | [README.md](../../docs/discovery/2026-11-29-p1391-frontend/README.md) | only the screen | [maker_mode.ts](../../screens/src/maker_mode.ts), [spark_web_bridge.ts](../../screens/src/spark_web_bridge.ts) | [test_browser_walk.py](../../tests/test_browser_walk.py) |

### I test on a breadboard before anybody offers me a printed board.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [build the design](../../notes/story-build-the-design.md): From my parts, Spark makes the wiring sheet, the pin map, the simulation and a first board. | none | `list-boards`, `assign-pins`, `emit-board`, `emit-footprint`, `build-board` | [build_view.ts](../../screens/src/build_view.ts), [requirements_view.ts](../../screens/src/requirements_view.ts) | [build_view.test.ts](../../screens/tests/build_view.test.ts), [test_build_service.py](../../tests/test_build_service.py), [test_journey_basic.py](../../tests/test_journey_basic.py) |
| [simulate first](../../notes/story-simulate-first.md): My firmware runs in a simulator before I flash it. | [README.md](../../docs/discovery/2026-11-26-p1190-simulation/README.md) | `run-scenario` | [scenario_view.ts](../../screens/src/scenario_view.ts) | [scenario_view.test.ts](../../screens/tests/scenario_view.test.ts), [test_firmware_scenario.py](../../tests/test_firmware_scenario.py), [test_run_scenario.py](../../tests/test_run_scenario.py) |
| [turn the board in 3d](../../notes/story-turn-the-board-in-3d.md): I turn the board in 3D, and it shows the wiring step that I am on. ([#2777](https://github.com/xmejkal/spark/issues/2777)) | [plan.md](../../docs/discovery/2026-12-11-p1197-3d-releases/plan.md) | `show-model`, `show-layout` | [switch_3d.ts](../../screens/src/switch_3d.ts), [viewer_3d.ts](../../screens/src/viewer_3d.ts) | [board_3d.test.ts](../../screens/tests/board_3d.test.ts), [switch_3d.test.ts](../../screens/tests/switch_3d.test.ts), [test_show_model.py](../../tests/test_show_model.py) |
| [wire from the sheet](../../notes/story-wire-from-the-sheet.md): I wire one step at a time, by the labels that are printed on my board. | [plan.md](../../docs/discovery/2026-10-16-p267-drawn-breadboard/plan.md) | `show-layout`, `write-breadboard-sheet` | [player.ts](../../screens/src/player.ts), [screen.ts](../../screens/src/screen.ts) | [player.test.ts](../../screens/tests/player.test.ts), [test_breadboard.py](../../tests/test_breadboard.py), [test_wiring_data.py](../../tests/test_wiring_data.py) |

### I change my mind in the middle and nothing old stays behind.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [change in the middle](../../notes/story-change-in-the-middle.md): I add a part in the middle, and Spark names what is out of date and makes it again after my yes. | [finding.md](../../docs/discovery/2026-11-25-p1160-take-back-chain/finding.md) | `needs-drop`, `move-hold` | none | [test_needs_basis.py](../../tests/test_needs_basis.py), [test_needs_dropped.py](../../tests/test_needs_dropped.py) |
| [sheet says out of date](../../notes/story-sheet-says-out-of-date.md): When I move a part, the view says every time that the sheet is out of date. ([#2816](https://github.com/xmejkal/spark/issues/2816)) | none | `show-layout` | [board_notes.ts](../../screens/src/board_notes.ts) | [board_notes.test.ts](../../screens/tests/board_notes.test.ts), [test_show_layout.py](../../tests/test_show_layout.py) |

### My firmware is written in the conversation. Spark gives it facts, such as the pins, and never behaviour.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [check my own design](../../notes/story-check-my-own-design.md): I drew a board by hand, and Spark checks it. | none | `check-design`, `compare-design` | [design_check_view.ts](../../screens/src/design_check_view.ts) | [test_compare_design.py](../../tests/test_compare_design.py) |
| [firmware uses the pin map](../../notes/story-firmware-uses-the-pin-map.md): My firmware takes its pins from Spark's file, so the code and the wires agree. | [2026-10-01-firmware-and-tests.md](../../docs/archive/2026-10-01-firmware-and-tests.md) | `check-firmware` | [check_view.ts](../../screens/src/check_view.ts) | [check_view.test.ts](../../screens/tests/check_view.test.ts), [test_check_firmware.py](../../tests/test_check_firmware.py), [test_pin_map_uses.py](../../tests/test_pin_map_uses.py) |

### It costs me nothing, runs on my computer, and names any cost before it comes.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [simulate for free](../../notes/story-simulate-for-free.md): The simulation runs on my own computer and costs nothing. ([#2954](https://github.com/xmejkal/spark/issues/2954)) | [finding.md](../../docs/discovery/2026-10-18-p295-own-simulator/finding.md) | none | none | none |

### Nothing is written to my board, ordered or paid without my yes.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [flash after my yes](../../notes/story-flash-after-my-yes.md): Spark looks at the connected board, says what it will do, and flashes only after my yes. | [brief.md](../../docs/discovery/2026-10-13-p218-deploy-and-board/brief.md) | `flash-image`, `look`, `deploy` | [deploy_view.ts](../../screens/src/deploy_view.ts), [image_view.ts](../../screens/src/image_view.ts), [look_view.ts](../../screens/src/look_view.ts) | [deploy_view.test.ts](../../screens/tests/deploy_view.test.ts), [test_deploy.py](../../tests/test_deploy.py), [test_deploy_gate.py](../../tests/test_deploy_gate.py), [test_look.py](../../tests/test_look.py) |
| [look without a restart](../../notes/story-look-without-a-restart.md): Spark looks at a board that it knows, and my running program goes on. ([#2660](https://github.com/xmejkal/spark/issues/2660)) | none | none | none | none |

### Spark says what it does not know, and never guesses a pin, a size or a result.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [check the design](../../notes/story-check-the-design.md): One command checks the design, and a check that was not able to look never says that all is well. | none | `check-design`, `check-footprints`, `check-physics`, `check-vendor-pins` | [design_check_view.ts](../../screens/src/design_check_view.ts) | [design_check_view.test.ts](../../screens/tests/design_check_view.test.ts), [test_check_all.py](../../tests/test_check_all.py), [test_check_operations.py](../../tests/test_check_operations.py), [test_check_physics.py](../../tests/test_check_physics.py) |
| [choose my breadboard](../../notes/story-choose-my-breadboard.md): I choose the exact breadboard that I have, and Spark draws that one. ([#2935](https://github.com/xmejkal/spark/issues/2935)) | none | none | none | none |
| [every signal is driven](../../notes/story-every-signal-is-driven.md): Spark says which part my firmware never uses. ([#2923](https://github.com/xmejkal/spark/issues/2923)) | none | none | none | none |
| [refuse a wrong board](../../notes/story-refuse-a-wrong-board.md): When two power rails are joined by mistake, Spark refuses the design in one sentence. ([#2716](https://github.com/xmejkal/spark/issues/2716)) | none | `build-board` | [build_view.ts](../../screens/src/build_view.ts) | [test_breadboard_steps.py](../../tests/test_breadboard_steps.py) |
| [research a missing part](../../notes/story-research-a-missing-part.md): When Spark does not know a part, it reads the maker's own documents and keeps each fact with its source. | [design.md](../../docs/discovery/2026-11-10-p735-dfrobot-records/design.md) | `unverified`, `skeleton`, `sources`, `fetch`, `find-documents`, `keep`, `read`, `kept`, `index-passages`, `find-passages`, `fact-set`, `show-run-cost`, `research-part` | none | [test_find_documents.py](../../tests/test_find_documents.py), [test_passages.py](../../tests/test_passages.py), [test_research.py](../../tests/test_research.py) |
| [screen says why](../../notes/story-screen-says-why.md): Each screen says why it shows what it shows. | none | none | none | none |

### I share good modules, parts and boards with other people, and use theirs.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [share a module](../../notes/story-share-a-module.md): I share a module from my store, and another person builds with it. ([#123](https://github.com/xmejkal/spark/issues/123)) | none | `promote` | none | [test_parts.py](../../tests/test_parts.py) |

### From the same talk I get a board that I can order and a case that I can print.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [order a board](../../notes/story-order-a-board.md): When the gadget works, I get files that a board factory takes. ([#2949](https://github.com/xmejkal/spark/issues/2949)) | none | `check-bom` | none | [test_check_bom.py](../../tests/test_check_bom.py), [test_fab.py](../../tests/test_fab.py) |
| [print a case](../../notes/story-print-a-case.md): I get a simple case that fits my board, ready to print. ([#1911](https://github.com/xmejkal/spark/issues/1911)) | [finding.md](../../docs/discovery/2026-12-11-p1890-cover/finding.md) | none | none | none |
| [solder on a perfboard](../../notes/story-solder-on-a-perfboard.md): Spark plans the same gadget on a perfboard, with its trails on two sides. | [design.md](../../docs/discovery/2026-11-28-perfboard-step/design.md) | `show-layout`, `add-surface` | [add_surface_view.ts](../../screens/src/add_surface_view.ts), [faces.ts](../../screens/src/faces.ts), [trail_mover.ts](../../screens/src/trail_mover.ts) | [add_surface_view.test.ts](../../screens/tests/add_surface_view.test.ts), [faces.test.ts](../../screens/tests/faces.test.ts), [test_add_surface.py](../../tests/test_add_surface.py), [test_perfboard_trails.py](../../tests/test_perfboard_trails.py) |

### I start from a vague idea in words, and Spark helps me to say what the gadget must do.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [idea to needs](../../notes/story-idea-to-needs.md): I say what I want to make, answer at most three questions, and get a short list of needs. | [2026-10-04-store-design.md](../../docs/2026-10-04-store-design.md) | `needs`, `needs-set` | [needs_view.ts](../../screens/src/needs_view.ts) | [test_needs.py](../../tests/test_needs.py) |

### Claude and I try things live on the real board.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [run code live](../../notes/story-run-code-live.md): After I allow it for some minutes in my terminal, Claude runs a line of code on my board over USB. | [shape-for-design.md](../../docs/discovery/2026-10-15-p235-live-on-board/shape-for-design.md) | `issue-grant`, `check-grant`, `live`, `reach`, `show-bench`, `disallow-direct-flashing` | none | [test_board_live.py](../../tests/test_board_live.py), [test_grant.py](../../tests/test_grant.py), [test_live.py](../../tests/test_live.py) |

### Spark knows what I own and uses that first.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [find a part in the drawer](../../notes/story-find-a-part-in-the-drawer.md): I open my drawer on a page, find a module by what it does and turn its 3D model. ([#2866](https://github.com/xmejkal/spark/issues/2866)) | none | `show-model`, `drawer` | [drawer_view.ts](../../screens/src/drawer_view.ts) | [drawer_view.test.ts](../../screens/tests/drawer_view.test.ts) |
| [name a part from a photo](../../notes/story-name-a-part-from-a-photo.md): I show a photo of a module, and Spark says which part it is. | none | [identify.md](../../commands/identify.md) | none | none |
| [pick a part per need](../../notes/story-pick-a-part-per-need.md): For each need I see my own parts first, and I pick one. | [2026-10-12-p211-matching-design.md](../../docs/2026-10-12-p211-matching-design.md) | `need`, `match`, `offer`, `pick` | [needs_view.ts](../../screens/src/needs_view.ts) | [needs_view.test.ts](../../screens/tests/needs_view.test.ts), [test_matching.py](../../tests/test_matching.py) |
| [say what i own](../../notes/story-say-what-i-own.md): I say in plain words what I own, and Spark keeps it in my drawer. | [2026-10-04-store-design.md](../../docs/2026-10-04-store-design.md) | `step`, `drawer-set`, `drawer-import`, `function-set` | [drawer_view.ts](../../screens/src/drawer_view.ts) | [drawer_view.test.ts](../../screens/tests/drawer_view.test.ts), [test_drawer.py](../../tests/test_drawer.py) |
| [shopping list](../../notes/story-shopping-list.md): I get a list of the parts that I still have to buy. ([#2725](https://github.com/xmejkal/spark/issues/2725)) | none | `shopping-list` | [shopping_view.ts](../../screens/src/shopping_view.ts) | [shopping_view.test.ts](../../screens/tests/shopping_view.test.ts), [test_shopping_list.py](../../tests/test_shopping_list.py), [test_to_get.py](../../tests/test_to_get.py) |

### I can do everything by myself, and it goes much better together with an AI.

| story | spec | code | screens | tests |
| --- | --- | --- | --- | --- |
| [agent reads the same state](../../notes/story-agent-reads-the-same-state.md): An agent gets each answer as data, with its result and the next step. | none | `show-flow` | none on purpose: it is for an agent | [test_flow.py](../../tests/test_flow.py), [test_json_contracts.py](../../tests/test_json_contracts.py) |
| [keep my picks on the page](../../notes/story-keep-my-picks-on-the-page.md): I type a goal in Claude, then pick, keep and build on the web page. ([#2922](https://github.com/xmejkal/spark/issues/2922)) | [design.md](../../docs/discovery/2026-11-23-p1038-page-design/design.md) | `requirements`, `tally` | [needs_view.ts](../../screens/src/needs_view.ts), [requirements_view.ts](../../screens/src/requirements_view.ts) | [requirements_view.test.ts](../../screens/tests/requirements_view.test.ts) |
| [move parts on the board](../../notes/story-move-parts-on-the-board.md): I move or turn a part on the picture, take it back, and the next build keeps it. | [brief.md](../../docs/discovery/2026-11-26-p1199-layout-core/brief.md) | `show-layout`, `edit-layout`, `undo-layout-edit`, `redo-layout-edit` | [breadboard_mover.ts](../../screens/src/breadboard_mover.ts), [history_line.ts](../../screens/src/history_line.ts) | [breadboard_drag.test.ts](../../screens/tests/breadboard_drag.test.ts), [test_edit_layout.py](../../tests/test_edit_layout.py), [test_undo_layout_edit.py](../../tests/test_undo_layout_edit.py) |
| [one next step](../../notes/story-one-next-step.md): The project screen names one next step, with one button. ([#2963](https://github.com/xmejkal/spark/issues/2963)) | none | `show-flow` | [flow_view.ts](../../screens/src/flow_view.ts) | [flow_view.test.ts](../../screens/tests/flow_view.test.ts) |
| [see what comes next](../../notes/story-see-what-comes-next.md): I see each step of my project, what is done and the one next step. | [brief.md](../../docs/discovery/2026-11-17-p867-journey-redefined/brief.md) | `show-flow`, `write-flow-page`, `run-request` | [flow_view.ts](../../screens/src/flow_view.ts) | [flow_view.test.ts](../../screens/tests/flow_view.test.ts), [test_flow.py](../../tests/test_flow.py), [test_flow_page.py](../../tests/test_flow_page.py) |
| [settings in one place](../../notes/story-settings-in-one-place.md): I find my settings in one place and change them there. ([#2871](https://github.com/xmejkal/spark/issues/2871)) | [brief.md](../../docs/discovery/2026-11-26-p1194-settings/brief.md) | none | none | none |
| [watch the ai do it](../../notes/story-watch-the-ai-do-it.md): The AI does the steps, and I only watch and confirm. | none | none | none | none |
