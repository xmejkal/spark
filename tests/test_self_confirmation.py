"""
The suite cannot pass by asking the code to confirm itself (P54).

The way it could, found by an outside reading rather than by any test:

* **A test that builds its expected value from the module under test.** `test_flash_image` read
  the filesystem back at `image_builder.FILESYSTEM_OFFSET` — the very number the module wrote it at.
  Move the offset and the test moves with it; the one figure that must match MicroPython's own
  partition table was guarded by nothing. Mutation testing is blind to this by construction: a
  mutation on the constant moves both sides of the assertion.
It is mechanical, so it is a test: a reading that needs an agent is not run, and one that runs in a
second is. A second test here asked every shipped file to be named by a mutation table; P208 (the PO, 2026-10-12)
retired it with the per-change tables.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = {path.stem for path in (ROOT / "scripts").rglob("*.py") if "stand_in" not in path.parts and path.name != "__init__.py"}

#: Names that are vocabulary, not values: the outcomes every tool shares, which a test MUST name
#: rather than restate — `outcomes.py` is where they are decided, and every script re-exports them.
VOCABULARY = {"OK", "PROBLEMS", "COULD_NOT_RUN", "SKIPPED", "EXIT_OK", "EXIT_PROBLEMS",
              "EXIT_COULD_NOT_RUN", "EXIT_FOR", "STATUS_FOR", "EXIT_IMPOSSIBLE", "EXIT_MISMATCH",
              "EXIT_INVALID"}

#: A module constant a test may read, and why that is not the test confirming the code by itself.
#: Every entry is a reason someone can argue with; an unlisted one fails, naming file and line.
SAMENESS = "the claim is that two modules share ONE object (assertIs) — sameness, not a value"
AGREEMENT = ("compared with a second source that has to say the same — the data file, a document, "
             "another module — so a wrong value fails as disagreement")
STRUCTURE = "a path, a fixture or a registry the test walks — where to look, not what to expect"
RELATION = ("a relation between tuning numbers (this costs less than that), which is the design "
            "decision itself; the numbers' values are not the expectation")
PINNED = "pinned to the literal in the same assertion: the literal is the expectation, the name is read to be checked"
PROPERTY = "a property of the words (they name no op, no script and no Claude beside a press), not their value (P1758)"
MAY_READ = {
    "part_facts.BOARDS_OF_HOLES": PINNED + " (test_parts' exempt test); does_something_for_the_board reads it so the "
                                  "exemption is the code's one list, not a second (P1892)",
    "page_words.NO_OPEN_PHASE_ON_PAGE": PROPERTY + "; and " + PINNED,
    "page_words.BUILD_FIRST_ON_PAGE": PROPERTY,
    "page_words.NO_PERFBOARD_SAYS_ON_PAGE": PROPERTY,
    "page_words.NEXT_FREE_STEP_ON_PAGE": PROPERTY + "; and " + PINNED,
    "page_words.LOOK_AFTER_ON_PAGE": PROPERTY + "; and " + PINNED + " (P1758 PR 2: each row is read once, filled with the time)",
    "list_needs.NO_NEEDS_ON_PAGE": AGREEMENT + " (P1758: it starts with the home's page words for no goal)",
    "surface_kind.SCENE_SCHEMA": AGREEMENT + " (P1237: a real show-layout answer is walked against it, and data_keys and the kind's keys are compared with its keys)",
    "renderers.OP_VERBS": AGREEMENT + " (P1237 L3: each op with a verb has its script in OP_SCRIPTS, and layout.VERBS runs that op)",
    "renderers.OP_SCRIPTS": AGREEMENT + " (P1237 L3: it holds each op of OP_VERBS)",
    "layout.VERBS": AGREEMENT + " (P1237 L3: the verb of OP_VERBS runs the Operation of its op)",
    "layout_operations.OPERATIONS": STRUCTURE + " (P1237: the layout area's table of Operations, which the catalogue walks)",
    "planned_layout.DRAWING_RENDERERS": SAMENESS + " (P1237: the JSON scene draws with the sheet's own SVG renderer)",
    "outcomes.RECORDED": PINNED, "outcomes.NONE_RECORDED": PINNED, "outcomes.NOT_CHECKED": PINNED,
    "outcomes.NOT_CHECKED_MESSAGE": PINNED,
    "drawing.CODES": PINNED,
    "check_spine.HELP": STRUCTURE + ": the CLI's HelpText a test runs the build through, so the wiring it tests is main's (P1035)",
    "storage.NAMESPACES": PINNED + ": the two served namespaces as a literal tuple; and " + AGREEMENT
                          + ": with storage.OUTSIDE, against store.PLACES, so a new place fails until it is classified (P1036)",
    "storage.OUTSIDE": AGREEMENT + ": with storage.NAMESPACES, against store.PLACES, the store's own places (P1036)",
    "store.PLACES": AGREEMENT + ": the second source that storage.NAMESPACES and storage.OUTSIDE together must equal (P1036)",
    "flow_codes.SENDABLE": PINNED + " (P1134: compared with a literal tuple); and " + AGREEMENT + ": the keys of the two tables of words",
    "page_script_words.LAST_REQUEST_KINDS": AGREEMENT + " (P1134): its keys against SENDABLE, which the page's words are for",
    "page_script_words.RAN_OK_SAYS": AGREEMENT + " (P1134): its keys against SENDABLE, which the page's words are for",
    "flow_codes.OFFER_KINDS": AGREEMENT + ": its kinds against the design basis's offers, in order, and one row swapped to show the "
                              "basis reads it when it is called; each phase, label, op, from_page and tell is a literal (P1115). "
                              "The flow's table test pins its kinds to a literal list and walks its rows for the rules of a tell (P1122)",
    "flow_codes.CHAT_NOW": STRUCTURE + ": the test walks its values to check each has a tell in OFFER_KINDS; the set of keys is a "
                           "literal, and each (phase, value) row is a guide test with a literal key (P1122)",
    "store.PLAIN": STRUCTURE + ": the key rule each served namespace's name is checked against, not an expectation (P1036)",
    "storage.UNREADABLE": STRUCTURE + ": the fixture a test plants for an entry that cannot be read, an input (P1036)",
    "board_emitter.SCHEMATIC_STAGE": "the stage a refused input names, looked up in the build's table: the code under test (P852)",
    "board_emitter.FOOTPRINT_STAGE": "the stage a refused input names, looked up in the build's table: the code under test (P852)",
    "drawing.NO_DRAWING_FACT": "the Code object under test (P945): its type, its word and its fix filled with a record, each "
                               "compared with a literal; never a value the test takes as its own expectation",
    "drawing.NO_HOLE_LEFT": "the code a faked \"no room\" refusal must carry (P783: the code is required); it is carried, but no "
                            "assertion compares it: a fixture, not the expectation",
    "part_pictures.OWN_ID": "the form a test hands `is_gradient_id` as its argument: the code under test, an input; each result "
                            "is a literal true or false (P1450 L2)",
    "part_pictures.DRAWN_ID": "the form a test hands `is_gradient_id` as its argument, or matches a drawn id against: the code "
                              "under test, an input; each result is a literal true or false (P1450 L2)",
    "board_live.EXIT_FOR_ANSWER": STRUCTURE, "board_live.RAN": STRUCTURE,
    "design_operations.OPERATIONS": STRUCTURE + " (P726: the ops on the core, each checked against its parts.OPERATIONS row)",
    "bench.OPERATIONS": STRUCTURE + " (P919: scripts/bench.py made `bench` a scripts/ name, and the look's test walks the bench area's ops)",
    "sourcing_operations.OPERATIONS": STRUCTURE + " (P726 PR 2: the fifteen part ops on the core, each checked against its parts.OPERATIONS row)",
    "codes.INPUT_UNREADABLE": "a code's NAME, the word an agent decides on — vocabulary, not a value",
    "codes.NOT_SERVED": PINNED + " (P1402: its word, meaning and fix, in test_core's one assertion)",
    "codes.NOT_SERVED_PATH": PINNED + " (P1402: its word, meaning and fix, in test_core's one assertion)",
    "codes.NEEDS_YES": PINNED + " (P1402, P1430: its word, meaning and fix, in test_core's one assertion)",
    "codes.BAD_ARGUMENT_VALUES": PINNED + " (P1402: its word, meaning and fix, in test_core's one assertion)",
    "codes.NOT_SERVED_NO_PRESET": PINNED + " (P1402: its word, meaning and fix, in test_core's one assertion)",
    "codes.NOT_SERVED_BEYOND_WRITES": PINNED + " (P1402: its word, meaning and fix, in test_core's one assertion)",
    "parts.HELP": "parts.py's own HelpText, given to run_cli so a test prints as parts.py prints — a fixture, not a value",
    "board_console.READ_CONSOLE": "the script the test runs against a fake serial module: the code under test, not the expectation",
    "board_connection.QUIET_MPREMOTE": "the script the quiet connection runs, which a test compiles and finds in the commands run: the code under test, not the expectation (P1007)",
    "image_evidence.COMPILE_CHILD": "the compile child's script, which the fake run answers for and the world's `ran` must hold, its flags "
                                   "literals beside it: the code under test, not the expectation (P458)",
    "ready_probe.HASH_FILES": "the board code under test, rendered; the words it must print are literals in the test (P260)",
    "known_board.LOOK": "the touch a test judges with, its words checked against literals: the code under test, not the expectation (P892)",
    "known_board.DEPLOY": "the touch a test judges with, its words checked against literals: the code under test, not the expectation (P892)",
    "known_board.GRANT": "the touch a test judges with, its words checked against literals: the code under test, not the expectation (P892)",
    "known_board.REACH": "the touch a test judges with, its words checked against literals: the code under test, not the expectation (P892)",
    "known_board.LIVE": "the touch a test judges with, its words checked against literals: the code under test, not the expectation (P892)",
    "pin_assigner.BUS_LINES": SAMENESS, "part_rules.BUSES": SAMENESS,
    "pin_assigner.CAPABILITIES": SAMENESS, "part_rules.CAPABILITIES": SAMENESS,
    "build_check.PACKAGE_POWER_W": SAMENESS, "physics_check.PACKAGE_POWER_W": SAMENESS,
    "project_setup.CIRCUIT_PATHS": SAMENESS, "loader.CIRCUIT_PATHS": SAMENESS,
    "check.CONVENTIONS": AGREEMENT, "board_sections.VIA_HOLE_MM": AGREEMENT,
    "board_sections.VIA_PAD_MM": AGREEMENT, "copper.COPPER_THICKNESS_MM": AGREEMENT,
    "project_setup.PINNED_TSCI": AGREEMENT + "; that the version EXISTS is P51's cold run, not this",
    "project_setup.PINNED_CORE": AGREEMENT + "; that the version EXISTS is P51's cold run, not this",
    "physics_check.I2C_RISE_CONSTANT": "asserted against ln(0.7/0.3), computed in the test from the I2C specification",
    "physics_check.VOLTAGE_DERATING": "an ordering the engineering requires (a tantalum is derated harder than a ceramic)",
    "copper.MIN_TRACE_WIDTH_MM": "a floor the result must exceed — the property, not the value",
    "copper.DEFAULT_RISE_C": "an input to the arithmetic under test, whose expected result (2.9 A) is a literal",
    "footprint_emitter.PLATING_THICKNESS_MM": "the plated-hole rule's own inputs, which test_fab pins to the data file",
    "footprint_emitter.HEADER_PIN_DIAGONAL_MM": "the plated-hole rule's own inputs, which test_fab pins to the data file",
    "brief_choices.DEFAULT_VENDOR_ORDER":
        "the claim is the FALLBACK: with nothing configured, the default is what is used",
    "pin_assigner.ROLE_PENALTY": RELATION, "pin_assigner.CAPABILITY_COST": RELATION,
    "pin_assigner.CONFLICTING_ROLES": RELATION + "; and every priced role must be a role boards may declare",
    "board_records.PIN_ROLES": "the vocabulary of roles a board may declare, checked against what pin_assigner prices",
    "board_records.CONSOLE_UART": "a role's NAME, used to build a fixture — vocabulary, not a value",
    "board_records.ONBOARD_LED": "a role's NAME, used to build a fixture — vocabulary, not a value",
    "board_records.ONBOARD_BUTTON": "a role's NAME, used to build a fixture — vocabulary, not a value",
    "board_records.ONBOARD_DISPLAY": "a role's NAME, used to build a fixture — vocabulary, not a value",
    "board_records.ONBOARD_BATTERY_SENSE": "a role's NAME, used to build a fixture — vocabulary, not a value",
    "board_records.ADC2_UNUSABLE_WITH_WIFI": "a role's NAME, used to read a record's ADC2 role (P798) — vocabulary, not a value",
    "board_records.ONBOARD_ROLES":
        "the table of onboard roles, checked against the vocabulary of roles a board may declare",
    "board_rules.RADIO_FUNCTIONS": "the words of each radio, checked against the radios the chip table may hold (P990)",
    "chip_table.RADIOS": "the radios the chip table may hold, checked against the words of each radio (P990)",
    "board_records.WOKWI_DEFINITION": "a documents key's NAME, used to build a fixture — vocabulary, not a value",
    "picture_makers.BUILD_MAKERS": "the build's order under test (P946), compared with a literal; never an expectation taken from it",
    "test_part_bodies.py:part_bodies.FLAT_WORDS": "the words under test (P2037), compared with a literal; never an expectation taken from it",
    "test_part_bodies.py:part_bodies.FLAT_NOTE": "the words under test (P2037 PR 2b-1), compared with a literal; never an expectation taken from it",
    "part_bodies.FAMILY_BODIES": "one side of the viewer contract (P2037): compared with board_3d.ts's KINDS, the other side",
    "part_bodies.LENS_COLORS": "one side of the viewer contract (P2037): compared with board_3d.ts's LENSES, the other side",
    "part_bodies.BODY_MAKERS": "one side of the viewer contract (P2037): its names compared with board_3d.ts's BODIES, the other side",
    "picture_makers.MAKERS": "the registry under test (P946): its names are compared with a literal list",
    "breadboard_codes.PICTURE_CODES": "the table under test (P946): its keys are compared with a literal set of the nine "
                                      "picture codes, and each sentence is only checked to be there",
    "features_picture.SHAPES": AGREEMENT + ": its kinds against record_kind.FEATURE_KINDS, the validator's list (P956)",
    "record_kind.FEATURE_KINDS": AGREEMENT + ": the validator's kinds against features_picture.SHAPES, the drawing's table (P956)",
    "sheet.BOARD_COMPONENT": AGREEMENT + ": the board's component name, checked against the converter's mapping.ts (P484)",
    "onboard_parts.ONBOARD_PARTS": "the table of roles spark wires (P484), checked against the roles a scenario reaches",
    "check.CHECKS": STRUCTURE, "board_records.LIBRARY": STRUCTURE, "record_kind.LIBRARY": STRUCTURE, "fab.FILE": STRUCTURE, "chip_table.FILE": STRUCTURE,
    "fab.DATA": STRUCTURE, "requirements_build.REFERENCE": STRUCTURE,
    "board_engine.CONVERTER_PATHS": STRUCTURE,
    "project_setup.PROJECT_TEMPLATE": STRUCTURE,
    "project_refusals.NOTHING_TO_DO": "the Refusal under test: its code is compared with a literal, never read as the expectation (P701)",
    "wiring_steps.JOIN": "a kind of step, which picks the steps the test counts: vocabulary, not a value",
    "wiring_steps.RESISTOR": "a kind of end, which picks the steps the test counts: vocabulary, not a value",
    "sheet.DRAWING_RENDERERS": STRUCTURE,
    "sheet.SCENE_MAKER": STRUCTURE + ": the one maker of the sheet's scene (P969), which a test draws with or whose pictures it checks against a literal",
    "wire_pills.WIRE_SIZES_PX": "the wire's sizes: an input to the router test's touch rule (a wire reaches half its under-stroke) and the reach that `TrackWeights`' end clearance must cover (P1350), and in the pills' own test compared with the literal numbers of the praised page at spark's pitch (P969)",
    "kept_moves.CODES": AGREEMENT, "kept_moves.MESSAGES": AGREEMENT,
    "board_grant.CODE_FOR_WHY": STRUCTURE + ": the map the test checks the raise sites against",
    "board_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and against the codes the bench scripts raise and write",
    "codes.CODES": AGREEMENT + ": its keys against the module's own constants (the core's codes, P442)",
    "breadboard_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and the one it shares with board_codes (P692)",
    "sheet.REFUSALS": PINNED,
    "firmware_codes.PIN_MAP_NAME_MISSING": AGREEMENT + ": the variant's word and meaning against its parent's, which the variant must equal (P935, P882)",
    "firmware_codes.PIN_MAP_NAME_MISSING_NO_MAP": PINNED + ": its fix is compared with the literal sentence in the same test, and its word and meaning with its parent (P882)",
    "firmware_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and the five it shares with board_codes (P684)",
    "check_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and no code shared with another table (P693)",
    "codes.CRASH": "a planted crash's code: the Code the core gives a crash, which the refresh's condition keeps out by name (P1035 PR 2)",
    "flow_codes.NOT_DRAWN_HERE": "the advice the kept build's page must not hold: write_page's sentence for a picture it did not draw, "
                                 "searched for, never expected (P1035 PR 2, amendment A)",
    "build_codes.DESIGN_NOT_BUILT": "a planted Stage's code: a Code of build_codes, as stages.py makes one, which Finding.of takes the fix from (P935 PR 5)",
    "build_codes.TOOL_MISSING": "a planted Stage's code: a Code of build_codes, as stages.py makes one, which Finding.of takes the fix from (P935 PR 5)",
    "build_codes.STAGE_TIMED_OUT": "a planted Stage's code: the Code of its real ending, which Finding.of takes the fix from (P935 PR 5)",
    "build_codes.SCHEMATIC_NOTED": "a planted Stage's code: the Code of its real ending, which Finding.of takes the fix from (P935 PR 5)",
    "design_codes.REQUIREMENTS_UNREADABLE": "a planted Stage's code: the Code of its real ending, which Finding.of takes the fix from (P935 PR 5)",
    "build_codes.CHIP_NOT_COMPILED": "the Code under test: the stage holds it by identity, its fix is checked against a literal (P935 PR 5)",
    "build_codes.BOARD_UNUSABLE": AGREEMENT + ": its fix against design_codes' equal literal of the word (P935 PR 5)",
    "design_codes.BOARD_UNUSABLE": AGREEMENT + ": its fix against build_codes' equal literal of the word (P935 PR 5)",
    "build_codes.INPUT_AMBIGUOUS": AGREEMENT + ": its fix against check_codes' equal literal of the word (P935 PR 5)",
    "check_codes.INPUT_AMBIGUOUS": AGREEMENT + ": its fix against build_codes' equal literal of the word (P935 PR 5)",
    "design_codes.RULES_REFUSED": AGREEMENT + ": its fix against check_codes' equal literal of the word (P935)",
    "check_codes.RULES_REFUSED": AGREEMENT + ": its fix against design_codes' equal literal of the word (P935)",
    "board_emitter.PART_GAPS": AGREEMENT + ": each gap's code against design_codes' own table, the allowance FORWARDED_CODES names (P935 PR 4b)",
    "records_codes.BOARD_FILE_MISSING": STRUCTURE + ": a foreign Code the checks' scan names one by one, NAMED_CODES (P935 PR 4b)",
    "records_codes.RECORD_FILE_BROKEN": STRUCTURE + ": a foreign Code the checks' scan names one by one, NAMED_CODES (P935 PR 4b)",
    "design_codes.NO_PROJECT_FOLDER": STRUCTURE + ": a foreign Code the checks' scan names one by one, NAMED_CODES (P935 PR 4b)",
    "design_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and the one it shares with check_codes (P700)",
    "build_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and the four it shares with other tables (P701), and no plain word (P935 PR 5)",
    "records_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and the two it shares with other tables (P716)",
    "sourcing_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and no code it shares (P717)",
    "idea_codes.CODES": AGREEMENT + ": its keys against the module's own constants, and no code it shares (P853)",
    "board_log.CAUSES": AGREEMENT + ": its codes against the codes whose sentences the bench's own probe and download mode "
                        "make, each start checked by running them (P1043)",
    "move_preview.OWN": AGREEMENT + ": the rank against the viewer's RANK_OWN in preview_marks.ts (P1705)",
    "move_preview.FITTED": AGREEMENT + ": the rank against the viewer's RANK_FITTED in preview_marks.ts (P1705)",
    "surface_record.PX_PER_MM": AGREEMENT + ": the scene's unit against the viewer's PX_PER_MM in board_3d.ts (P1889)",
    "flow_codes.CAUSE_WORDS": AGREEMENT + ": its codes against board_log.REASONS, the bench's table of the same codes (P1043-D1, P1092)",
    "board_log.REASONS": AGREEMENT + ": its codes against flow_codes.CAUSE_WORDS, so every reason a board log can hold has the "
                         "flow's words (P1092)",
    "planned_layout.PART_PICTURES": STRUCTURE + " (P1450 L4: the build's one picture source, which a drawing is made with; the test then reads the drawing's bytes and its credit as the record writes them)",
    "planned_layout.TRACK_ROUTINGS": AGREEMENT + ": the members of breadboard-track-routing against the MCP enum, the help, the agents' page and the README, and a literal tuple (P1587)",
    "planned_layout.TRACK_ROUTER_OF": STRUCTURE + " (P1587: each member's router is the one scene_maker_for hands to the scene maker)",
    "planned_layout.DEFAULT_TRACK_ROUTING": PINNED + " (P1587: the default stays rail-crossing, written as a literal)",
    "breadboard_kind.TRACK_ROUTING_MEANS": AGREEMENT + ": the setting's sentence against each member's name (P1587)",
    "planned_layout.ONE_PASS": "a router member's NAME, which picks the router a test draws with: vocabulary, not a value (P2029)",
    "test_surface_record.py:wire_routing.NO_WAY": STRUCTURE + " (P2029: the test asks that no jumper of any router carries the router's own marker for undrawn)",
    "test_breadboard_scene.py:wire_routing.NO_WAY": STRUCTURE + " (P1717: a stand-in router marks steps undrawn with the router's own marker, so the scene's line is tested for one and for two undrawn steps)",
    "wire_routing.BUS_TOGETHER_WEIGHTS": PINNED + " (P1587: the finding's 4 and 6 as literals, and the router that carries them)",
    "wiring_steps.THE_BOARD": "the name a component has, used to find the board among the parts: vocabulary, not a value",
    "tool_python.TOOL_PYTHONS": "the one finder the code under test reads: a test sets its reader and empties what it kept, and never takes it as its expectation (P1264)",
    "look_at_board.DETAILS": "the help text that must hold the one sentence of how spark finds the tools, which the test writes as a literal (P1264)",
    "deploy_image.DETAILS": "the help text that must hold the one sentence of how spark finds the tools, which the test writes as a literal (P1264)",
    "board_connection.USB_SERIAL_JTAG": "the USB id that a test names a board by: an input, not an expectation (P1264)",
    "tool_finder.DOWNLOADS": STRUCTURE + " — the test points it at a scratch folder and looks for the download there",
    "operation_catalogue.CATALOGUE": STRUCTURE + " (P1077: the registry the Operation catalogue's tests walk, each entry checked against its table)",
    "operation_catalogue.TABLES": STRUCTURE + " (P1077: the area tables the Operation catalogue's tests walk; their packages are a literal)",
    "operation_catalogue.NETWORK": PINNED + " (P1077: the four network ops as a literal tuple); the agents' page and the routes' guard walk it",
    "run_request.STEP_OPERATIONS": SAMENESS + " (P1077: each op the page may run is the Operation catalogue's own class)",
    "research_part.SCRIPT": STRUCTURE + " (P1077: the script a frontend names research-part by, where the page and the guard look)",
    "parts.OPERATIONS": "the --describe row of audit is compared with AuditRecords' own help and effects: two sources that must agree, "
                        "neither the expectation (P707, until P726 deletes the row)",
    "flow_codes.SIMULATE_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.SCENARIO_FIRST_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_NO_START_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_LOST_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_AWAY_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_UNKNOWN_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_PROBLEMS_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.DEPLOY_NOT_FINISHED_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.TWO_JOBS_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.SIM_FILES_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.PROBLEMS_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.COULD_NOT_RUN_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.BUILD_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.NOW_SENTENCES": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.IMAGE_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.STALE_DEPLOY_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.STALE_REQUIREMENTS": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "checks_reading.PIN_NAMES_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "wired_board.REWIRE_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
    "flow_codes.SHEET_STALE_NOW": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733, P1413); the page words are the expectation, as literals",
    "flow_codes.IDEA_NOW": STRUCTURE + ": the home's sentence for no goal, which the needs note must start with the page words of (P1758)",
    "page_words.NOW_ON_PAGE": STRUCTURE + ": each sentence the guide chooses, which the page words must each answer (P1733); the page words are the expectation, as literals" ,
}



def constant_reads(path):
    """(module, NAME, line) for every UPPER_CASE attribute of a `scripts/` module a test reads."""
    tree = ast.parse(path.read_text())
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                for alias in node.names if alias.name in SCRIPTS}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)  # from spark.core import outcomes
                 and (node.module or "").split(".")[0] == "spark" for alias in node.names if alias.name in SCRIPTS}
    return [(node.value.id, node.attr, node.lineno) for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id in imported and re.fullmatch(r"[A-Z][A-Z0-9_]+", node.attr)]


class NoTestConfirmsTheCodeWithItsOwnNumbers(unittest.TestCase):
    def test_every_module_constant_a_test_reads_is_vocabulary_or_has_a_reason(self):
        unexplained = ["%s:%d %s.%s" % (path.name, line, module, name)
                       for path in sorted((ROOT / "tests").glob("test_*.py"))
                       for module, name, line in constant_reads(path)
                       if name not in VOCABULARY and "%s.%s" % (module, name) not in MAY_READ
                       and "%s:%s.%s" % (path.name, module, name) not in MAY_READ]  # a key may name its file
        self.assertEqual(unexplained, [], "a test reads the code's own number as its expectation")

    def test_every_reason_is_still_needed(self):
        read = {key for path in (ROOT / "tests").glob("test_*.py") for module, name, _ in constant_reads(path)
                for key in ("%s.%s" % (module, name), "%s:%s.%s" % (path.name, module, name))}
        self.assertEqual(sorted(set(MAY_READ) - read), [], "an exception nothing needs any more")


if __name__ == "__main__":
    unittest.main()
