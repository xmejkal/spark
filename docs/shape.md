# The shape of Spark

How each need is met, and by which screen. Written by an agent on 2027-01-02 from the notes, the code and the pages named here. Petr has not confirmed it.
Spark was built before it had this page, so it says what is there and what is missing. It plans nothing new.

Each story with its spec, command, code, screens and tests is in [the map of needs](guide/need-map.md), which is made from the notes. This page does not repeat it.

## Needs and how each is met

| need | how it is met | what is missing |
| --- | --- | --- |
| [Start from a vague idea](../notes/need-start-from-a-vague-idea.md) | the talk asks at most three questions, and `needs` keeps the list | nothing known |
| [Use what I own](../notes/need-use-what-i-own.md) | the drawer in the person's own store is matched before Spark's records | the detail of a part with its 3D model, and orders of other shops |
| [No guess](../notes/need-no-guess.md) | each fact names its source, and a check that was not able to look says so | a check that the firmware really uses each part, and the choice of the breadboard |
| [Breadboard first](../notes/need-breadboard-first.md) | the sheet, the board viewer and the simulation come before any printed board | one seen walk to a lit external LED |
| [Change at any time](../notes/need-change-anytime.md) | a moved part stays, and the sheet says that it is out of date | a changed need in the middle |
| [The firmware is mine](../notes/need-firmware-is-mine.md) | Spark gives the pins as a file and checks the names, and the talk writes the firmware | nothing known |
| [My yes at the bench](../notes/need-my-yes-at-the-bench.md) | a flash and a live line run only after a yes in the person's own terminal | a look that does not restart the board |
| [Try things live](../notes/need-try-things-live.md) | a grant for some minutes on one board | a screen |
| [With or without an AI](../notes/need-with-or-without-ai.md) | the same Operations stand behind the page, the chat and the terminal | one walk on the page from a goal to a kept file |
| [Free and local](../notes/need-free-and-local.md) | everything but the simulation runs on the person's computer | a simulation on the person's computer |
| [Any device](../notes/need-any-device.md) | the page and the chat card show the same screens | the steps that need a cable or a terminal |
| [A solid gadget](../notes/need-solid-gadget.md) | the perfboard plan | order files, and a case |
| [A stranger can](../notes/need-a-stranger-can.md) | the README and `/spark:setup` | a stranger who tried it |
| [Share parts](../notes/need-share-parts.md) | not met | all of it |

## What Spark stands on

Spark copies the parts of platform-base that it uses ([the copies](guide/platform-copy.md)) and never edits them. `modules.json` lists Spark's own modules, and which of them
another app may use one day.

## Screens

Each screen is code in `screens/src/`, and the page and the card in Claude show the same ones. There is no saved screen file, because these screens were written before the
factory had that form. A new screen starts as a saved file (the factory's skill `screens`), and an old one moves when it is changed anyway.

| screen | who and what for | code |
| --- | --- | --- |
| Home and project | see each step and the one next step | `flow_view.ts` |
| Projects | open or begin a project | `projects_view.ts` |
| Needs and picks | agree to the needs, and pick a part for each | `needs_view.ts` |
| Drawer | see what the person owns | `drawer_view.ts` |
| Shopping list | see and print what is missing | `shopping_view.ts` |
| Requirements | keep the picks as the file that the build reads | `requirements_view.ts` |
| Build | make the sheet, the pins and the board | `build_view.ts` |
| The board | wire step by step, move a part, take it back, turn it in 3D | `app.ts` |
| Perfboard | add the perfboard plan | `add_surface_view.ts` |
| Checks | read the problems of the design or the firmware | `check_view.ts` |
| Scenario | see what a simulation would do | `scenario_view.ts` |
| Image, deploy and look | see what a flash would do, and what is on the cable | `image_view.ts`, `deploy_view.ts`, `look_view.ts` |

Four stories are mostly about a screen that is not there yet: [settings in one place](../notes/story-settings-in-one-place.md), [choose my breadboard](../notes/story-choose-my-breadboard.md),
[a screen says why](../notes/story-screen-says-why.md) and [watch the AI do it](../notes/story-watch-the-ai-do-it.md).
