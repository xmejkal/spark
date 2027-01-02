# The stages of Spark

What a person does at each stage of a gadget, in the form of the factory's skill `stages`. Written by an agent on 2027-01-02. **Words**: Petr said it. **Code**: it is there.
**Guess**: the agent's proposal, with no yes yet. What follows what, and who does it, is in [the flow file](../flows/gadget.yaml).

| # | stage | is it there? | goes in | the items | the person | goes out | needs |
|---|---|---|---|---|---|---|---|
| 1 | Say the idea | yes | the person's words | one | says | the goal and the needs | the talk, or a list |
| 2 | Know the parts | yes, one shop only | words, a photo, an order | a flow of items | looks, corrects | the drawer, and records with sources | a list |
| 3 | Pick a part for each need | yes | the needs, the drawer | several for one need | chooses | the requirements file, and the shopping list | a list with presses |
| 4 | Make and check the design | yes | the requirements file | one | looks | the sheet, the pins, the board, the problems | a viewer |
| 5 | Arrange and wire | yes | the built design | one | moves parts, goes step by step | the kept places, and the wired breadboard | an editor of places |
| 6 | Write and check the firmware | yes, the names only | the pins, the needs | one | reads, decides | the program | the talk |
| 7 | Try it without a board | in part, paid and in the cloud | the program, a story of presses | one | looks | a dated log | a viewer |
| 8 | Put it on the board | yes, in the terminal | the program, the board | one | says yes | a running gadget, or the reason why not | a viewer and a yes |
| 9 | Change it | in part | a working project | one | says what changes | a new design, and what is out of date | the stages above |
| 10 | Keep it | the perfboard plan only | a gadget that worked | one | chooses | order files, a case | a viewer |

Only stage 5 needs an editor, because there the place of a thing matters. It is there.

## Where a stage is not finished

- **1, the idea (words):** "the AI guides him through brainstorming the DIY idea". Spark keeps the goal and the needs. It does not keep the ideas that were set aside (**guess**: nobody has asked for that yet).
- **7, without a board (code):** a real run spends minutes of a paid service, so the page and the chat show the dry run only.
- **8, on the board (code):** the page shows the dry run only, because a flash erases the board. The yes stays in the terminal.
- **9, change (words):** "let's add another joystick". Spark says what is out of date. No release holds the rest ([the question](../notes/question-change-in-the-middle-when.md)).
- **10, keep (words):** "a PCB he can order" and "3D-printed parts". Both come after the firmware works.

## Skip when

- 2: each need is met by a part that Spark knows already.
- 7: the board or a part is unknown to the simulator. Then the real board is the test.
- 10: the person wanted to try an idea and is done.
