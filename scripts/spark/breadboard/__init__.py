"""
The breadboard area (W6-B3, P694): the sheet a person wires from, its numbered steps, the drawn breadboard, the moves
kept across a rebuild, the changes on the bench, the readers of the kept sheet (`sheet_reading`) and the page with three tabs. It also holds the
pictures of parts and the four Operations on them (`keep_picture`, `picture_frame`, `make_picture`, `set_features`), which `parts.py` runs. The CLI `breadboard.py` stays in
`scripts/` and calls these modules. This file imports nothing, because an `__init__` that imports its modules made the
cycles of wave 5.
"""
