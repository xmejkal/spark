# The layout as data: `layout.py show`

`layout.py show` (op `show-layout`, P1237) gives the layout the next build draws on a project's breadboard, as data:
each part's holes and step, each join and each step. It reads the project and writes nothing. It is the read half
of design row 12; `layout.py edit` comes later.

```
python3 scripts/layout.py show --project . --json
python3 scripts/layout.py show --project . --holes all --svg --json
```

It plans as the build does, in the project folder: after you move a part in Wokwi and before the next build, it
shows the moved part, as the next build will draw it. The sheet, `breadboard.md`, still says the last build's holes
until that build.

## The keys of `data`, schema 1

| Key | Holds |
| --- | --- |
| `schema` | `1`. A key added later keeps it; a key renamed, removed or given another meaning raises it. |
| `surface` | `{id, kind, record}`. `id` is the surface's name in the project, `kind` the sort of board; on a breadboard both are `breadboard`, and `record` is `null`. |
| `surfaces` | The project's other surface ids: `[]` until the layout record (L3). |
| `holes` | `[{name, group, at, taken_by}]`. By default only the holes a pin or a join takes; with `--holes all`, every hole. `at` is `[x, y]`, the hole's centre in the picture's px, with or without `view_box`. `taken_by` is `{"part": ID}`, `{"join": STEP}` or `null`, and see below. |
| `parts` | `[{id, step, turn, pins: [{pin, hole}]}]`. `step` is the number of the first step that puts the part in; `turn` is its turn in degrees. |
| `joins` | `[{kind, holes, ends, step}]`. `kind` is the sort of join (`jumper` today). `ends` holds one or two names, of an end or a rail. `step` is the join's key. |
| `steps` | `[{number, words}]`, every step from 1, as the sheet numbers them. |
| `view_box` | `[left, top, width, height]` of the picture, in the same px as `at`, with `--svg` only. It holds the note lines under the board, so it is taller than the holes. |
| `svg` | The picture's text, with `--svg` only: byte for byte the sheet's `breadboard.svg` after the next build. |

With `--holes all`, a hole under a part's body has `taken_by` `{"part": ID, "body": true}` (P1237 L2); the default
call leaves those holes out.

`surface.id` is the name, `surface.kind` the sort of board: the same word on a breadboard, two words later. In the
SVG, `data-part` matches `parts[].id` and `data-step` matches `joins[].step`.

A `null` is not a value to fill in. When the plan stops, `holes`, `parts` and `joins` are `null`, never `[]`, and
with `--svg` so are `view_box` and `svg`; the `problems` or `unchecked` item says why.

## Size

Claude's default call, the taken holes and no picture, is 4.8 to 8.3 KB on the four record fixtures (P1237 L2).
`--holes all` makes it 29 to 64 KB, with 36 to 239 holes under a body marked, and `--svg` adds 20 to 66 KB. The text
view's count leaves out the holes under a body, so it is the same in both modes. A call for Claude leaves both out; the screen asks for both. `--holes` and `--svg`
change only the `--json` answer: the text view lists the parts and the joins.

## Findings, notes and exit codes

- Exit 0: the layout is planned and joins the points as the steps do.
- Exit 1, `problems`: the board has no room (`no_hole_left`, `row_full`), or the drawing joins an end differently
  from the points (`not_joined`, `joined_to_other`, `joined_to_unused`). Wire from the steps in `breadboard.md`.
- Exit 2, `unchecked`: nothing is built (`not_built` and the other build codes of [the JSON page](json.md)), a part
  spark cannot draw (`no_drawing_fact`, its fix names the research step), an unknown `--surface`
  (`unknown_surface`), the requirements, the store or a file cannot be read (`requirements_unusable`,
  `store_problem`, `file_unusable`), or an argument is wrong.
- A move of yours that the next build cannot keep is one `notes` entry: `{subject, code, sentence}`, with the code of
  the sheet's kept moves, such as `pin-off-holes`. It changes no status.

Its paths are masked as the audit's and the flow's are: the project as `<project>`, the store as `<store>` and the
home folder as `~`.
