# P1579: the scene's fingerprint, the "current" answer and the App that revalidates: rows

Card: [P1579 #2242](https://github.com/xmejkal/spark/issues/2242). The plan was written by the plan writer (Opus) and
revised by the plan council (an everyday-model lens and the refuter); its Council section wins over the plan's text. This
file holds the acted, raised and rejected findings only. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the record alone gives a false "current" over an old picture after a rebuild, a Wokwi move or a wiring change | plan council | acted | `SceneFingerprint` hashes the layout record (history included), `requirements.json`, `dist/board/circuit.json`, `built-from.json`, `breadboard.json`, `wiring-record.json` and the perfboard's own `parts/<record>.json`, plus the view; each kind names its files in `input_files`; one mutation row per input kind |
| 2 | a fingerprint on a could-not-run or a differs answer could turn it into "ok" | plan council | acted | `fingerprint` is set only on an answer with no finding; a held fingerprint was issued on a clean answer, and the same inputs plan the same, so a match returns "current" |
| 3 | an OSError while hashing | plan council | acted | no fingerprint, and the plan goes on; a test and a mutation row |
| 4 | Claude could fill `seen` | plan council | acted | `McpRunPolicy.hidden` lists `seen` as it lists `svg`; a test over the listed schema |
| 5 | store part records are no input of the fingerprint: a part record changed in the shelf or the library changes the scene and not its fingerprint | plan council | raised | a card spark-main files: hash the store records that a plan reads (the shelf's and the library's part records), or read their sha256 from the plan |
| 6 | `input_files` as a class tuple cannot name the perfboard's own record, which is a surface's value | the build, step 1 | acted | `SurfaceKind.input_files(surface)` is a method; the breadboard's gives the shared `planned_layout.PLAN_INPUTS` and the perfboard adds `parts/<record>.json` |
| 7 | the setting named at its default (`--track-routing rail-crossing`) gave another fingerprint than no setting, and the existing `TheTrackRoutingTest` pins the two answers equal | the build, step 1 | acted | the fingerprint counts only a setting that is not the kind's default; a test for both |
| 8 | the bun test `the keys readScene returns ... are the schema's properties` pins the scene's key set, so `readScene` had to learn the two keys in step 1, not in step 3 | the build, step 1 | acted | `readScene` returns `fingerprint` and `history` (null when the scene has none), with its own bun tests; the existing assertion is unchanged |
| 9 | the TypeScript gets no mutation rows, because any change to `screens/src` fails the bundle's sha check, so the suite catches every TS mutant, right or wrong | plan council | acted | bun tests, red first, stand in for them; the 12 rows of `tests/mutations/p1579-scene-fingerprint.json` are Python only |
| 10 | Claude is not told of a revalidated redraw | plan council | raised | P1578 [#2241](https://github.com/xmejkal/spark/issues/2241), the ContextSink; the docs say so |
| 11 | the host's behaviour is unverified: tool-input after `initialized`, an App's `tools/call` to a local stdio server, and `focus` and `visibilitychange` in a sandboxed frame | plan council | raised | a card spark-main files: the PO's Desktop try (the P1505 test); where they fail, the App works as it did |
| 12 | the hidden line of `McpRunPolicy.hidden` is the anchor of three older rows (p1302 row 9, p1491 rows 4 and 5), and the push hook refused them | the hook (`tools/mutate.py --anchors`) | acted | the three rows are re-anchored on the new line, `{SVG_KEY, SEEN_KEY}`, with the same defect; all 6348 anchors are present once |
