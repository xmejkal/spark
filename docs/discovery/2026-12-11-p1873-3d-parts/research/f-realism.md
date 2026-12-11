# P1873 research F: the realistic 3D prototype, its size sources and what differs

Look at `real-bread.png` and `real-perf.png`. Live: `bb.html` (no maker model), `bbx.html` (Seeed's XIAO board file, not for committing).
Rebuild: `sh build.sh`. Serve: `python3 serve.py` (port 8771).

## Sources of the sizes (mm)

| What | Size | Source |
|---|---|---|
| Breadboard | 82.1 x 53.0 x 8.3 plus 1.0 adhesive pad; terminal strip 35.0 wide; channel 2.2 wide, 3.0 deep; pitch 2.54; e to f 7.6; j to the nearer rail 6.7; rail groups of 5, gap 5.08 | https://www.pololu.com/file/0J1701/pololu-400pt-breadboard-dimensions.pdf (drawing of 22 July 2019, Pololu 4000) |
| Breadboard, measured on that drawing | row 1 4.15 from the board end; rails offset half a pitch from the rows, 25 holes a line; rail pair 2.54 apart | same |
| FIT0193 | 100 x 75, 2.54 grid, 4 mounting holes of 3 | https://www.dfrobot.com/product-824.html (the page also says "3x4mm") |
| FIT0193 hole places | first hole 5.55, 5.75; rails at y 3.21 and 71.79 | spark's record, from https://dfimg.dfrobot.com/enshop/image/data/FIT0193/protoboardpro_layerout.png |
| FIT0193, read from pictures | split "leaf" pads about 2 square; mounting hole centres 2.35 from the sides; corner radius 2; black mask, gold pads, the printed text | the layout image above and https://dfimg.dfrobot.com/enshop/image/data/FIT0193/FIT0193_TOP_03.jpg |
| Button | 6 x 6, height 4.3, body 3.4, plunger 3.5 across, legs 0.7 x 0.3, pitch 6.5 x 4.5 | Omron B3F, page 4: https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf |
| LED | dome 5, rim 5.9 x 1.0, 8.6 long, leads 0.5 square, 2.54 apart | Kingbright L-7113ID, V.29A, page 1 (spark's kept copy, sha256 folder 7564b2b9...) |
| Resistor | body 6.3 x 2.4, lead 0.55 | Yageo CFR: https://cdn.sparkfun.com/assets/a/9/3/0/e/yageo-cfr_datasheet.pdf (value read from a search result's summary, p. 9) |
| XIAO outline, USB shell and shield places | 17.8 x 21, shell 8.94 wide, shield 12.6 x 10.8 | spark's own drawing in the scene |

## Where spark's drawing differs from the real part

Breadboard (the 3D uses the real places, and moves the wire ends with them):
- Outline: the sheet draws 83.8 x 58.8, real 82.1 x 53.0.
- Rails sit too far out: 21.56 and 24.21 from the centre line, real 20.67 and 23.21 (about 1 mm).
- The two holes of a rail pair are 2.65 apart, real 2.54.
- Rail holes start 0.85 too far along: spark 0.83 of a pitch after row 1, real half a pitch.
- Terminal holes, e to f, rail grouping and the + / - order match.
- The sheet shows round dots. Real holes are square with a chamfer.

Perfboard:
- Hole places match the record (taken from the maker's layout image, nothing measured on a board).
- The scene has no mounting holes, no printed text, and no split pad shape.

Two things are examples, not spark's plan: the pure solder bridge (step 7) and the yellow insulated wire (step 10).
spark's own plan says bare wire for both.

## Assumed (no source)

- Perfboard thickness 1.6; drill 1.0.
- Breadboard hole: 1.8 chamfer, 1.04 shaft, 5 deep, the clips inside. The breadboard is the Pololu one; yours may differ.
- Jumper wire: 1.4 insulation, 0.64 core (about AWG22), bend radius 0.7, 1.3 stripped.
- Dupont: housing 2.5 x 14, the latch window, the wire's hang. Dupont wires keep the holes but not the sheet's routes.
- Female socket 8.5, header plastic 2.5, XIAO board 1.2, shield 1.8, USB shell 3.2 high and 1.8 overhang.
- Resistor colours: 330 ohm at 5 % (spark's data also assumes the gold band). Body height above the board.
- Solder fillet shape and size; trimmed leg length 1.5; underside wire 0.54.
- Maker model: scaled by its width, as in the first prototype. It shows no shield can.

## What spark's data lacks for a product feature

- A 3D shape per part family, with heights, lead sizes and where the body sits. Today only a flat drawing and a body box.
- Real breadboard geometry as a record (which breadboard, outline, hole shape, rail places).
- Board facts for a perfboard: thickness, drill, pad shape and size, mounting holes, printed text.
- Wires as data: route points in mm, colour, gauge, kind. Here the routes are read back out of the SVG.
- Per trail: bridge, bare or insulated wire, and where it is soldered. The scene gives only the kind and the pad names.
- Heights where wires cross. The prototype guesses them by lifting the later wire.
- Which leg of a part goes where when legs must be bent, and a socket or soldered-direct choice for a module.
