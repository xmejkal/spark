# P1594: every step of a preview says Preview: rows

Card: [P1594 #2267](https://github.com/xmejkal/spark/issues/2267). Found by spark-artifact's run of the App on a copy of a real project
(4 Dec): after Back in a move's preview the line said "Step 8 of 9" and the strip hid, over a layout nobody kept. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the picture is the unkept layout on every step, so the line and the strip must say so on every step | card | acted | `showPreview` in `screens/src/screen.ts`: `unkept` (a preview not written) gives the "Preview · step N of M" line and the strip on any step; the marks stay on the last step |
| 2 | no new word: the strip is Python's `PREVIEW_STRIP`, already `preview.words` | build | acted | `words.md` is unchanged |
| 3 | a kept move has nothing to warn of: Back says "Step N of M" and no strip | card | acted | bun test "after a kept write, Back says a plain Step N of 9 with no strip" |
| 4 | the P1504 test "Back to step 8 hides the marks and the strip and the line is plain" asserted the defect | build | acted | replaced by the test "Back to step 8 hides the marks only, the strip stays and the line says Preview": old `["none", true, "Step 8 of 9"]`, new `["none", false, "Preview · step 8 of 9"]`; Next unchanged in effect and now also asserts the line |
| 5 | no DOM library is installed, so the Back and Next test drives `stepFrom` (the walk's own step function) and `showPreview` over a plain-object document, as `screen.test.ts` does | build | acted | test "Back and Next as the walk takes them" |
| 6 | hand-run bun mutations, each planted in `screen.ts` and caught by `preview_marks.test.ts` (20 pass, 1 or 2 fail), then restored: strip only on the last step; line plain before the last; strip on for every preview including a kept one; marks on every step; "unkept" ignoring `written` | build | acted | five mutations, five caught |
| 7 | the look in the App on a copy of a real project (Chrome) | card | raised | not done by this builder (no host here); destination: spark-artifact, in progress |
| 8 | `docs/guide/agents/layout.md` and `servers/mcp/README.md` still said Back shows no strip | PR review | acted | fixed: both say an unkept move keeps its strip and its "Preview · step N of M" line, and a kept one shows a plain line and no strip; no other agent page makes the claim (grepped) |
| 9 | the `showPreview` comment promised "Kept..." strip words that no viewer code writes | PR review | acted | fixed: it says the strip shows Python's words (`preview.words`); `screens/README.md` had no such claim |
| 10 | the `stepLine` comment read as "has a preview" | PR review | acted | fixed: it says "unkept" for a move not kept |
| 11 | the third assertion of the kept-write test checked the fixture's string, not `showPreview` | PR review | acted | fixed: deleted |
| 12 | `refuse()` hides the strip but keeps an unkept picture, so the picture may still be a layout nobody kept, with no word that says so. It was so before this PR | PR review | raised | a card that spark-main files |
