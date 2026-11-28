# More than one surface or controller board: discovery, the short version

Card P1367 [#1960](https://github.com/xmejkal/spark/issues/1960). The brief is [brief.md](brief.md). This page sums it up.

## Where it stands

The discovery is ready for an experiment: the count of A1 (D2, D11). It runs on spark's own placer after the perfboard plan's PR 14 (P1359 #1949), and #1960 holds it. The PO is away (auto mode). So the delegated council (tech lead, architect, PO assistant) answered Q0 to Q9 as D1 to D10, and each answer is the PO's to change. Four questions, Q10 to Q13, are accounts that only he can give, and they wait for him.

What the council decided, in short (all delegated, his to change):

| D | Decision |
| --- | --- |
| D1 | The frame holds, with five corrections. "Two surfaces" means one after the other (in P1352's record now) or two at once (the split). His event was a gap in knowing his board, not a lack of room. |
| D2 | A1 rates high, the rest low. The test passes when at least 2 of n projects do not fit tight, with n at least 5. |
| D3 | P318 option A stands: one board per project folder, later one thin file that lists the folders. No controller id goes into any record. |
| D4 | On a no-fit, spark says "at least N holes short" and offers only the owned surfaces that its placer fits, the bigger first. The breadboard gets the amount and no offer today. |
| D5 | The surface id is apart from its kind. A second perfboard is `perfboard-2`. The check's keys get no surface prefix now. |
| D6, D7 | Two surfaces are built only when a project of his needs them. Two controllers come later, linked by radio only, and spark writes nothing about the link. |
| D8 to D10 | A tight fit is offered with its label. No MAC byte goes into a link file. The agents' docs line is fixed now, and the flow part comes with the refusal card. |
| D11 | Four cards are filed: P1372 #1966, P1373 #1967, P1370 #1964 and P1371 #1965 (Ready). The seam and the count got no card. |

On 2026-11-28 (dated 21:58 CET in #1961) the PO said the FIT0193's size is right: "never mind, I just didnt know I had this one so big, everything is fine then". So nobody is blocked today. His questions on two perfboards, two breadboards and two controller boards stand.

## The five main findings

1. **The PO already decided the two-controller case once** (★C2). On 2026-10-19 he said "yes" to P318: one board per project folder now, and later one thin project file that lists the board folders. A later vision card, P395 #511, sketches a list of boards for mixed platforms (★C4). The council kept option A (D3).
2. **The refusal says too little** (★C5). When the parts do not fit, spark names the first part that finds no place. It gives no amount and no axis, and it makes no offer. `flow.py show` then loses the moment. The agents' fix, "Use a longer breadboard or another part", names nothing that Claude can run.
3. **The console does not fit on the 5 x 7 cm board, and fits the FIT0193 only tight** (★C9). Its parts need at least 830 hole cells, and the board has 432. The FireBeetle and the display side by side are 7 rows short. On the FIT0193 (936 holes), one hand-made arrangement fits with no free hole between the parts. These numbers are calculated from records, for the five parts laid flat. A display stacked above the others or on its own cable changes them. Two of the sizes are not verified, and the pitch is not measured.
4. **A second surface touches mostly the layout** (★C6, ★C7, ★C8). The pin step reads no placement, so the pin map, the flash image and the deploy stay as they are. Whether the connector between two surfaces becomes a part of the circuit is open. The layout holds one surface everywhere, and its hole names carry no surface. The merged P1352 design keeps a surface id apart from its kind, and a second perfboard is `perfboard-2` (★C14). The check's keys get no surface prefix until a split exists (D5). The router routes one surface, so a cable becomes two legs that meet at a connector.
5. **Two controller boards should deploy apart, and spark simulates each alone** (★C11, ★C12). Deploy refuses two boards on USB with no `--port`, and it keeps each deploy by MAC (a code read, not run). Spark writes one firmware per Wokwi project, and Wokwi's pages do not mention ESP-NOW. So the radio link is a bench test: the sound lane's P833 #1195.

## The proposed shape

```mermaid
flowchart TD
  P["plan on the surface he picked"] --> F{"fits?"}
  F -- yes --> S["one sheet, as today"]
  F -- no --> R["refusal: by how many holes,<br/>which axis, sizes' provenance"]
  R --> O1["offer 1: a bigger owned surface<br/>(FIT0193: fits tight)"]
  R -.-> O2["offer 2: two of the same surface<br/>(not offered until spark can plan it)"]
  R -.-> O3["offer 3: a part off the surface on its cable<br/>(not offered until spark can plan it)"]
  O2 -. a version .-> SP["split: fewest wires across"]
  SP -.-> SH["one sheet: a section per surface,<br/>a table of the wires between"]
  SH -.-> CK["same-pins check across surfaces,<br/>its keys qualified then (D5)"]
```

```mermaid
flowchart LR
  L["project file (later):<br/>lists the board folders"] -.-> A["folder: console<br/>requirements.json, pins.py,<br/>image, deploy by MAC"]
  L -.-> B["folder: remote<br/>requirements.json, pins.py,<br/>image, deploy by MAC"]
  A <-. "ESP-NOW: the conversation's<br/>firmware, never spark's" .-> B
```

What changes where (proposed, H):

| File or part | Two surfaces, one controller | Two controllers (linked folders) |
| --- | --- | --- |
| requirements.json | unchanged | one per folder, unchanged |
| firmware/pins.py | unchanged | one per folder |
| .spark/layout-edits.json | a surface id with its kind, `--surface perfboard-2` (P1352's design) | one per folder |
| breadboard sheet | a section per surface and a table of the wires between them | one per folder |
| breadboard.json (Wokwi) | `bb1` and `bb2`, or only the first: whether Wokwi takes two breadboards is not read | one per folder |
| placer | splits the parts with the fewest wires across | per folder |
| router | per surface, and a cable in two legs | per folder |
| same-pins check | across surfaces, its keys qualified when a split exists (D5) | per folder |
| simulation | unchanged | two simulations, no link |
| deploy | unchanged | each with `--port`, kept by MAC |
| flow | keeps a no-fit open | one view over the folders |

## The whole around it (rough)

| Feature | Its card | Rough slice |
| --- | --- | --- |
| The refusal that says by how much, with offers | P1372 #1966 (Idea); the amount in P1359 #1949's PR 14 | after the MVP |
| The surface id apart from its kind | P1352 #1939, P1355 #1944 | with P1352's layout record <sub>MVP of the layout core</sub> |
| Two surfaces: the split, the sheet, the check across (the cable may become a part) | P1373 #1967 (Idea), under P275 #311 | a version: built when a project needs it |
| Linked folders for two controllers | P1370 #1964 (Idea), under #123 | later, radio only (D7) |
| Drag a part across surfaces | P1163 #1699, P1360 #1950 | later |
| The docs fix of the `no_hole_left` line and the #94 pointer | P1371 #1965 (Ready) | now |
| Breadboards in the drawer | none | a version: built when the offers need it |
| A wired link between two controllers | none | later |
| The sound lane's multiplayer | P832 #1194, P833 #1195 | the sound lane's |
| PCB and case of a two-part gadget | P79 #16, P203 #163 | later |

## What waits

- The PO's accounts, Q10 to Q13: which breadboards he owns, whether he joined two perfboards, how he kept rc-car's two boards apart, and where the console's display sits. Q10 and Q13 can change D4's offers.
- His yes or his change to D1 to D11. Each one is the council's answer, not his word.
- The count of A1 (D2), after P1359's PR 14. Its result goes to [risks-and-tests.md](risks-and-tests.md) and #1960.
