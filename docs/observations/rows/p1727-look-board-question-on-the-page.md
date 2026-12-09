# P1727: the web page answers the look's board question: rows

Card: [P1727 #2459](https://github.com/xmejkal/spark/issues/2459). The plan writer (Opus) wrote the plan, the refuter and
the architecture lens (Opus) checked it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | on `--web` the look's person step is `pressable`, so the page shows a button that opens the look again, asks the same question again and hides the line to run | plan refuter (round 1, item 3) | acted | step 0: `LookView` draws every step as a line to copy when `data.open` holds a question; `look_view.ts:4` and `screens/README.md` say so; a test with a pressable fixture and a mutation row |
| 2 | the seam is the call's `replies` on `CatalogueRunner.run`, not a field of the policy; the "asks only" rule is kept once, in the core | architecture lens (round 2, items 1 to 3) | acted | step 1: `run(op, values, yes, replies)`, `_checked` refuses `replies` for a run with no `asks` (`bad_argument`), `_builder` chains them before the area's own; `OneQuestionReplyStrategy` in `core/replies.py` |
| 3 | the plan's end-to-end test says a third look with no `yes_to` reads with no question | plan | rejected | the canned board shows no USB serial, so spark cannot tell it from another and asks on every look ("It asks every time"): the test asserts the second ask and no second read. The yes answers one look |
| 4 | `yes_to` is taken by `McpRunPolicy.replies_of` (pure, None) and `WebRunPolicy.replies_of`, and `result_of` passes the result to `run` | architecture lens (round 2, item 1) | acted | step 2: nothing changes the policy; a second policy holds nothing of a first call |
| 5 | `Touch.answer_on_page` and `LOOK_ANSWER_ON_PAGE` are dropped; the page's words are in the core, once | architecture lens (round 2, item 4) | acted | step 3: `replies.page_words(question)` (text and `PAGE_YES_FIX`) is used by `needs_reply_findings` and by `known_board`'s Finding, which `known_board` gives only to the look (`touch is LOOK`), because `known_board` builds its own Finding and does not call `needs_reply_findings` |
| 6 | the UX lens: Claude's JSON note `answerable_on_page` with the page's sentence; `next[0]` stays not pressable | UX lens | acted | the flag is set by `WebRunPolicy._flagged` from the presence of `fix_on_page`, so the page decides nothing. `next[0]` stays pressable in the JSON: a test of P1738 pins the person's step as pressable, and step 0 draws it as a line beside an open question |
