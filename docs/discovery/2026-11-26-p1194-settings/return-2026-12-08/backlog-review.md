# P1194 backlog review (read-only; no issue changed). 2026-12-08, started 08:21 CET

Sources: `gh api repos/xmejkal/spark/issues/1740/sub_issues`, `gh issue view`, docs/discovery/2026-11-26-p1194-settings/{brief,items}.md (D1-D27), a grep of scripts/ and servers/ for a seam (none found: no `show-settings`, `set-setting` or `.spark/settings.json` in code; `scripts/spark/sourcing/brief_choices.py:14-19` still holds DEFAULT_VENDOR_ORDER and vendor_order).

## TL;DR
- 10 open cards in scope; no card is outdated by merged code (the seam is not built). One is answered by the discovery (P368 #470), one was already replaced and closed (P410 #536, Done).
- Propose 2 merges (4 cards into 2) and 1 new card (the restart/reload question of 2026-12-08); result 8 open cards.
- #1740 still carries label `after-mvp` (parked 2026-12-07, comment on #1740). The PO's words of 2026-12-08 reopen it; removing the label is his/spark-main's call (not done).
- #1763 and #1770 are children of P1190 #1735, not of #1740 (checked: `parent_issue_url`); D27 says "link I2 (#1763)" but #1740's sub-issue list has only #1779-#1785. Link not done yet.

## 1+2. Cards, sorted by relevance to the epic
All stage Idea (checked with projectItems) unless noted. Age counted to 2026-12-08.

| # | P-code | Title (short) | Age | Relevance | Verdict |
|---|---|---|---|---|---|
| 1779 | P1227 | settings seam with layers, vendor order first | 12 d | core | keep |
| 1780 | P1228 | set-setting, refuses layers a setting disallows | 12 d | core (D23) | merge M2 |
| 1781 | P1229 | ask once for a setting with no value | 12 d | core (D13) | merge M2 |
| 1783 | P1231 | bug: unreadable brief value falls back silently (`prefer`) | 12 d | high, no dependency | merge M3 |
| 1784 | P1232 | bug: project tools file redirects a role / blanks account_env unnamed | 12 d | high, no dependency | merge M3 |
| 1785 | P1233 | project settings move brief -> `.spark/settings.json` (D24) | 12 d | core, depends on seam | keep |
| 1763 | P1214 | `simulator` role on/off as the setting (replaced P410 #536) | 12 d | core, D16 second | keep, link under #1740 |
| 1770 | P1221 | paid-run policy (never/ask/important-only/always), threshold, mark | 12 d | medium, needs seam + #1763 | keep, link; D19/D25 comment I10 not found on it (comments not checked beyond the title) |
| 1782 | P1230 | settings on the page, one list and a fold per step | 12 d | later (D26: design after MVP cards; PO 12-08 wants a widget) | keep |
| 470 | P368 | spike: settings for part search (source order, match closeness) | 49 d | answered | outdated |
| 536 | P410 | paid Wokwi run chosen run by run | closed, Done 2026-11-26 | n/a | already replaced by #1763 (its Notes: "replaces P410 #536") |

Near cards, not in scope (keep where they are; each only uses the seam later):
- #1687 P1151 init as an Operation: D20 says it goes now, on its own; parent #1105. Not P1194.
- #1356 P951 picture-makers `chains` in the tools list: depends on D15 (tools list moves into the seam in its own later slice). Link as a later slice; not checked beyond the body.
- #2069 P1444 step order "like other settings": a consumer of the seam; parent #2065. Keep outside, name P1194 in its plan (D3).
- #1662 P1130 the tool entry's `on` setting decides nothing: tools-list slice of D15; parent #1105.
- #2283 P1606 learning engine: label after-mvp, a consumer, not a prerequisite.
- #2019 P1407: comment of 2026-11-29 on #1740 says its "select what pages research uses" lands in #1779; no new card.

Outdated, with pointer: #470 P368. Its question ("which choices in part search are settings, and one small settings class") is answered by the discovery (brief.md D1, D11-D16: layers global/user/project; vendor order first through the seam) and carried by #1779. Its second example, "how close a match must be", is not in D1-D27; whether P1523's merged weighted search (commit c6285b84) covers it is not checked. Its 2026-11-29 comment links it to P1423 #2040 (source order = the pipeline's source strategies); that link stays on the new text.

## 3. Merge groups

### M2 (replaces #1780 and #1781)
Title: `P????: a setting can be changed only by a hand edit, and one with no value is silently defaulted → set-setting writes a layer the setting allows (refuses the others), and a setting that must be answered is asked once and kept`
Body:
- Needed by (kept verbatim): from #1780, "D8 and D9 of the discovery: every feature from the CLI first, then MCP and code, for agents and people alike (the PO, 2026-11-26)"; from #1781, "configurable and asks until configured" (the PO, 2026-11-26, #1740).
- Done when / value proven by: A6's refusal test (a layer that a setting does not allow is refused; D12: a setting that shares his data or spends money is his alone); A8's walk (D13: a few settings ask until answered, once per need, and "use spark's default" is an answer spark keeps). Asking is not an Operation of its own (D23); show-settings and set-setting are the two.
- Depends on: #1779; and P1193's author setting (P1193 #1738) for the asked kind.
- New text from 2026-12-08: set-setting names whether the change applies at once or needs a restart of which interface (see N1).
- Replaces: #1780, #1781. Cost: one card gets two slices; split again at plan time if the plan council wants it.

### M3 (replaces #1783 and #1784)
Title: `P????: a brief value spark cannot read, and a project's tools file that redirects a role or blanks account_env, act in silence → the run says so in its first line, naming the file and the value, before use`
Body:
- Needed by (verbatim): "F2 and ★C4 of the discovery (smartbin-local's `prefer`, reached only by a hand edit), and D14: a value spark cannot read, the run goes on with spark's default and its first line names the file and the value"; "F1 and ★C5 of the discovery, and D12: today's tools-list overrides of a project stay allowed and are named before use".
- Done when: a run on smartbin-local uses spark's default and its first line names the value it could not read (D14); a scratch project's redirect and an empty `account_env` are both named before use; D12 keeps today's overrides, D15 keeps the tools list's own merge.
- Depends on: none (two bugs, one rule: name it).
- Replaces: #1783, #1784. Both are type bug; file as one bug. Caution: #1785 later moves `prefer`, so the #1783 half should be fixed in the code that stays (the first-line naming), not in the brief reader that D24 removes.

### N1 (new, from the PO's words of 2026-12-08 on #1740)
Title: `P????: a settings change can need a restart of one interface (a Claude Desktop config edit, an MCP server) and no list says which → one list of every setting with its layer and what applies it, and a way for a change to apply itself or reload`
Body: the PO's words, verbatim from #1740's last comment: "Wait, why should I edit this application support config, what is it about ? And shouldn't it be in spark's settings and not in my computer setting?" and "how can we do these changes in settings so that they can apply themselves and ideally no restarting is needed or it restarts itself, or better only soehow reload the settings ? Let's analyze it, le'ts make settings epic and lets see". Done when: the inventory (settings, levels project/user, which need a restart and why, any way around it); interfaces: the CLI always, the settings widget, then the web frontend as standalone app or widget in ChatGPT and Claude desktop. spark-main says the research team (inventory and the hosts' reload facts, synthesis, refuter) runs now; this card takes its finding. Replaces: none.

## 4. Proposed order of the set
1. N1 the restart/reload analysis: already running (spark-main, 12-08); its finding can change the seam's shape (does a setting reload live?), so read it before planning #1779. Not code.
2. #1779 P1227 seam + vendor order: D16 puts the vendor order through the seam first; everything else depends on it.
3. #1763 P1214 simulator role: D16 "then P410's check before the board" (P410 was replaced by #1763); the only card here marked "MVP part now" (its Notes). Depends on P1212 #1761 (stage not checked).
4. M3 the two naming bugs: no dependency, small; can go any time, early because they stop silent defaults. Nothing here moves a board toward lit firmware (AGENTS.md bar), so none jumps ahead of the MVP cards.
5. M2 write path (#1780 + #1781): needs the seam; makes the page and the widget possible.
6. #1785 P1233 move the brief's settings: needs the seam; D24.
7. #1770 P1221 paid-run policy: needs #1763, P1215 #1764, P413 #539 (minutes count; stages not checked) and the seam; D25 layers.
8. #1782 P1230 the page/widget: D26 says design starts after the MVP cards; the Settings artboard walk (A1) runs when planned; widget, CLI, web order from the PO's 12-08 words.
MVP bar: none of these is on the MVP v1 map (#1809); that is why the epic was parked on 12-07. Starting the epic is the PO's call of 12-08; #1763 is the one card with an MVP tag.

## 5. Counts
- Before: 10 open cards in scope (#1779-#1785 = 7, plus #1763, #1770, #470).
- After: 8 open cards: #1779, M2, M3, #1785, #1763, #1770, #1782, N1. (#470 closed as answered; 4 cards merged into 2; 1 new.)

## What to tell the team
- The epic starts by reading N1's research, then #1779; the cards above keep their PO words and D-numbers.
- Every new plan names its setting, default and layer (D3), and now also whether a change needs a restart.
- Apply nothing until the PO says yes: close #470, file M2, M3, N1, link #1763/#1770 under #1740, close #1780, #1781, #1783, #1784 with a pointer, and decide the `after-mvp` label on #1740.

Not checked: stages of #1761, #1764, #539; whether P1523 covers match closeness; the comments of #1770, #1763 beyond their bodies; the Miro board. Token count: not known to me. End: see the date line below.
