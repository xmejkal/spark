The button-and-LED project of the journey guide on the Seeed Studio XIAO ESP32-C6, as built on 2026-10-16 for P267
(#300). Its requirements and board record are those of the P215 bench project, and `dist/board/circuit.json` keeps
only the parts, ports, traces and nets of its built circuit. The drawn breadboard (`breadboard.json`) is read from
these.

`dist/board/built-from.json` keeps the sha256 of each record (P2111). `../led-only-xiao/` and `../button-only-xiao/` are
overlays that a test copies into a project of this folder (`golden_breadboard.rebuild_as`), so their record names were
worked out inside a copy of this folder.
A PR that edits a record that a fixture uses turns that fixture's tests to `built_from_other_records`, and the refusal
names the record. Stamp the fixture again with (and build it again in full with `check_spine.py requirements.json --keep .`
on a copy, if its circuit moved):

    SPARK_HOME=<empty store> PYTHONPATH=scripts python3 -c "import sys; from spark.breadboard import sheet; sheet.record_built_from(sys.argv[1] + '/requirements.json', sys.argv[2])" <fixture> <fixture>/dist/board/built-from.json
