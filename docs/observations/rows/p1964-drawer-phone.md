# P1964: the drawer on a phone: rows

Card: [P1964 #2797](https://github.com/xmejkal/spark/issues/2797), built on `9326a81e9` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | from 601 to about 780 px the table still scrolls sideways and a name stands one letter per line | screen | acted | the cards now start at 800 px; looked at 620 and 801 px, no sideways scroll |
| 2 | a part with no picture keeps an empty picture column on a phone | screen | acted | one column for such a part (`:has(.picture)`); looked at 375 px |
| 3 | `display: block` drops the table's meaning for a screen reader | screen | acted | `table`, `row`, `columnheader` and `cell` roles in `drawer_view.ts`; not tried with a real screen reader |
| 4 | "not known yet" does not say what is unknown on a card | screen | acted | the cell carries its column's name; the screen test pins it |
| 5 | after Cancel the focus falls to the page body | screen | raised | a comment on #2797, older than this change |
| 6 | a long project name in a held pill cannot wrap and makes the page scroll sideways | refuter | acted | the pills wrap inside the cards; looked at 375 px with a long name |
| 7 | the row in change shows white bands above and below its cells | refuter | acted | the row takes the same colour below 800 px |
| 8 | Claude Desktop draws the App narrower than 800 px, so its users get the cards too | refuter | rejected | dropped because a narrow window is what the cards are for; the App's width there was not measured |
