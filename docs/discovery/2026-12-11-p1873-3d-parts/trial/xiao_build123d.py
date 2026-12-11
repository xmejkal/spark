# Trial for P1873: a XIAO body from the record's facts. Guessed values are named GUESS.
import json, sys, time
from build123d import *
t0 = time.time()
ph = json.load(open(sys.argv[1]))["physical"]
h = ph["header"]
W, L = ph["width_mm"], ph["height_mm"]
GUESS = {"thickness": 1.2, "shield": (12, 11, 2.2), "usb": (9, 7.4, 3.2)}   # not in the record
T = GUESS["thickness"]
board = Pos(0, 0, T / 2) * Box(W, L, T)
ys = [-L / 2 + h["first_pad_from_edge_mm"] + i * h["pitch_mm"] for i in range(h["pins"][0])]
for x in (-h["row_spacing_mm"] / 2, h["row_spacing_mm"] / 2):
    for y in ys:
        board -= Pos(x, y, T / 2) * Cylinder(h["drill_mm"] / 2, T)
board.label, board.color = "pcb_from_record", Color(0.05, 0.35, 0.15)
sw, sl, sh = GUESS["shield"]
shield = Pos(0, 1.5, T + sh / 2) * Box(sw, sl, sh)
shield.label, shield.color = "GUESS_shield", Color(0.75, 0.75, 0.78, 0.55)
uw, ul, uh = GUESS["usb"]
usb = Pos(0, -L / 2 + ul / 2 - 1.3, T + uh / 2) * Box(uw, ul, uh)
usb = fillet(usb.edges().filter_by(Axis.Y), 1.4)
usb.label, usb.color = "GUESS_usb_c", Color(0.8, 0.5, 0.1, 0.65)
xiao = Compound(label="XIAO_ESP32_C6", children=[board, shield, usb])
# a case around the whole shape: 2 mm walls, 0.4 mm gap, USB cut-out
bb = xiao.bounding_box()
gap, wall = 0.4, 2.0
cx, cy = bb.center().X, bb.center().Y
iw, il, ih = bb.size.X + 2 * gap, bb.size.Y + 2 * gap, bb.size.Z + 2
outer = Pos(cx, cy, (ih - wall) / 2) * Box(iw + 2 * wall, il + 2 * wall, ih + wall)
outer = fillet(outer.edges().filter_by(Axis.Z), 3)
case = outer - Pos(cx, cy, ih / 2 + 0.5) * Box(iw, il, ih + 1)
case -= Pos(0, -L / 2 - 3, T + uh / 2) * Box(uw + 1, 8, uh + 1)
case.label, case.color = "case_tray", Color(0.85, 0.85, 0.8)
export_step(xiao, "xiao.step")
export_gltf(xiao, "xiao.glb", binary=True)
export_gltf(case, "case.glb", binary=True)
export_step(case, "case.step")
export_stl(case, "case.stl")
print("seconds", round(time.time() - t0, 2), "size", tuple(round(v, 2) for v in bb.size), "case valid", case.is_valid)
