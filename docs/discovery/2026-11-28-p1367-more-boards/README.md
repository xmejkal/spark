# More than one surface or controller board: discovery, the short version

Card P1367 [#1960](https://github.com/xmejkal/spark/issues/1960). The brief is [brief.md](brief.md). This page sums it up.

## Where it stands

The discovery collects evidence. The PO is away (auto mode). Its 14 questions wait for the delegated council (tech lead, architect, PO assistant). Four of them are accounts that only the PO can give. Nothing is decided here.

On 2026-11-28 (dated 21:58 CET in #1961) the PO said the FIT0193's size is right: "never mind, I just didnt know I had this one so big, everything is fine then". So nobody is blocked today. His questions on two perfboards, two breadboards and two controller boards stand.

## The five main findings

1. **The PO already decided the two-controller case once** (★C2). On 2026-10-19 he said "yes" to P318: one board per project folder now, and later one thin project file that lists the board folders. A later vision card, P395 #511, sketches a list of boards in one requirements file instead. Nobody chose between the two (★C4). Q2 asks.
2. **The refusal says too little** (★C5). When the parts do not fit, spark names the first part that finds no place. It gives no amount and no axis, and it makes no offer. `flow.py show` then loses the moment. The agents' fix, "Use a longer breadboard or another part", names nothing that Claude can run.
3. **The console does not fit on the 5 x 7 cm board, and fits the FIT0193 only tight** (★C9). Its parts need at least 830 hole cells, and the board has 432. The FireBeetle and the display side by side are 7 rows short. On the FIT0193 (936 holes), one hand-made arrangement fits with no free hole between the parts. These numbers are calculated from records, for the five parts laid flat. A display stacked above the others or on its own cable changes them. Two of the sizes are not verified, and the pitch is not measured.
4. **A second surface touches mostly the layout** (★C6, ★C7, ★C8). The pin step reads no placement, so the pin map, the flash image and the deploy stay as they are. Whether the connector between two surfaces becomes a part of the circuit is open. The layout holds one surface everywhere, and its hole names carry no surface. If the same-pins check keys each group by (surface, group), a cable between two surfaces is one more join. The router routes one surface, so a cable becomes two legs that meet at a connector.
5. **Two controller boards should deploy apart, and spark simulates each alone** (★C11, ★C12). Deploy refuses two boards on USB with no `--port`, and it keeps each deploy by MAC (a code read, not run). Spark writes one firmware per Wokwi project, and Wokwi's pages do not mention ESP-NOW. So the radio link is a bench test: the sound lane's P833 #1195.

## The proposed shape

```mermaid
flowchart TD
  P["plan on the surface he picked"] --> F{"fits?"}
  F -- yes --> S["one sheet, as today"]
  F -- no --> R["refusal: by how many holes,<br/>which axis, sizes' provenance"]
  R --> O1["offer 1: a bigger owned surface<br/>(FIT0193: fits tight)"]
  R --> O2["offer 2: two of the same surface"]
  R --> O3["offer 3: a part off the surface<br/>on its own cable"]
  O2 -. a version .-> SP["split: fewest wires across"]
  SP -.-> SH["one sheet: a section per surface,<br/>a table of the wires between"]
  SH -.-> CK["same-pins check keyed<br/>by (surface, group)"]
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
| .spark/layout-edits.json | a surface id with its kind (P1352's seam) | one per folder |
| breadboard sheet | a section per surface and a table of the wires between them | one per folder |
| breadboard.json (Wokwi) | `bb1` and `bb2`, or only the first: whether Wokwi takes two breadboards is not read | one per folder |
| placer | splits the parts with the fewest wires across | per folder |
| router | per surface, and a cable in two legs | per folder |
| same-pins check | keyed by (surface, group) | per folder, plus a check that both pin maps agree on the facts the link names |
| simulation | unchanged | two simulations, no link |
| deploy | unchanged | each with `--port`, kept by MAC |
| flow | keeps a no-fit open | one view over the folders |

## The whole around it (rough)

| Feature | Its card | Rough slice |
| --- | --- | --- |
| The refusal that says by how much, with offers | proposed | with the perfboard plan P1359 #1949, after the MVP |
| The surface id apart from its kind | P1352 #1939, P1355 #1944 | with P1352's layout record <sub>MVP of the layout core</sub> |
| Two surfaces: the split, the sheet, the check across (the cable may become a part) | proposed, under P275 #311 | a version: built when a project needs it |
| Linked folders for two controllers | P395 #511 (reworded) | later, after P833 #1195 |
| Drag a part across surfaces | P1163 #1699, P1360 #1950 | later |
| Breadboards in the drawer | proposed later | a version: built when the offers need it |
| A wired link between two controllers | none | later |
| The sound lane's multiplayer | P832 #1194, P833 #1195 | the sound lane's |
| PCB and case of a two-part gadget | P79 #16, P203 #163 | later |

## What waits

- The delegated council answers Q0 to Q9. When the PO is back, he answers the accounts Q10 to Q13. They can change Q3's answer.
- The riskiest belief is A1: his projects outgrow one surface often enough to pay for a two-surface planner. A paper count over his projects tests it, with a pass line of at least 2 projects (proposed).
- Six items are proposed in [items.md](items.md). spark-main files them only after a yes to that list.
