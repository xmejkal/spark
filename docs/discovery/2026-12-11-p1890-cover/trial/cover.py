"""PROTOTYPE P1890: a case and a duck from a show-layout scene. uv run ... python cover.py layout.json [output folder]"""
import json, math, pathlib, re, struct, sys, tempfile
import numpy as np
from build123d import *

HERE = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp())  # where the files go
data = json.load(open(sys.argv[1]))["data"]
MM = 25.4 / 96
# ---- what spark's records do not hold yet (see notes.md) ----
BOARD = {"dfrobot-fit0193": dict(w=100, d=75, t=1.6, holes=[(2.35, 2.4), (97.65, 2.4), (2.35, 72.6), (97.65, 72.6)])}[data["surface"]["record"]]
H = dict(button=4.7, led=10.6, resistor=2.6, under=1.9, socket=11.0, xiao_top=15.4)
W, D, T = BOARD["w"], BOARD["d"], BOARD["t"]
def xy(p): return (p[0] - W / 2, D / 2 - p[1])
at = {h["name"]: xy([v * MM for v in h["at"]]) for h in data["holes"]}

# ---- part bodies as boxes (name, x0, x1, y0, y1, z0, z1) ----
bodies, led, button, usb = [("pcb", -W/2, W/2, -D/2, D/2, -T, 0)], None, None, None
def body(n, cx, cy, sx, sy, z0, z1): bodies.append((n, cx - sx/2, cx + sx/2, cy - sy/2, cy + sy/2, z0, z1))
for part in data["parts"]:
    pins = {p["pin"]: at[p["hole"]] for p in part["pins"]}
    cx, cy = np.mean(list(pins.values()), axis=0)
    if part["id"] == "board":
        u = np.subtract(pins["D0"], pins["D6"]); u = np.round(u / np.linalg.norm(u)); v = np.abs(u[::-1])
        along = lambda l, w: abs(u) * l + v * w
        body("xiao pcb", cx, cy, *along(21, 17.8), H["socket"], H["socket"] + 1.2)
        for x, y in pins.values(): body("socket", x, y, 2.5, 2.5, 0, H["socket"])
        body("shield", *(np.array([cx, cy]) - u * 1.5), *along(10.8, 12.6), 12.2, 14)
        c = np.array([cx, cy]) + u * 8.6; usb = (c, u)
        body("usb", *c, *along(7.4, 8.94), 12.2, H["xiao_top"])
    elif re.search("Button", part["id"]): button = (cx, cy); body("button", cx, cy, 6, 6, 0, H["button"])
    elif part["id"].startswith("Led"): led = (cx, cy); body("led", cx, cy, 5.9, 5.9, 0, H["led"])
    elif re.match(r"R\d", part["id"]):
        d = np.abs(np.subtract(*pins.values())); body("resistor", cx, cy, 6.4 if d[0] > d[1] else 2.4, 2.4 if d[0] > d[1] else 6.4, 0.1, H["resistor"])
    else: raise SystemExit("no height for part " + part["id"])
for h in {h for j in data["joins"] for h in j["holes"]} | {p["hole"] for q in data["parts"] for p in q["pins"]}:
    body("solder", *at[h], 1.8, 1.8, -T - H["under"], -T)
holes = [xy(h) for h in BOARD["holes"]]
for x, y in holes: body("screw", x, y, 4.5, 4.5, 0, 1.5)

# ============ 1. the case ============
GAP, WALL, FLOOR, STAND, SPLIT = 0.5, 2.0, 2.0, 4.0, 6.0
IW, ID, R = W + 2 * GAP, D + 2 * GAP, 3.0
zf = -T - STAND                              # floor, inside
zi = max(b[6] for b in bodies) + 1.5         # ceiling, inside
def rbox(w, d, z0, z1, r): return Pos(0, 0, z0) * extrude(RectangleRounded(w, d, r), z1 - z0)
def cyl(x, y, d, z0, z1): return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)
shell = rbox(IW + 2*WALL, ID + 2*WALL, zf - FLOOR, zi + WALL, R + WALL)
shell = fillet(shell.edges().filter_by(Axis.Z, reverse=True), 1.5) - rbox(IW, ID, zf, zi, R)
big = rbox(IW + 20, ID + 20, zf - 10, SPLIT, 1)
tray = shell & big
for x, y in holes: tray += cyl(x, y, 5.5, zf - 0.1, -T); tray -= cyl(x, y, 2.1, zf - 1, -T + 0.1)
lid = shell - big
ring = lambda o, z0, z1: rbox(IW - 2*o, ID - 2*o, z0, z1, R - o) - rbox(IW - 2*0.15 - 2.4, ID - 2*0.15 - 2.4, z0, z1, R - 1.35)
lid += ring(0.15, SPLIT - 3, SPLIT) + ring(-0.1, SPLIT, SPLIT + 2)
c, u = usb
face = np.abs(u) @ np.array([IW / 2 + WALL / 2, ID / 2 + WALL / 2])
port = Pos(*(c * np.abs(u[::-1])), 13.8) * Rot(0, 0, math.degrees(math.atan2(u[1], u[0])) - 90) * (Pos(0, face, 0) * Rot(90, 0, 0) * extrude(RectangleRounded(12.5, 7, 3), 5, both=True))
lid -= port
for (x, y), bore, bottom in ((led, 5.6, H["led"] + 0.8), (button, 6.6, 12.0)):
    lid += cyl(x, y, bore + 2.6, bottom, zi + 0.1); lid -= cyl(x, y, bore, bottom - 1, zi + WALL + 1)
cap = cyl(*button, 6.2, H["button"] + 0.15, zi + WALL + 2) + cyl(*button, 9, 10.7, 12.0)
cap = fillet(cap.edges().sort_by(Axis.Z)[-1], 1.5)
pipe = cyl(*led, 5.5, H["led"] + 0.6, zi + WALL + 0.6)
for n, s in dict(case_tray=tray, case_lid=lid, case_button=cap, case_lightpipe=pipe).items():
    export_step(s, str(HERE / f"{n}.step")); export_stl(s, str(HERE / f"{n}.stl"), tolerance=0.03, angular_tolerance=0.15)

print("== case")
bad = []
for n, x0, x1, y0, y1, z0, z1 in bodies:
    b = Pos((x0+x1)/2, (y0+y1)/2, (z0+z1)/2) * Box(x1-x0, y1-y0, z1-z0)
    if n == "pcb": b = rbox(W, D, z0, z1, 2.0)
    if n == "screw": b = cyl((x0+x1)/2, (y0+y1)/2, x1-x0, z0, z1)
    for pn, p in (("tray", tray), ("lid", lid), ("button", cap), ("lightpipe", pipe)):
        i = p & b
        vol = sum(s.volume for s in i.solids()) if i is not None else 0
        if vol > 0.01: bad.append((n, pn, round(vol, 2), (round((x0+x1)/2, 1), round((y0+y1)/2, 1))))
print("part bodies x case:", bad or f"none of {len(bodies)} boxes")
vol = lambda i: 0 if i is None else sum(s.volume for s in i.solids())
print("lid x tray, mm3 (closed and on the way down):", [round(vol((Pos(0, 0, dz) * lid) & tray), 3) for dz in (0, 1.5, 3, 6)])
print("button/pipe x lid, mm3:", round(vol(cap & lid), 3), round(vol(pipe & lid), 3))
print("solids per part (1 = nothing floats):", {n: len(s.solids()) for n, s in dict(tray=tray, lid=lid, cap=cap, pipe=pipe).items()})
def thick(s, p, axis):  # length of material along a thin probe
    size = [0.1, 0.1, 0.1]; size[axis] = 8
    return round(vol(s & (Pos(*p) * Box(*size))) / 0.01, 2)
print("walls mm: tray side", thick(tray, (IW/2 + 1, 10, 0), 0), "tray floor", thick(tray, (10, 0, zf - 1), 2),
      "lid side", thick(lid, (IW/2 + 1, 10, 12), 0), "lid top", thick(lid, (10, -10, zi + 1), 2))

# ============ 2. the duck (signed distance fields, mm; negative = inside) ============
CZ, ZMIN, DW, DS = 8.0, -24.0, 2.4, 8.17
def ell(P, c, r):
    q = [(P[i] - c[i]) / r[i] for i in range(3)]
    k0 = np.sqrt(q[0]**2 + q[1]**2 + q[2]**2); k1 = np.sqrt(sum((q[i] / r[i])**2 for i in range(3)))
    return np.where(k0 < 1e-3, -min(r), k0 * (k0 - 1) / np.maximum(k1, 1e-9))
def cone(P, a, b, ra, rb):
    a, b = np.array(a, float), np.array(b, float); d = b - a
    t = np.clip(sum((P[i] - a[i]) * d[i] for i in range(3)) / (d @ d), 0, 1)
    return np.sqrt(sum((P[i] - a[i] - t * d[i])**2 for i in range(3))) - (ra + (rb - ra) * t)
def sm(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
HEAD = (54, 0, 68)
def core(P):
    f = ell(P, (0, 0, CZ), (82, 64, 45))
    f = sm(f, sm(ell(P, HEAD, (33, 31, 31)), cone(P, (42, 0, 24), (53, 0, 62), 27, 22), 10), 14)
    return sm(f, cone(P, (-58, 0, 16), (-98, 0, 46), 25, 4), 18)
def outer(P):
    f = core(P)
    for s in (-1, 1):
        w = sm(ell(P, (-6, s * 59, 14), (34, 10.5, 21)), cone(P, (-18, s * 58, 14), (-52, s * 49, 27), 11, 3), 12)
        f = sm(f, w, 2.5)
    return np.maximum(f, ZMIN - P[2])
def inner(P): return np.maximum(core(P) + DW, ZMIN + DW - P[2])
def rod(P, x, y, d, z0, z1): return np.maximum.reduce([np.hypot(P[0] - x, P[1] - y) - d / 2, z0 - P[2], P[2] - z1])
def usb_tunnel(P):
    along = (P[0] - c[0]) * u[0] + (P[1] - c[1]) * u[1]; side = (P[0] - c[0]) * u[1] - (P[1] - c[1]) * u[0]
    return np.maximum.reduce([np.hypot(np.maximum(abs(side) - 3.25, 0), np.maximum(abs(P[2] - 13.8) - 0.5, 0)) - 3.25, 4 - along])
def surf(x, y):  # height of the back above (x, y)
    z = np.arange(20, 120, 0.1); f = outer((np.full_like(z, x), np.full_like(z, y), z)); return float(z[np.argmax(f > 0)])
zb, zl = surf(*button), surf(*led)
def shellf(P): return np.maximum(outer(P), -inner(P))
def duck_bottom(P):
    f = np.maximum(shellf(P), P[2] - DS)
    lip = np.maximum.reduce([inner(P) + 0.2 + 0 * P[2], -(inner(P) + 1.8), abs(P[2] - DS) - 3])
    lip = np.minimum(lip, np.maximum.reduce([inner(P) - 0.3, -(inner(P) + 1.8), abs(P[2] - (DS - 2)) - 1]))
    f = np.minimum(f, lip)
    for x, y in holes:
        f = np.minimum(f, np.maximum(rod(P, x, y, 7, ZMIN, -T), inner(P) - 0.5))
        f = np.maximum(f, -rod(P, x, y, 2.2, -12, 1))
    return f
def duck_top(P):
    f = np.maximum(shellf(P), DS - P[2])
    for (x, y), bore, bottom in ((led, 5.6, H["led"] + 0.8), (button, 6.8, 14.0)):
        f = np.minimum(f, np.maximum(rod(P, x, y, bore + 3, bottom, 90), outer(P)))
    f = np.maximum(f, -rod(P, *led, 5.6, H["led"], 90)); f = np.maximum(f, -rod(P, *button, 6.8, 10, 90))
    f = np.maximum(f, -rod(P, *button, 19, zb - 2.5, 90))      # recess for the big cap
    return np.maximum(f, -usb_tunnel(P))
def duck_button(P):
    f = np.minimum(rod(P, *button, 6.2, H["button"] + 0.15, zb), rod(P, *button, 9, 12.4, 14))
    return f
def duck_cap(P):  # glued on the rod from outside: a one-piece cap could not pass the guide
    dome = np.maximum(ell(P, (*button, zb - 1), (8.8, 8.8, 5.5)), zb - 2.3 - P[2])
    return np.maximum(dome, -rod(P, *button, 6.4, 0, zb + 0.2))
def duck_pipe(P): return np.maximum(rod(P, *led, 5.4, H["led"] + 0.6, 90), outer(P) - 1.2)
n = np.array([0.74, 0.56, 0.36]); n /= np.linalg.norm(n)
eyes_at = [np.array(HEAD) + np.array([33, 31, 31]) * n * np.array([1, s, 1]) for s in (-1, 1)]
def duck_eyes(P): return np.maximum(np.minimum(*[ell(P, e, (5.2, 5.2, 6.2)) for e in eyes_at]), -outer(P))
def duck_glint(P): return np.minimum(*[ell(P, e + np.array([3.6, s * 2.4, 3.4]), (1.8, 1.8, 1.8)) for s, e in zip((-1, 1), eyes_at)])
def duck_beak(P):
    f = sm(ell(P, (88, 0, 63), (20, 19, 6.5)), ell(P, (84, 0, 55.5), (16, 14, 4.5)), 3)
    return np.maximum(f, -outer(P))

def nets(f, lo, hi, step):  # naive surface nets: one vertex per crossed cell, one quad per crossed edge
    ax = [np.arange(lo[i], hi[i] + step, step, dtype=np.float32) for i in range(3)]
    F = f(np.meshgrid(*ax, indexing="ij")).astype(np.float32); F[F == 0] = 1e-4
    cells = tuple(s - 1 for s in F.shape); acc = np.zeros((*cells, 3), np.float32); cnt = np.zeros(cells, np.float32)
    quads = []
    for a in range(3):
        G = np.moveaxis(F, a, 0); i, j, k = np.nonzero((G[:-1] < 0) != (G[1:] < 0))
        t = G[i, j, k] / (G[i, j, k] - G[i + 1, j, k])
        rest = [x for x in range(3) if x != a]
        idx = [None] * 3; idx[a], idx[rest[0]], idx[rest[1]] = i, j, k
        p = np.stack([ax[d][idx[d]] for d in range(3)], 1); p[:, a] += t * step
        ring = []
        for dj, dk in ((1, 1), (0, 1), (0, 0), (1, 0)):
            q = list(idx); q[rest[0]] = j - dj; q[rest[1]] = k - dk; q = tuple(q)
            np.add.at(acc, q, p); np.add.at(cnt, q, 1); ring.append(q)
        flip = (G[i, j, k] >= 0) ^ (a == 1)
        quads.append((ring, flip))
    ids = np.full(cells, -1, np.int64); used = cnt > 0; ids[used] = np.arange(used.sum())
    V = acc[used] / cnt[used][:, None]
    tris = []
    for ring, flip in quads:
        q = np.stack([ids[r] for r in ring], 1); q[flip] = q[flip][:, ::-1]
        tris += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return V, np.concatenate(tris)
def stl(name, V, F):
    t = V[F]; nm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); nm /= np.maximum(np.linalg.norm(nm, axis=1), 1e-9)[:, None]
    rec = np.zeros(len(F), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); rec["n"] = nm; rec["v"] = t
    (HERE / name).write_bytes(b"\0" * 80 + struct.pack("<I", len(F)) + rec.tobytes())
def watertight(F):
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    cnt = np.unique(e, axis=0, return_counts=True)[1]; return f"{(cnt != 2).sum()} bad edges"
print("== duck")
whole = ((-108, -76, -28), (112, 76, 104))
parts = dict(duck_bottom=(duck_bottom, (-108, -76, -28), (88, 76, 16), 0.8), duck_top=(duck_top, (-108, -76, 2), (92, 76, 104), 0.8),
             duck_button=(duck_button, (button[0]-11, button[1]-11, 2), (button[0]+11, button[1]+11, zb+8), 0.35),
             duck_cap=(duck_cap, (button[0]-11, button[1]-11, zb-5), (button[0]+11, button[1]+11, zb+8), 0.35),
             duck_pipe=(duck_pipe, (led[0]-4, led[1]-4, 8), (led[0]+4, led[1]+4, zl+3), 0.3),
             duck_eyes=(duck_eyes, (60, -32, 60), (98, 32, 96), 0.4), duck_glint=(duck_glint, (60, -32, 60), (98, 32, 96), 0.3),
             duck_beak=(duck_beak, (62, -22, 46), (112, 22, 74), 0.5))
for name, (f, lo, hi, step) in parts.items():
    V, F = nets(f, lo, hi, step); stl(name + ".stl", V, F); print(name, len(F), "tris,", watertight(F), "size", np.round(V.max(0) - V.min(0), 1).tolist())
def pts(b, step=0.4):
    g = [np.linspace(b[1+2*i] + 0.05, b[2+2*i] - 0.05, max(2, int((b[2+2*i] - b[1+2*i]) / step))) for i in range(3)]
    return np.meshgrid(*g, indexing="ij")
bad = {}
for b in bodies:
    P = pts(b)
    for pn in ("duck_bottom", "duck_top", "duck_button", "duck_cap", "duck_pipe"):
        deep = float(parts[pn][0](P).min())
        if deep < -0.15: bad[(b[0], pn)] = round(deep, 2)
print("part bodies x duck (deeper than 0.15):", bad or f"none of {len(bodies)} boxes")
way = {}
for dz in (2, 5, 10, 20, 35):  # lower the top half onto the board and the bottom half
    for b in bodies:
        P = pts(b); d = float(duck_top((P[0], P[1], P[2] - dz)).min())
        if d < -0.15: way[(b[0], dz)] = round(d, 2)
    V = nets(duck_bottom, (-108, -76, 0), (88, 76, 16), 1.6)[0]
    d = float(duck_top((V[:, 0], V[:, 1], V[:, 2] - dz)).min())
    if d < -0.3: way[("bottom half", dz)] = round(d, 2)
print("top half straight down:", way or "free")
# wall: nearest distance from the cavity surface to the outer surface
from scipy.spatial import cKDTree
Vo = nets(outer, *whole, 1.0)[0]; Vi = nets(inner, *whole, 1.0)[0]
d = cKDTree(Vo).query(Vi)[0]; print("duck wall mm: min %.2f, 1st percentile %.2f, median %.2f (set %.1f)" % (d.min(), np.percentile(d, 1), np.median(d), DW)); thin = Vi[d < 1.8]; print("  under 1.8 mm:", len(thin), "of", len(d), "points", (thin.min(0).round(), thin.max(0).round()) if len(thin) else "")
json.dump(dict(button=button, led=led, zi=zi, zb=zb), open(HERE / "places.json", "w"), default=float)
