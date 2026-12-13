# P2085 and P2074: the Wokwi header's notice and the hand export commands: rows

Cards: [P2085 #2951](https://github.com/xmejkal/spark/issues/2951) and [P2074 #2939](https://github.com/xmejkal/spark/issues/2939). No new code path: a notice file, a test, two fix texts with their contract and mutation row, and docs. One refuter on Opus. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the first commit says the export runs "with no set-up", but `npx --no tsci` finds tsci only in the project's own `node_modules`, the `npm install` the other `npx --no tsci` lines already need | PR refuter 1 | acted | the docs claim no set-up nowhere; the fix commit and the PR say that the command needs the project's install, as every `npx --no tsci` line does; `--no` stays, so npx never fetches the unrelated `tsci` package |
| 2 | the glb line in journey.md has no `-o`, so the model lands in `dist/board/`, which a rebuild replaces | PR refuter 2 | acted | `-o "$PWD/board.glb"` |
| 3 | after step 4, a `/spark:build` puts spark's board back in `dist/`, so the export can take the wrong board | PR refuter 3 | acted | step 8 says "right after step 4's build" and why; build.md's paragraph already starts at `--keep`, which keeps `dist/` |
| 4 | check_all does not find `$PWD/board-gerbers.zip` | PR refuter 4 | rejected | the refuter ran `check_all --project`: it read `package board-gerbers.zip`, and check_bom said the order matches the schematic |
| 5 | a copy of the old command is left | PR refuter 5 | rejected | `git grep "export board.tsx"` outside the archive and discovery folders finds nothing; the mutation anchor is present once |
| 6 | the header differs from Wokwi's, or the license text differs | PR refuter 6 | rejected | sha256 f72cbb87... equals wokwi-cli's at cc0425993 and the file wokwi.com serves; the LICENSE text is the same at both commits |
| 7 | the test does not fail when the notice's source lines change | PR refuter 6 | rejected | the card asks that a test finds the notice; the test pins the sha256 line, which fails when the header changes, and the MIT text |
| 8 | no blank lines before the new test class | PR refuter 6 | acted | two blank lines |
| 9 | `tools/circuit-to-wokwi/dist/converter.mjs` bundles ISC and MIT packages with no license text | PR refuter 7 | raised | filed as P2110 [#2977](https://github.com/xmejkal/spark/issues/2977), under P1190 #1735, milestone v0.11.1 |
| 10 | the card names a second copy in `parts/vl6180x-breakout/chip/` | the builder | rejected | no such file is tracked; `vl6180x.chip.c` includes the one header, so one notice covers it |
