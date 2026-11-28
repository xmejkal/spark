# Proposed items
<!-- Filing needs the decider's yes to this list: a D in brief.md that names items.md. One block per item; copy the
block for more. needed by: the decider's words, quoted. value proven by: a proof the decider can read.
status: proposed, or filed D<n>. -->

The cards below are proposals for spark-main to file after a yes to this list. The highest P-number read on 2026-11-28 at about 22:03 CET was P1368 #1961, so spark-main reads the next free number again at filing. None goes to Ready: building waits for the PO's Ready order.

## A plan that does not fit says by how much and offers what he owns
- type: story. When the parts do not fit one surface, one code and one sentence say by how many holes, on which axis, with each size's provenance, and list offers from the drawer in a fixed order (a bigger owned surface, "fits tight" or roomy; two of the same; a part off the surface on its cable). The CLI with `--json` (`fit`, `offers`), and `flow.py show` keeps it open until answered (Q3, Q7, Q9) <!-- REQUIRED:item-type -->
- needed by: "Lets actually decide how we'll deal with a situation when the modules and arts and board don't fit onto one perfboard, should we offer to use two ?" (the PO, 2026-11-28, #1960) <!-- REQUIRED:needed-by -->
- value proven by: the console's perfboard plan on the 5 x 7 cm board prints the shortfall (about "7 rows short" from the records, ★C9, sizes partly unverified) and offers the FIT0193 first; its `--json` holds `fit` and `offers`; `flow.py show` names the open no-fit; the breadboard's `no_hole_left` gets the same sentence <!-- REQUIRED:value-proven-by -->
- depends on: P1359 #1949 (the perfboard text plan) for the perfboard; P1237 #1790 for the breadboard; P1358 #1948 (the boards' holes in the drawer) <!-- REQUIRED:depends-on -->
- status: proposed <!-- REQUIRED:item-status -->
- label (the repository's type label): story <!-- REQUIRED:spark-process:label -->
- parent (the epic, as a sub-issue): P1199 #1747 <!-- REQUIRED:spark-process:parent -->
- slice (one Slice option of the board, or "ask the decider for a new one"): Views and editors <!-- REQUIRED:spark-process:slice -->

## The surface id apart from its kind, and the same-pins check keyed by surface (a change to P1352's design and P1355)
- type: a change to existing cards, not a new card: P1352 #1939's design keys a surface by an id with a `kind`, and P1355 #1944 keys its groups by (surface id, group), one surface written without a prefix (Q4)
- needed by: "How would it infulence the files and the algorithms if there are two ?" (the PO, 2026-11-28, #1960)
- value proven by: 9 of 9 golden breadboards byte for byte in P1355's PR; the layout record holds `"surfaces": {"<id>": {"kind": ...}}`
- depends on: Q4's answer
- status: proposed
- label (the repository's type label): story
- parent (the epic, as a sub-issue): P1199 #1747
- slice (one Slice option of the board, or "ask the decider for a new one"): Views and editors

## The paper count: which projects do not fit one surface (a spike)
- type: spike, read-only: for each store and walk project with a requirements file, the parts' body cells against the 63-column breadboard and the FIT0193, roomy and tight; a finding with k of n (A1)
- needed by: "That's yet another scenarion we should plan and analyze" (the PO, 2026-11-28, #1960)
- value proven by: a finding that names k of n projects and its pass line's verdict (at least 2 of n, set 2026-11-28, proposed)
- depends on: Q1's pass line
- status: proposed
- label (the repository's type label): spike
- parent (the epic, as a sub-issue): P1199 #1747
- slice (one Slice option of the board, or "ask the decider for a new one"): Views and editors

## Two surfaces of one controller board: the split, one sheet with the wires between, and the check across
- type: story, a version after the MVP: a placer that splits the parts over two surfaces with the fewest wires across, one sheet with a section per surface and a table of the wires between them, a cable as one connector join, the same-pins check across surfaces, the router per surface (D-q2 (a))
- needed by: "How would it influence the rest of the flow if we have two perfboards?" and "so then 2 breadboards would also be a solution" (the PO, 2026-11-28, #1960)
- value proven by: the console split over two 5 x 7 cm boards: one sheet, its wires across counted, and a test that catches a cable wire to the wrong pin
- depends on: the first item, the seam item, P1356 #1945 (GridSearch per surface), Q5 (built only when a project needs it, or after the paper count)
- status: proposed
- label (the repository's type label): story
- parent (the epic, as a sub-issue): P275 #311
- slice (one Slice option of the board, or "ask the decider for a new one"): Views and editors

## Two or more controller boards as linked project folders (P318 option A)
- type: story, later: a thin project file lists the board folders; one command builds and checks each; one flow view over them; each deploy names its board by project and the last two MAC bytes; a check that the two pin maps agree on the facts the link names; radio links first, no net between the boards (Q2, Q6, Q8)
- needed by: "what about the situatin, when there would be more boards, like a project with two esp32 boards running espnow communication for example ?" (the PO, 2026-11-28, #1960)
- value proven by: rc-car's car and remote, as two folders and one link file, both build and deploy with no change to their own files; `flow.py show` names both
- depends on: Q2 (does P318 stand), P833 #1195 (a measured link, the sound lane's), the MVP walk
- status: proposed
- label (the repository's type label): story
- parent (the epic, as a sub-issue): P395 #511, reworded to option A if Q2 keeps it
- slice (one Slice option of the board, or "ask the decider for a new one"): ask the decider for a new one (a later version)

## Docs prune: many boards point to the closed #94, and the `no_hole_left` fix names nothing that runs
- type: chore: docs/guide/developing.md:302 and loader.py's docstring name the card that holds option A, not the closed #94; docs/guide/agents/breadboard-codes.md:13 says what Claude can do today (C20, C21)
- needed by: "Lets actually decide how we'll deal with a situation when the modules and arts and board don't fit" (the PO, 2026-11-28, #1960)
- value proven by: `/usr/bin/grep -n "#94" docs/guide/developing.md` finds no many-boards line; the fix line names a command
- depends on: Q2 for the card it names
- status: proposed
- label (the repository's type label): chore
- parent (the epic, as a sub-issue): P1199 #1747
- slice (one Slice option of the board, or "ask the decider for a new one"): Views and editors

## Board actions
- file the items above (the second as comments on #1939 and #1944, not a card) · pending, needs a yes to items.md · reword P395 #511 to Q2's answer · pending · move #1960 to Discovery with its waiting flag · pending, spark-main's <!-- REQUIRED:board-actions -->
