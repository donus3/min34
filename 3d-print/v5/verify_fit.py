"""Check that min34_v5 parts fit the board and each other. Run after gen_case.py with freecadcmd.

Every check prints PASS/FAIL; the script exits non-zero on any FAIL.
"""
import math
import os
import sys

import FreeCAD as App
import Mesh
import Part

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else os.getcwd()
sys.path.insert(0, HERE)
import gen_case as g  # noqa: E402  (importing rebuilds the parts from board.json)

V = App.Vector
board, outline, switches, holes, diodes = g.load_board(os.path.join(HERE, "board.json"))
doc = App.openDocument(os.path.join(HERE, "min34_v5.FCStd"))
pcb = doc.getObject("pcb").Shape
case = doc.getObject("case").Shape
plates = {"mx": doc.getObject("plate_mx").Shape, "choc": doc.getObject("plate_choc").Shape}
failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""))
    if not ok:
        failures.append(name)


def overlap(a, b):
    return a.common(b).Volume


def hull(points):
    pts = sorted(set(points))
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out
    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def prism(points_kicad, margin, z0, z1):
    pts = [g.kicad_to_cad(x, y) for x, y in hull(points_kicad)]
    face = Part.Face(Part.makePolygon(pts + [pts[0]])).makeOffset2D(margin, join=0)
    shape = face.extrude(V(0, 0, z1 - z0))
    shape.translate(V(0, 0, z0))
    return shape


def pad_points(fp, layer, with_net=True):
    return [(x, y) for p in fp["pads"] if p["layer"] == layer and (p["net"] or not with_net) for poly in p["poly"] for x, y in poly]


def footprint(ref):
    return next(f for f in board["fps"] if f["ref"] == ref)


# Envelopes of real parts (mm). Hotswap sockets are 1.85 tall, SOD-123 1.35, MX lower housing 14 wide.
sockets = [prism(pad_points(s, "B"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
# The left half is the same PCB flipped, with sockets soldered on F; its case is the mirror, so check F pads here.
sockets_left_half = [prism(pad_points(s, "F"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
diode_env = [prism(pad_points(d, "F"), 0.2, g.PCB_TOP, g.PCB_TOP + 1.35) for d in diodes]
xiao = g.box_xy(92.0, 57.1, 112.8, 81.2, g.PCB_TOP, g.PCB_TOP + 9)            # both Xiao pad rows
header_j2 = g.box_xy(92.2, 104.2, 108.5, 107.8, g.PCB_TOP, g.PCB_TOP + 11)
power_switch = prism(pad_points(footprint("SW_POWER_F1"), "F", False), 1.0, g.PCB_TOP, g.PCB_TOP + 3)
usb_plug = g.box_xy(96.0, 40.0, 106.0, 59.5, g.PCB_TOP + 0.5, g.PCB_TOP + 9)

check("case does not touch the PCB", overlap(case, pcb) < 1e-6)
check("case clears hotswap sockets", sum(overlap(case, s) for s in sockets) < 1e-6)
check("mirrored case clears left-half sockets", sum(overlap(case, s) for s in sockets_left_half) < 1e-6)
check("USB plug path through the wall is open", overlap(case, usb_plug) < 1e-6)
check("wall stands between the two v4 openings", case.isInside(g.kicad_to_cad(86.0, 75.0) + V(0, 0, g.PCB_TOP), 1e-4, True))
check("PCB inside the case cavity", overlap(pcb, g.slab(outline, g.WALL_IN, g.FLOOR, g.WALL_TOP)) > pcb.Volume - 1e-3)

for kind, plate in plates.items():
    p = g.PLATES[kind]
    top = g.PCB_TOP + p["top"]
    housings = [g.square(s["x"], s["y"], s["rot"], p["cutout"] - 0.1, g.PCB_TOP, top) for s in switches]
    keycaps = [g.square(s["x"], s["y"], s["rot"], 18.0, top + 1.0, top + 12) for s in switches]
    check(f"{kind}: plate valid solid", plate.isValid() and len(plate.Solids) == 1, f"{len(plate.Solids)} solid(s)")
    check(f"{kind}: plate does not touch the PCB", overlap(plate, pcb) < 1e-6)
    check(f"{kind}: plate does not touch the case", overlap(plate, case) < 1e-6)
    check(f"{kind}: switch housings pass the cutouts", sum(overlap(plate, h) for h in housings) < 1e-6)
    check(f"{kind}: plate clears diodes", sum(overlap(plate, d) for d in diode_env) < 1e-6)
    check(f"{kind}: plate clears Xiao, J2, power switch", overlap(plate, xiao) + overlap(plate, header_j2) + overlap(plate, power_switch) < 1e-6)
    check(f"{kind}: keycaps clear the case wall", sum(overlap(case, k) for k in keycaps) < 1e-6)
    edge_angles = []   # cutout edges at the plate top, against the switch's own socket pads from KiCad
    for s in switches:
        c = g.kicad_to_cad(s["x"], s["y"])
        near = [e for e in plate.Edges if len(e.Vertexes) == 2 and all(abs(v.Z - top) < 1e-6 for v in e.Vertexes)
                and ((e.Vertexes[0].Point + e.Vertexes[1].Point) / 2 - c - V(0, 0, top)).Length < p["cutout"] * 0.6]
        pad = next(pp["poly"][0] for pp in s["pads"] if pp["layer"] == "B" and pp["net"] and len(pp["poly"][0]) == 4)
        pad_angle = math.degrees(math.atan2(-(pad[1][1] - pad[0][1]), pad[1][0] - pad[0][0])) % 90
        cut_angles = {round(math.degrees(math.atan2(*reversed(tuple((e.Vertexes[1].Point - e.Vertexes[0].Point)[:2])))) % 90, 2) for e in near}
        edge_angles.append(min(min(abs(a - pad_angle), 90 - abs(a - pad_angle)) for a in cut_angles) if cut_angles else 99)
    check(f"{kind}: cutouts turned like their footprints (thumb keys too)", max(edge_angles) < 0.1, f"worst {max(edge_angles):.3f} deg")
    lips = []
    for s in switches:
        ring = g.square(s["x"], s["y"], s["rot"], p["cutout"] + 0.4, top - 5, top + 1).cut(
            g.square(s["x"], s["y"], s["rot"], p["cutout"], top - 6, top + 2))
        bb = plate.common(ring).BoundBox
        lips.append(round(bb.ZMax - bb.ZMin, 3))
    check(f"{kind}: clip lip is {p['lip']} mm at every switch", all(abs(t - p["lip"]) < 0.01 for t in lips), f"min {min(lips)} max {max(lips)}")
    for ref, (x, y) in g.plate_holes(holes).items():
        c = g.kicad_to_cad(x, y)
        inside = lambda r, z: plate.isInside(V(c.x + r, c.y, z), 1e-4, True)
        check(f"{kind}: {ref} screw hole open and seated on PCB",
              not inside(0, top - 0.5) and inside(g.M2_CLEAR_R + 0.5, top - 0.5) and inside(g.M2_CLEAR_R + 0.5, g.PCB_TOP + 0.05))

for ref, (x, y) in holes.items():
    c = g.kicad_to_cad(x, y)
    check(f"case: {ref} boss holds PCB with insert hole",
          case.isInside(V(c.x + g.BOSS_R - 0.3, c.y, g.PCB_BOTTOM - 0.05), 1e-4, True)
          and not case.isInside(V(c.x, c.y, g.PCB_BOTTOM - 1), 1e-4, True)
          and not pcb.isInside(V(c.x, c.y, g.PCB_TOP - 0.5), 1e-4, True))

check("case valid solid", case.isValid() and len(case.Solids) == 1, f"{len(case.Solids)} solid(s)")
for f in sorted(os.listdir(HERE)):
    if f.endswith(".stl"):
        m = Mesh.Mesh(os.path.join(HERE, f))
        check(f"{f} watertight", m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(), f"{m.CountFacets} facets")

print(f"\n{len(failures)} failure(s)", flush=True)
os._exit(1 if failures else 0)   # freecadcmd drops buffered output on sys.exit
