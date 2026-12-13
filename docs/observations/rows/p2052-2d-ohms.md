# P2052: the 2D resistor reads "4.7k" through ohms_of: rows

Card: [P2052 #2914](https://github.com/xmejkal/spark/issues/2914). A one-line fix with one test. One refuter on Opus. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the 2D drawing passed the raw value to `ResistorColorCode.bands`, so "4.7k" raised while 3D drew its bands | card | acted | `AxialResistorDrawing.svg` reads the value through `part_families.ohms_of`, as `PartFamily.bands` does; the test draws "4.7k" and "4700" to the same bytes; the old line, planted by hand, fails it |
| 2 | the card's premise: a project's 4.7k resistor did not reach the drawing as "4.7k". tscircuit gives back "4.7kΩ", and `drawing_catalog.to_ohms` makes it "4700" before 2D and 3D read it. "4.7k" reaches the drawing only through `parts.py --make-picture --family ... --parameter ohms=4.7k` | refuter 1 | acted | a comment on the card says so; a test runs that command with "4.7k" and gets the bands and the likeness of "4700" |
| 3 | `make_picture._drawn_of_family` gives Wokwi the raw "4.7k" | refuter 2 | rejected | dropped because the Wokwi part's value is neither shown nor compared in the answer: planted both ways, the new test gives the same likeness |
| 4 | `ohms_of` on None, numbers, "330", "1M", "4K7" and words | refuter 3 | rejected | the refuter ran each: the old sentences come for no ohms and for a value that is no number |
| 5 | the band rule is written twice (`PartFamily.bands` and the drawing), and there are two ohms readers (`part_families.ohms_of`, `drawing_catalog.to_ohms`) | refuter 5 | raised | a comment on P2037 [#2894](https://github.com/xmejkal/spark/issues/2894), the open card of the one look for 2D and 3D |
