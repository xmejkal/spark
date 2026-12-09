# P1798: the requirements page shows no CLI help: rows

Card: [P1798 #2566](https://github.com/xmejkal/spark/issues/2566). The PO approved the board
ViewerWebRequirementsHelpP1798Proposed on 2026-12-09. Rows 1 to 3 are the plan's refuter and risks. This file holds the
acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the preview's steps name `--replies`, so a maker still reads CLI words | plan refuter | acted | the maker's page passes `steps: []` (`requirements_view.ts`); a test and a mutation row hold it |
| 2 | after a refusal, a problems preview or a Keep a maker has no way to preview again | plan refuter | acted | the view draws its own Preview on every stage, disabled only while a call runs |
| 3 | without the step, the maker's page cannot answer the removal question | plan risks | raised | [#2596](https://github.com/xmejkal/spark/issues/2596), a page Yes for it |
