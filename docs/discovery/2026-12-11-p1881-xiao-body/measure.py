"""P1881 trial: how far are the board's 14 XIAO holes from the holes of the placed body?

    uv run --no-project --python 3.12 --with build123d --with trimesh python measure.py out.step out.glb

Reads the exports only. The board's holes have radius 0.5 mm, the body's about 0.44 mm.
Also prints how high each XIAO part reaches, because a lost solid shows there.
"""
import sys
import numpy as np
import build123d as bd
import trimesh

# spark's footprint, in board mm: Mcu at x -8.6, rows 15.24 apart, pitch 2.54
PADS = [(-8.6 + side * 7.62, 7.62 - i * 2.54) for side in (-1, 1) for i in range(7)]


def fit_circle(points):
    a = np.c_[2 * points, np.ones(len(points))]
    return np.linalg.lstsq(a, (points ** 2).sum(1), rcond=None)[0][:2]


def circles(solid, low, high):
    return [np.array((e.arc_center.X, e.arc_center.Y)) for e in solid.edges()
            if e.geom_type == bd.GeomType.CIRCLE and low < e.radius < high]


step = bd.import_step(sys.argv[1])
board, xiao = step.children[0], step.children[1]
pcb = max(xiao.solids(), key=lambda s: s.bounding_box().size.X * s.bounding_box().size.Y)
for name, solid, low, high in (("board", board, 0.49, 0.51), ("body", pcb, 0.49, 0.51)):
    found = circles(solid, low, high)
    miss = [min(np.linalg.norm(c - pad) for c in found) for pad in PADS]
    print("STEP %s holes: worst %.4f mm over %d pads" % (name, max(miss), len(miss)))
box = pcb.bounding_box()
print("STEP body board z %.2f..%.2f, x %.2f..%.2f, y %.2f..%.2f (board top is 0.80)"
      % (box.min.Z, box.max.Z, box.min.X, box.max.X, box.min.Y, box.max.Y))
box = xiao.bounding_box()
print("STEP XIAO: %d solids, y %.2f..%.2f, top z %.2f" % (len(xiao.solids()), box.min.Y, box.max.Y, box.max.Z))

scene = trimesh.load(sys.argv[2])
meshes = []
for node in scene.graph.nodes_geometry:
    if node.startswith("Mcu"):
        transform, name = scene.graph[node]
        mesh = scene.geometry[name].copy()
        mesh.apply_transform(transform)
        meshes.append(mesh)
points = np.vstack([m.vertices for m in meshes])
# GLB is Y up and mirrors board x: board (x, y, z) = (-X, Z, Y)
points = np.c_[-points[:, 0], points[:, 2], points[:, 1]]
miss = []
for pad in PADS:
    distance = np.linalg.norm(points[:, :2] - pad, axis=1)
    rim = np.unique(points[(distance > 0.3) & (distance < 0.6), :2].round(5), axis=0)
    miss.append(np.linalg.norm(fit_circle(rim) - pad) if len(rim) > 5 else np.inf)
print("GLB body holes: worst %.4f mm over %d pads" % (max(miss), len(miss)))
print("GLB all XIAO meshes: y %.2f..%.2f, top z %.2f" % (points[:, 1].min(), points[:, 1].max(), points[:, 2].max()))
