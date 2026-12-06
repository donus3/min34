"""Build the min34 v5 case, MX plate and Choc plate from the KiCad board.

1. Export the board:  <KiCad python3.9> export_board.py ../../pcb/min34.kicad_pcb board.json
2. Build:             <FreeCAD freecadcmd> gen_case.py   (run from this folder)

Writes case/plate STLs for the right half, mirrored copies for the left half,
and min34_v5.FCStd with every part placed on the PCB for inspection.
"""
import json
import os

import FreeCAD as App
import Mesh
import MeshPart
import Part

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else os.getcwd()
V = App.Vector

FLOOR = 2.5            # same floor as the v4 case
PCB_GAP = 6.8          # floor to PCB underside, same as v4 (battery + sockets)
PCB_T = 1.6
PCB_BOTTOM = FLOOR + PCB_GAP
PCB_TOP = PCB_BOTTOM + PCB_T
WALL_OUT = 5.0         # case outer = PCB edge + 5 mm, same as v4
WALL_IN = 0.5          # PCB to inner wall
PLATE_GAP = 0.2        # plate edge = PCB edge + 0.2, leaves 0.3 mm to the wall
WALL_TOP = PCB_TOP + 2.2   # flush with the Choc plate top

M2_CLEAR_R = 1.2       # 2.4 mm through hole
INSERT_R = 1.6         # M2 heat-set insert, 3.2 mm hole
INSERT_DEPTH = 4.0
PILOT_R = 1.1          # 2.2 mm: a longer M2 screw passes the insert
PILOT_DEPTH = 2.5      # insert + pilot end at the boss base, floor stays whole
BOSS_R = 3.0
POST_R = 2.5

# MX: plate top 5.0 mm above the PCB, 1.5 mm lip for the clips.
# Choc v1: plate top 2.2 mm above the PCB, 1.2 mm lip.
PLATES = {
    "mx": dict(top=5.0, bottom=2.0, cutout=14.0, lip=1.5),
    "choc": dict(top=2.2, bottom=0.0, cutout=13.8, lip=1.2),
}
RELIEF = 15.0          # pocket under the lip so the switch clips can catch

# Xiao, power switch and wire pads: no plate here, case wall lowered (v4 "pocket_interface").
CONTROLLER = (81.4, 49.4, 114.5, 120.0)       # KiCad x0, y0, x1, y1, plate keep-out
# v4 case openings (KiCad x0, y0, x1, y1), run out through the wall: USB + power switch on top, cable on the left.
WALL_OPENINGS = [(94.21, 40.0, 112.91, 60.51), (75.0, 85.35, 91.13, 98.39)]
WALL_OPENING_FLOOR = PCB_BOTTOM - 1.5


def kicad_to_cad(x, y):
    return V(x, -y, 0)


def box_xy(x0, y0, x1, y1, z0, z1):
    a, b = kicad_to_cad(x0, y1), kicad_to_cad(x1, y0)
    return Part.makeBox(b.x - a.x, b.y - a.y, z1 - z0, V(a.x, a.y, z0))


def square(x, y, rotation, size, z0, z1):
    s = Part.makeBox(size, size, z1 - z0, V(-size / 2, -size / 2, z0))
    s.rotate(V(0, 0, 0), V(0, 0, 1), rotation)
    s.translate(kicad_to_cad(x, y))
    return s


def cylinder(x, y, r, z0, z1):
    return Part.makeCylinder(r, z1 - z0, kicad_to_cad(x, y) + V(0, 0, z0))


def load_board(path):
    board = json.load(open(path))
    corners = []

    def corner(x, y):   # KiCad edge ends meet within ~1e-6 mm; reuse one point so faces share exact vertices
        p = kicad_to_cad(x, y)
        same = next((c for c in corners if (c - p).Length < 1e-3), None)
        if same is None:
            corners.append(p)
        return same or p

    edges = []
    for e in board["edges"]:
        if "line" in e:
            edges.append(Part.LineSegment(*(corner(*p) for p in e["line"])).toShape())
        else:
            a, mid, b = e["arc"]
            edges.append(Part.Arc(corner(*a), kicad_to_cad(*mid), corner(*b)).toShape())
    outline = Part.Face(Part.Wire(Part.__sortEdges__(edges)))
    switches = [f for f in board["fps"] if f["fpid"].startswith("CherryMX")]
    holes = {f["ref"]: (f["x"], f["y"]) for f in board["fps"] if f["fpid"].startswith("MountingHole")}
    diodes = [f for f in board["fps"] if f["fpid"].startswith("Diode")]
    return board, outline, switches, holes, diodes


def slab(face, offset, z0, z1):
    f = face.makeOffset2D(offset, join=2) if offset else face   # intersection join: arc join adds slivers at near-tangent outline kinks
    shape = f.extrude(V(0, 0, z1 - z0))
    shape.translate(V(0, 0, z0))
    return shape


def plate_holes(holes):
    """Screws through the plate: every hole outside the controller area."""
    x0, y0, x1, y1 = CONTROLLER
    return {r: p for r, p in holes.items() if not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1)}


def build_case(outline, holes):
    case = slab(outline, WALL_OUT, 0, WALL_TOP)
    case = case.cut(slab(outline, WALL_IN, FLOOR, WALL_TOP + 1))
    for opening in WALL_OPENINGS:
        case = case.cut(box_xy(*opening, WALL_OPENING_FLOOR, WALL_TOP + 1))
    for x, y in holes.values():
        case = case.fuse(cylinder(x, y, BOSS_R, FLOOR - 0.01, PCB_BOTTOM))
    for x, y in holes.values():
        case = case.cut(cylinder(x, y, INSERT_R, PCB_BOTTOM - INSERT_DEPTH, PCB_BOTTOM + 1))
        case = case.cut(cylinder(x, y, PILOT_R, PCB_BOTTOM - INSERT_DEPTH - PILOT_DEPTH, PCB_BOTTOM))
    return case.removeSplitter()


def diode_pocket(diode, z0, z1):
    pts = [kicad_to_cad(x, y) for pad in diode["pads"] if pad["layer"] == "F" for poly in pad["poly"] for x, y in poly]
    xs, ys = [p.x for p in pts], [p.y for p in pts]
    margin = 0.6
    return Part.makeBox(max(xs) - min(xs) + 2 * margin, max(ys) - min(ys) + 2 * margin, z1 - z0,
                        V(min(xs) - margin, min(ys) - margin, z0))


def build_plate(kind, outline, switches, holes, diodes):
    p = PLATES[kind]
    z0, z1 = PCB_TOP + p["bottom"], PCB_TOP + p["top"]
    plate = slab(outline, PLATE_GAP, z0, z1).cut(box_xy(*CONTROLLER, z0 - 1, z1 + 1))
    for s in switches:
        plate = plate.cut(square(s["x"], s["y"], s["rot"], p["cutout"], z0 - 1, z1 + 1))
        plate = plate.cut(square(s["x"], s["y"], s["rot"], RELIEF, z0 - 1, z1 - p["lip"]))
    if kind == "choc":
        for d in diodes:   # this plate rests on the PCB, so clear the diodes (SOD-123 is 1.35 mm tall)
            plate = plate.cut(diode_pocket(d, z0 - 1, z0 + 1.6))
    screws = plate_holes(holes)
    for x, y in screws.values():
        if p["bottom"] > 0:
            plate = plate.fuse(cylinder(x, y, POST_R, PCB_TOP, z0 + 0.01))
    for x, y in screws.values():
        plate = plate.cut(cylinder(x, y, M2_CLEAR_R, PCB_TOP - 1, z1 + 1))
    return plate.removeSplitter()


def pcb_solid(outline, board):
    pcb = slab(outline, 0, PCB_BOTTOM, PCB_TOP)
    for f in board["fps"]:
        for x, y, r in f["holes"]:
            pcb = pcb.cut(cylinder(x, y, r, PCB_BOTTOM - 1, PCB_TOP + 1))
    return pcb


def mirrored(shape):
    return shape.mirror(V(0, 0, 0), V(1, 0, 0))


def export_stl(shape, name):
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2, Relative=False)
    mesh.removeDuplicatedPoints()
    mesh.fixDegenerations(1e-5)
    mesh.removeDuplicatedFacets()
    mesh.write(os.path.join(HERE, name))
    return mesh


def main():
    board, outline, switches, holes, diodes = load_board(os.path.join(HERE, "board.json"))
    parts = {
        "case": build_case(outline, holes),
        "plate-mx": build_plate("mx", outline, switches, holes, diodes),
        "plate-choc": build_plate("choc", outline, switches, holes, diodes),
    }
    doc = App.newDocument("min34_v5")
    doc.addObject("Part::Feature", "pcb").Shape = pcb_solid(outline, board)
    for name, shape in parts.items():
        doc.addObject("Part::Feature", name.replace("-", "_")).Shape = shape
        export_stl(shape, f"{name}-right.stl")
        export_stl(mirrored(shape), f"{name}-left.stl")
    doc.recompute()
    doc.saveAs(os.path.join(HERE, "min34_v5.FCStd"))
    return parts


main()
