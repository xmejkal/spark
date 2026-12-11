# P1890: a case and a duck from a project's layout

Spike [P1890](https://github.com/xmejkal/spark/issues/2707), 2026-12-11, a sub-issue of the 3D epic
[P1197](https://github.com/xmejkal/spark/issues/1745).

> **TL;DR** Yes, for one project. A script made a case and a hollow duck around the PO's button-light perfboard.
> The part positions come from the layout data. The heights and the board facts are typed by hand. Nothing is printed.

## The PO's words, 2026-12-11

> "from something like make a drone that looks like a duck, it could also make the case for the generated
> electronics, also from the perfboard, ot just the pcb.. [...] thats the vision. You can already design and
> prototype parts of that"

## What was made

![The duck](pictures/duck-closed.jpg)

![The duck cut open, with the board inside](pictures/duck-cut.jpg)

![The plain case, open](pictures/case-open.jpg)

- A case of a tray, a lid, a button cap and a light pipe, as STEP and STL files.
- A duck of two hollow halves with a beak, eyes, wings, a button on the back and a light pipe, as STL files. It is
  about 189 x 144 x 119 mm.
- The script is [cover.py](trial/cover.py). It reads the output of `show-layout --json` and uses build123d.
  The duck uses its own distance fields in numpy.

## Checks that ran, by script

- No part box hits the case or the duck, and both lids lower straight on. The duck check allows 0.15 mm of overlap.
- The case walls are 2.0 mm at four probed places. The thinnest duck wall is 2.18 mm.

## What is not true yet

- Nothing was printed. The fit of the lid, the feel of the button and the light through the 40 mm pipe are untested.
- The case follows another layout with the same kinds of part. The duck's sizes are fixed for a 100 x 75 mm board.
- Some duck meshes have non-manifold edges (gaps that a slicer must repair). The duck has no STEP.
- The duck's USB hole is deep and cuts the left wing. The halves have a lip and no screws.

## What spark lacks to do this by itself

- Part heights and bodies, and the place and direction of the USB socket.
- The board's thickness and mounting holes.
- Which parts a person touches or sees.

## How spark could propose a cover (belief)

1. Show the board in 3D, and ask the person to confirm the heights.
2. Ask: a plain case or a shape? What do you press, what do you see, where does the cable leave, is there a battery?
3. Ask for the printer bed, the material and the screws that the person has.
4. Show pictures, run the checks, then give the files and a print list.

It builds on `make-case` and `BoardMechanics` ([3D and space](../../guide/3d-and-space.md)). A themed shell is one
more `CaseMaker` that holds a case or a board inside it (belief). It is step 3D-5 of
[the release plan](../2026-12-11-p1197-3d-releases/plan.md).
