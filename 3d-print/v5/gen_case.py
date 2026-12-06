"""Build the min34 v5 screw-free case, MX/Choc plates and interlocking bezels from the KiCad board.

1. Export the board:  <KiCad python3.9> export_board.py ../../pcb/min34.kicad_pcb board.json
2. Build:             <FreeCAD freecadcmd> gen_case.py   (run from this folder)

Two-piece PLA-friendly enclosure (no screws or heat-set inserts):
- case: bottom tray with stepped M2 alignment pins (H1-H5) and perimeter latch pockets
- plate-mx / plate-choc: switch plates with perimeter flange and alignment pin pockets
- bezel-mx / bezel-choc: top frame clamping the plate flange and left PCB edge with 4 XY-flex PLA latches

Writes STLs for the right half, mirrored copies for the left half,
and min34_v5.FCStd with every part placed on the PCB for inspection.
"""
import json
import math
import os

import FreeCAD as App
import Mesh
import MeshPart
import Part

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else os.getcwd()
V = App.Vector

FLOOR = 2.5                 # same floor as the v4/v5 case
PCB_GAP = 6.8               # floor to PCB underside (battery + sockets)
PCB_T = 1.6
PCB_BOTTOM = FLOOR + PCB_GAP
PCB_TOP = PCB_BOTTOM + PCB_T

WALL_OUT = 7.1              # case & bezel outer perimeter = PCB edge + 7.1 mm
WALL_IN = 0.5               # PCB to inner wall
BEZEL_IN = 1.2              # bezel inner opening = PCB edge + 1.2 mm (clears rotated thumb keycap)
PLATE_FLANGE = 2.5          # plate outer flange = PCB edge + 2.5 mm (1.3 mm overlap under bezel)
SHELF_Z = PCB_TOP - 0.1     # perimeter shelf just under PCB_TOP (avoids over-constraint)
CASE_WALL_TOP = PCB_TOP + 0.8   # 11.7 mm: mating deck where the bezel sits

SKIRT_IN = 2.95             # bezel skirt inner offset (0.45 mm clear of plate flange)
SKIRT_OUT = 4.90            # bezel skirt outer offset (0.20 mm clear of 5.10 pocket wall)
POCKET_IN = 2.75            # case skirt pocket inner offset
POCKET_OUT = 5.10           # case skirt pocket outer offset
SKIRT_BOTTOM = 6.8          # bottom of bezel skirt
POCKET_BOTTOM = 6.5         # floor of case skirt pocket (0.3 mm below skirt)

BOSS_R = 3.0                # PCB support shoulder up to PCB_BOTTOM
PIN_R = 0.92                # 1.84 mm alignment pin for 2.2 mm PCB holes
PIN_PCB_Z = PCB_TOP - 0.1   # H2 stops inside PCB (controller keep-out)
PIN_PLATE_Z = PCB_TOP + 1.2 # H1, H3, H4, H5 engage 1.2 mm into plate / plate posts
PIN_CLEAR_R = 1.15          # 2.3 mm blind alignment pocket in plate
PIN_CLEAR_Z = PCB_TOP + 1.5 # leaves solid top skin on Choc plate
POST_R = 2.5

# XY-flex PLA latch geometry (flexes in-plane along extrusion lines, zero overhangs > 45 deg).
LATCH_LEN = 14.0
BEAM_T = 1.15               # radial beam thickness (v = 3.75 .. 4.90)
SLOT_IN = 2.65              # radial flex slot behind beam (v = 2.65 .. 3.75)
TOOTH_OUT = 5.70            # 0.60 mm snap engagement past POCKET_OUT (5.10)
RECESS_OUT = 5.90           # 0.20 mm radial clearance behind tooth (1.20 mm outer wall)
TOOTH_U0 = 1.0              # tooth span in local u (near free tip at +LATCH_LEN/2)
TOOTH_U1 = 6.8
TOOTH_Z0 = 7.1              # 7.1..7.9 lead-in, 7.9..8.7 land, 8.7..9.5 retention ramp
TOOTH_Z1 = 7.9
TOOTH_Z2 = 8.7
TOOTH_Z3 = 9.5
BEZEL_LIP_T = 1.5           # top clamping bezel thickness over plate top
BEZEL_CLEAR = 0.15          # vertical clearance above plate top

# MX: plate top 5.0 mm above the PCB, 1.5 mm lip for the clips.
# Choc v1: plate top 2.2 mm above the PCB, 1.2 mm lip.
PLATES = {
    "mx": dict(top=5.0, bottom=2.0, cutout=14.0, lip=1.5),
    "choc": dict(top=2.2, bottom=0.0, cutout=13.8, lip=1.2),
}
RELIEF = 15.0               # pocket under the lip so the switch clips can catch

# Xiao, power switch and wire pads: no plate here (v4 "pocket_interface").
CONTROLLER = (81.4, 49.4, 114.5, 120.0)
# v4 case openings (KiCad x0, y0, x1, y1): USB + power switch on top, cable/trackball on left.
WALL_OPENINGS = [(94.21, 40.0, 112.91, 60.51), (75.0, 85.35, 91.13, 98.39)]
WALL_OPENING_FLOOR = PCB_BOTTOM - 1.5
# Left PCB edge hold-down tabs (away from U1 >= 91.52, J2 >= 92.2, and Opening 2).
LEFT_HOLD_Y = [(63.0, 84.0), (100.0, 113.0)]
LEFT_HOLD_X = (88.5, 91.0)

# Plugin 34 mm thumb trackball + 32 mm circular sensor PCB (2 x 2.06 mm holes, 26.45 mm apart).
TB_CENTER = (63.0, 130.0)       # KiCad (x, y): lower-inner thumb position on right half
TB_SENSOR_D = 32.0
TB_SENSOR_T = 1.6
TB_HOLE_SPAN = 26.45
TB_HOLE_PIN_R = 0.90            # 1.80 mm pin for 2.06 mm sensor PCB holes
TB_SENSOR_ROT = -10.0           # places mounting holes perpendicular to the wire exit
TB_BALL_D = 34.0
TB_BALL_R = TB_BALL_D / 2.0
TB_CUP_R = TB_BALL_R + 0.6      # 17.6 mm inner bowl radius
TB_BEARING_D = 3.0              # 3 x 3.0 mm ceramic bearing balls at 120 deg, 38 deg below equator
TB_BEARING_ELEV = 38.0
TB_SENSOR_TO_BALL = 8.0         # PCB top to ball bottom pole (lens + focal gap)
TB_BASE_FLOOR = 1.6
TB_PCB_SOLDER_GAP = 1.6         # under-PCB pocket depth for DIP pins / wire solder joints
TB_PCB_Z0 = TB_BASE_FLOOR + TB_PCB_SOLDER_GAP
TB_PCB_Z1 = TB_PCB_Z0 + TB_SENSOR_T
TB_BALL_Z = TB_PCB_Z1 + TB_SENSOR_TO_BALL + TB_BALL_R   # 29.8 mm ball center Z
TB_LENS_R = 11.0                # 22 mm center lens bore in cup floor
TB_COLLAR_Z = 10.0              # height of trackball-base outer collar & cup spigot engagement
TB_RAIL_Y0 = 100.5              # dovetail rail on case left wall (below Opening 2)
TB_RAIL_Y1 = 111.5
TB_RAIL_DEPTH = 2.2
TB_RAIL_Z1 = 9.0                # top of male rail (under dock roof at 9.2..11.4, clear of bezel 11.7)
TB_RAIL_CLEAR = 0.15            # parallel normal clearance per dovetail flank
TB_DOCK_Z1 = 11.4               # top of dock block (below CASE_WALL_TOP = 11.7)
# Two identical dovetail rail mounts on case: inner-left wall and bottom thumb-cluster edge.
TB_RAIL_MOUNTS = [
    ((89.8 - WALL_OUT, (TB_RAIL_Y0 + TB_RAIL_Y1) / 2.0), 0.0),
    ((118.0, 155.0), 100.0),
]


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

    def corner(x, y):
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
    f = face.makeOffset2D(offset, join=2) if offset else face
    shape = f.extrude(V(0, 0, z1 - z0))
    shape.translate(V(0, 0, z0))
    return shape


def plate_holes(holes):
    """Alignment pin pockets in the plate: every hole outside the controller area."""
    x0, y0, x1, y1 = CONTROLLER
    return {r: p for r, p in holes.items() if not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1)}


def latch_frames(outline):
    """Return 4 (origin_cad, angle_deg) frames along straight edges: top, right, thumb, upper-left."""
    specs = [
        ((99.8, 52.1), (177.209918, 52.1), (145.0, 52.1)),
        ((213.0, 69.977366), (213.0, 118.419956), (213.0, 94.0)),
        ((107.172438, 143.527456), (91.532809, 120.546229), (99.352623, 132.036842)),
        ((89.8, 114.92008), (89.8, 62.1), (89.8, 73.7)),
    ]
    frames = []
    for a, b, mid in specs:
        pa, pb, pm = kicad_to_cad(*a), kicad_to_cad(*b), kicad_to_cad(*mid)
        t = (pb - pa).normalize()
        n = V(-t.y, t.x, 0)
        if outline.isInside(pm + n * 0.5, 1e-4, True):
            t = -t
            n = V(-t.y, t.x, 0)
        angle = math.degrees(math.atan2(t.y, t.x))
        frames.append((pm, angle))
    return frames


def place_local(shape, origin, angle):
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(0, 0, 1), angle)
    s.translate(origin)
    return s


def prism_uvz(u0, u1, profile_vz):
    """Extrude a closed (v, z) polygon along local u from u0 to u1."""
    pts = [V(u0, v, z) for v, z in profile_vz] + [V(u0, profile_vz[0][0], profile_vz[0][1])]
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(V(u1 - u0, 0, 0))


def box_uvz(u0, u1, v0, v1, z0, z1):
    return Part.makeBox(u1 - u0, v1 - v0, z1 - z0, V(u0, v0, z0))


def build_case(outline, holes, frames):
    case = slab(outline, WALL_OUT, 0, CASE_WALL_TOP)
    case = case.cut(slab(outline, WALL_IN, FLOOR, CASE_WALL_TOP + 1))
    # Step down shelf for plate flange (d = 0.5 .. 2.45) and skirt pocket (d = 2.45 .. 4.80).
    case = case.cut(slab(outline, POCKET_IN, SHELF_Z, CASE_WALL_TOP + 1))
    case = case.cut(
        slab(outline, POCKET_OUT, POCKET_BOTTOM, CASE_WALL_TOP + 1).cut(
            slab(outline, POCKET_IN, POCKET_BOTTOM - 1, CASE_WALL_TOP + 2)
        )
    )
    for opening in WALL_OPENINGS:
        case = case.cut(box_xy(*opening, WALL_OPENING_FLOOR, CASE_WALL_TOP + 1))

    # Stepped alignment bosses (H1-H5).
    p_holes = plate_holes(holes)
    for x, y in holes.values():
        case = case.fuse(cylinder(x, y, BOSS_R, FLOOR - 0.01, PCB_BOTTOM))
    for ref, (x, y) in holes.items():
        pin_top = PIN_PLATE_Z if ref in p_holes else PIN_PCB_Z
        case = case.fuse(cylinder(x, y, PIN_R, PCB_BOTTOM - 0.05, pin_top))

    # Latch catch pockets with 45-degree roofs + 45-degree top entry lead-in chamfer.
    recess = prism_uvz(
        TOOTH_U0 - 0.5,
        TOOTH_U1 + 0.5,
        [
            (POCKET_OUT - 0.1, POCKET_BOTTOM - 0.05),
            (RECESS_OUT, POCKET_BOTTOM - 0.05),
            (RECESS_OUT, TOOTH_Z2),
            (POCKET_OUT - 0.1, TOOTH_Z3),
        ],
    )
    leadin = prism_uvz(
        TOOTH_U0 - 0.5,
        TOOTH_U1 + 0.5,
        [
            (POCKET_OUT - 0.1, CASE_WALL_TOP - 0.4),
            (POCKET_OUT + 0.4, CASE_WALL_TOP + 0.1),
            (POCKET_OUT - 0.1, CASE_WALL_TOP + 0.1),
        ],
    )
    for origin, angle in frames:
        case = case.cut(place_local(recess, origin, angle))
        case = case.cut(place_local(leadin, origin, angle))

    # Male vertical dovetail rails on case (left wall + bottom thumb-cluster edge) for the plugin trackball.
    # 45-degree chamfer from z = 0..TB_RAIL_DEPTH so it prints without supports,
    # plus a 45-degree catch pocket on the front face for the dock XY-flex latch.
    rail_hw_tip = (TB_RAIL_Y1 - TB_RAIL_Y0) / 2.0
    rail_hw_base = rail_hw_tip - 1.4
    rail_front_x = -TB_RAIL_DEPTH
    rail_embed_x = 1.8
    rail_pts = [
        V(rail_embed_x, -rail_hw_base, 0),
        V(0.0, -rail_hw_base, 0),
        V(rail_front_x, -rail_hw_tip, 0),
        V(rail_front_x, rail_hw_tip, 0),
        V(0.0, rail_hw_base, 0),
        V(rail_embed_x, rail_hw_base, 0),
        V(rail_embed_x, -rail_hw_base, 0),
    ]
    def xz_prism(y0, y1, pts_xz):
        pts = [V(x, y0, z) for x, z in pts_xz] + [V(pts_xz[0][0], y0, pts_xz[0][1])]
        return Part.Face(Part.makePolygon(pts)).extrude(V(0, y1 - y0, 0))

    rail_bot_chamfer = xz_prism(
        -rail_hw_tip - 0.5,
        rail_hw_tip + 0.5,
        [
            (0.0, -0.1),
            (rail_front_x - 0.1, -0.1),
            (rail_front_x - 0.1, TB_RAIL_DEPTH + 0.1),
        ],
    )
    rail_solid = Part.Face(Part.makePolygon(rail_pts)).extrude(V(0, 0, TB_RAIL_Z1)).cut(rail_bot_chamfer)

    rail_top_chamfer = xz_prism(
        -rail_hw_tip - 0.5,
        rail_hw_tip + 0.5,
        [
            (rail_front_x - 0.1, TB_RAIL_Z1 - 0.5),
            (rail_front_x + 0.5, TB_RAIL_Z1 + 0.1),
            (rail_front_x - 0.1, TB_RAIL_Z1 + 0.1),
        ],
    )
    rail_catch = xz_prism(
        -2.5,
        2.5,
        [
            (rail_front_x - 0.1, 3.8),
            (rail_front_x + 0.7, 4.6),
            (rail_front_x + 0.7, 5.4),
            (rail_front_x - 0.1, 6.2),
        ],
    )
    for (mx, my), rot in TB_RAIL_MOUNTS:
        origin = kicad_to_cad(mx, my)
        case = case.fuse(place_local(rail_solid, origin, rot))
        case = case.cut(place_local(rail_top_chamfer, origin, rot))
        case = case.cut(place_local(rail_catch, origin, rot))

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
    plate = slab(outline, PLATE_FLANGE, z0, z1).cut(box_xy(*CONTROLLER, z0 - 1, z1 + 1))
    for s in switches:
        plate = plate.cut(square(s["x"], s["y"], s["rot"], p["cutout"], z0 - 1, z1 + 1))
        plate = plate.cut(square(s["x"], s["y"], s["rot"], RELIEF, z0 - 1, z1 - p["lip"]))
    if kind == "choc":
        for d in diodes:
            plate = plate.cut(diode_pocket(d, z0 - 1, z0 + 1.6))
    screws = plate_holes(holes)
    for x, y in screws.values():
        if p["bottom"] > 0:
            plate = plate.fuse(cylinder(x, y, POST_R, PCB_TOP, z0 + 0.01))
    for x, y in screws.values():
        plate = plate.cut(cylinder(x, y, PIN_CLEAR_R, PCB_TOP - 0.1, PIN_CLEAR_Z))
    return plate.removeSplitter()


def build_bezel(kind, outline, frames):
    p = PLATES[kind]
    plate_top = PCB_TOP + p["top"]
    lip_bottom = plate_top + BEZEL_CLEAR
    bezel_top = lip_bottom + BEZEL_LIP_T

    # Top clamping frame (d = BEZEL_IN .. WALL_OUT above lip_bottom, outer ring down to CASE_WALL_TOP).
    top_frame = slab(outline, WALL_OUT, lip_bottom, bezel_top).cut(
        slab(outline, BEZEL_IN, lip_bottom - 1, bezel_top + 1)
    )
    outer_ring = slab(outline, WALL_OUT, CASE_WALL_TOP, lip_bottom + 0.01).cut(
        slab(outline, SKIRT_IN, CASE_WALL_TOP - 1, lip_bottom + 1)
    )
    skirt = slab(outline, SKIRT_OUT, SKIRT_BOTTOM, CASE_WALL_TOP + 0.01).cut(
        slab(outline, SKIRT_IN, SKIRT_BOTTOM - 1, CASE_WALL_TOP + 1)
    )
    bezel = top_frame.fuse(outer_ring).fuse(skirt)

    # Hold the left PCB edge (controller side) down onto the case bosses.
    for y0, y1 in LEFT_HOLD_Y:
        bezel = bezel.fuse(box_xy(LEFT_HOLD_X[0], y0, LEFT_HOLD_X[1], y1, PCB_TOP + 0.1, bezel_top))

    # Openings: USB + power switch open all the way through; left wire port bridged across top.
    bezel = bezel.cut(box_xy(*WALL_OPENINGS[0], SKIRT_BOTTOM - 1, bezel_top + 1))
    bezel = bezel.cut(box_xy(*WALL_OPENINGS[1], SKIRT_BOTTOM - 1, lip_bottom))

    # 4 XY-flex cantilever latches (slot goes straight through vertically: zero overhangs).
    beam_in = SKIRT_OUT - BEAM_T
    slot = box_uvz(-LATCH_LEN / 2, LATCH_LEN / 2 + 0.5, SLOT_IN, beam_in, SKIRT_BOTTOM - 1, bezel_top + 1)
    tip_notch = box_uvz(LATCH_LEN / 2 - 2.0, LATCH_LEN / 2 + 0.5, SLOT_IN - 0.25, beam_in, lip_bottom - 0.5, bezel_top + 1)
    tooth = prism_uvz(
        TOOTH_U0,
        TOOTH_U1,
        [
            (SKIRT_OUT - 0.05, TOOTH_Z0),
            (TOOTH_OUT, TOOTH_Z1),
            (TOOTH_OUT, TOOTH_Z2),
            (SKIRT_OUT - 0.05, TOOTH_Z3),
        ],
    )
    for origin, angle in frames:
        bezel = bezel.cut(place_local(slot, origin, angle))
        bezel = bezel.cut(place_local(tip_notch, origin, angle))
        bezel = bezel.fuse(place_local(tooth, origin, angle))

    return bezel.removeSplitter()


def arc_ring(center, r_in, r_out, z0, z1, a0, span):
    s = Part.makeCylinder(r_out, z1 - z0, center + V(0, 0, z0), V(0, 0, 1), span)
    if r_in > 0:
        s = s.cut(Part.makeCylinder(r_in, z1 - z0 + 0.2, center + V(0, 0, z0 - 0.1), V(0, 0, 1), span))
    s.rotate(center, V(0, 0, 1), a0)
    return s


def arc_cone_ring(center, r_in0, r_in1, r_out, z0, z1, a0, span):
    s = Part.makeCylinder(r_out, z1 - z0, center + V(0, 0, z0), V(0, 0, 1), span)
    inner = Part.makeCone(r_in0, r_in1, z1 - z0, center + V(0, 0, z0), V(0, 0, 1), span)
    s = s.cut(inner)
    s.rotate(center, V(0, 0, 1), a0)
    return s


def tb_latch_angles():
    return (135.0, -45.0)


def capsule_segment(a, b, half_w, z0, z1):
    """Extrude a rounded-end stadium strip from 2D point a to b with width 2*half_w."""
    d = V(b.x - a.x, b.y - a.y, 0)
    perp = V(-d.y, d.x, 0).normalize() * half_w
    pts = [a + perp, b + perp, b - perp, a - perp, a + perp]
    box = Part.Face(Part.makePolygon(pts)).extrude(V(0, 0, z1 - z0))
    box.translate(V(0, 0, z0))
    ca = Part.makeCylinder(half_w, z1 - z0, V(a.x, a.y, z0))
    cb = Part.makeCylinder(half_w, z1 - z0, V(b.x, b.y, z0))
    return box.fuse(ca).fuse(cb)


def build_trackball_base():
    cx, cy = TB_CENTER
    center = kicad_to_cad(cx, cy)
    case_wall_x = 89.8 - WALL_OUT
    rail_cy = (TB_RAIL_Y0 + TB_RAIL_Y1) / 2.0
    rail_hw_tip = (TB_RAIL_Y1 - TB_RAIL_Y0) / 2.0
    rail_hw_base = rail_hw_tip - 1.4
    slope = (rail_hw_tip - rail_hw_base) / TB_RAIL_DEPTH
    hw_clear = TB_RAIL_CLEAR * math.hypot(1.0, slope)
    rail_front_x = case_wall_x - TB_RAIL_DEPTH
    slot_front_x = rail_front_x - 0.20

    # Pedestal collar holding the 32 mm sensor PCB and trackball cup.
    outer_r = 21.4
    collar = Part.makeCylinder(outer_r, TB_COLLAR_Z, center)

    # Dovetail dock block with Y-cantilever snap latch + top stop bridge over the case rail.
    beam_t = 1.25
    slot_gap = 1.10
    dock_x1 = case_wall_x - 0.30
    dock_x0 = slot_front_x - beam_t - slot_gap - 2.4
    dock_y0 = TB_RAIL_Y0 - 3.3
    dock_y1 = TB_RAIL_Y1 + 2.7
    dock = Part.makeBox(dock_x1 - dock_x0, dock_y1 - dock_y0, TB_DOCK_Z1, V(dock_x0, -dock_y1, 0))

    # Wire trough housing routing cleanly around the upper side of dock to Opening 2 (y = 85.35..98.39).
    p0 = center
    p1 = center + V(math.cos(math.radians(83.0)) * 21.4, math.sin(math.radians(83.0)) * 21.4, 0)
    p2 = V(69.5, -92.0, 0)
    p3 = V(82.4, -92.0, 0)

    # Bridge arm connecting circular pedestal (inside +25..+88 deg), wire trough, and dovetail dock solidly.
    arm_pts = [
        center + V(math.cos(math.radians(88.0)) * 18.5, math.sin(math.radians(88.0)) * 18.5, 0),
        center + V(math.cos(math.radians(25.0)) * 18.5, math.sin(math.radians(25.0)) * 18.5, 0),
        V(dock_x1, -dock_y1, 0),
        V(dock_x1, -dock_y0, 0),
        V(p2.x, p2.y, 0),
    ]
    arm_face = Part.Face(Part.makePolygon(arm_pts + [arm_pts[0]]))
    arm = arm_face.extrude(V(0, 0, TB_COLLAR_Z))

    trough_body = capsule_segment(p1, p2, 5.2, 0, TB_COLLAR_Z).fuse(capsule_segment(p2, p3, 5.2, 0, TB_COLLAR_Z))
    # Trim wire trough cleanly 0.3 mm short of case_wall_x so it never overlaps the case wall.
    trough_body = trough_body.cut(Part.makeBox(10.0, 20.0, TB_COLLAR_Z + 2.0, V(dock_x1, -105.0, -0.5)))

    base = collar.fuse(dock).fuse(arm).fuse(trough_body)

    # Cut internal pockets AFTER fusing arm/dock/trough so bores and cup flare stay 100% clear.
    cup_bore = Part.makeCylinder(18.0, TB_COLLAR_Z + 2.0, center + V(0, 0, TB_PCB_Z1 + 0.10))
    pcb_pocket = Part.makeCylinder(TB_SENSOR_D / 2.0 + 0.25, TB_COLLAR_Z + 2.0, center + V(0, 0, TB_PCB_Z0))
    solder_pocket = Part.makeCylinder(12.2, TB_PCB_Z0 + 0.5, center + V(0, 0, TB_BASE_FLOOR))
    cup_flare_clear = Part.makeCylinder(20.9, TB_DOCK_Z1 + 2.0, center + V(0, 0, TB_COLLAR_Z))
    base = base.cut(cup_bore).cut(pcb_pocket).cut(solder_pocket).cut(cup_flare_clear)

    # Female dovetail slot (parallel 0.15 mm flank clearance; closed top bridge roof at z = 9.25..11.4).
    def slot_hw(x):
        return rail_hw_base + hw_clear + (case_wall_x - x) * slope

    slot_x_out = case_wall_x + 0.5
    slot_pts = [
        V(slot_x_out, -rail_cy - slot_hw(slot_x_out), -0.5),
        V(slot_front_x, -rail_cy - slot_hw(slot_front_x), -0.5),
        V(slot_front_x, -rail_cy + slot_hw(slot_front_x), -0.5),
        V(slot_x_out, -rail_cy + slot_hw(slot_x_out), -0.5),
        V(slot_x_out, -rail_cy - slot_hw(slot_x_out), -0.5),
    ]
    slot = Part.Face(Part.makePolygon(slot_pts)).extrude(V(0, 0, TB_RAIL_Z1 + 0.75))
    base = base.cut(slot)

    # XY-flex cantilever latch on dock: flex slot, free-tip release cut, roof clearance, release tab, and snap tooth.
    beam_back_x = slot_front_x - beam_t
    slot_back_x = beam_back_x - slot_gap
    flex_slot = Part.makeBox(slot_gap, 13.5, TB_DOCK_Z1 + 1.5, V(slot_back_x, -113.0, -0.5))
    tip_cut = Part.makeBox(slot_front_x + 0.35 - slot_back_x, 1.5, TB_DOCK_Z1 + 1.5, V(slot_back_x, -101.0, -0.5))
    roof_gap = Part.makeBox(0.55, 13.5, TB_DOCK_Z1 - TB_RAIL_Z1 + 0.5, V(slot_front_x - 0.10, -113.0, TB_RAIL_Z1 + 0.25))
    base = base.cut(flex_slot).cut(tip_cut).cut(roof_gap)

    release_tab = Part.makeBox(beam_t - 0.10, 2.5, 1.5, V(beam_back_x, -103.5, TB_DOCK_Z1 - 0.1))
    tooth_pts = [
        V(slot_front_x - 0.05, -108.2, 3.90),
        V(slot_front_x + 0.70, -108.2, 4.65),
        V(slot_front_x + 0.70, -108.2, 5.35),
        V(slot_front_x - 0.05, -108.2, 6.10),
        V(slot_front_x - 0.05, -108.2, 3.90),
    ]
    tooth = Part.Face(Part.makePolygon(tooth_pts)).extrude(V(0, 4.4, 0))
    base = base.fuse(release_tab).fuse(tooth)

    # Open-top 6 mm wire channel along p0 -> p1 -> p2 -> p3, ramping up to Opening 2 floor (z = 7.9 mm).
    ch_01 = capsule_segment(p0, p1, 3.0, TB_BASE_FLOOR, TB_COLLAR_Z + 3.0)
    ch_12 = capsule_segment(p1, p2, 3.0, TB_BASE_FLOOR, TB_COLLAR_Z + 3.0)
    ramp_len = (p3 - p2).Length
    ch_23_pts = [
        V(p2.x, p2.y, 1.6),
        V(p3.x + 1.5, p3.y, 7.9),
        V(p3.x + 1.5, p3.y, TB_COLLAR_Z + 3.0),
        V(p2.x, p2.y, TB_COLLAR_Z + 3.0),
        V(p2.x, p2.y, 1.6),
    ]
    # Extrude perpendicular to p2->p3
    d23 = (p3 - p2).normalize()
    n23 = V(-d23.y, d23.x, 0)
    ch_23 = Part.Face(Part.makePolygon([p - n23 * 3.0 for p in ch_23_pts])).extrude(n23 * 6.0)
    ch_p2 = Part.makeCylinder(3.0, TB_COLLAR_Z + 3.0 - 1.6, V(p2.x, p2.y, 1.6))
    base = base.cut(ch_01).cut(ch_12).cut(ch_23).cut(ch_p2)

    # Two alignment pins for the 2.06 mm sensor PCB mounting holes (26.45 mm apart), with 45-deg lead-in tip.
    for sign in (-1, 1):
        rad = math.radians(TB_SENSOR_ROT)
        px = center.x + sign * (TB_HOLE_SPAN / 2.0) * math.cos(rad)
        py = center.y + sign * (TB_HOLE_SPAN / 2.0) * math.sin(rad)
        pin = Part.makeCylinder(TB_HOLE_PIN_R, TB_SENSOR_T + 0.50, V(px, py, TB_PCB_Z0 - 0.05))
        tip = Part.makeCone(TB_HOLE_PIN_R, TB_HOLE_PIN_R - 0.35, 0.35, V(px, py, TB_PCB_Z1 + 0.45))
        base = base.fuse(pin).fuse(tip)

    # Two opposite arc-concentric XY-flex cantilever latches locking trackball-cup down onto trackball-base.
    for a0 in tb_latch_angles():
        # Outer radial flex slot, inner floor separation cut, and free-tip release cut.
        base = base.cut(arc_ring(center, 19.20, 20.30, -0.5, TB_COLLAR_Z + 1.0, a0 - 18.0, 42.0))
        base = base.cut(arc_ring(center, 16.50, 18.05, -0.5, TB_PCB_Z1 + 0.10, a0 - 18.0, 42.0))
        base = base.cut(arc_ring(center, 16.50, 21.60, -0.5, TB_COLLAR_Z + 1.0, a0 + 18.0, 6.0))
        t_bot = arc_cone_ring(center, 18.05, 17.35, 18.15, 6.20, 6.90, a0 + 2.0, 14.0)
        t_mid = arc_ring(center, 17.35, 18.15, 6.90, 7.60, a0 + 2.0, 14.0)
        t_top = arc_cone_ring(center, 17.35, 18.05, 18.15, 7.60, 8.30, a0 + 2.0, 14.0)
        base = base.fuse(t_bot).fuse(t_mid).fuse(t_top)

    return base.removeSplitter()


def build_trackball_cup():
    cx, cy = TB_CENTER
    center = kicad_to_cad(cx, cy)
    spigot_z0 = TB_PCB_Z1 + 0.10     # clamps 32 mm sensor PCB down at z = 3.2 mm
    rim_z = TB_BALL_Z + 3.4          # 33.2 mm: retains 34 mm ball cleanly with thumb access
    cone_z1 = TB_BALL_Z - TB_CUP_R * math.cos(math.radians(45.0))   # 45-degree sphere tangent
    cone_r1 = TB_CUP_R * math.sin(math.radians(45.0))

    # Lower spigot (fits inside base 18.0 mm bore, 45-deg bottom lead-in) + flared body up to rim_z.
    spigot_lead = Part.makeCone(17.30, 17.80, 0.5, center + V(0, 0, spigot_z0))
    spigot = Part.makeCylinder(17.80, TB_COLLAR_Z - spigot_z0, center + V(0, 0, spigot_z0 + 0.5))
    flare = Part.makeCone(17.80, 20.40, 3.0, center + V(0, 0, TB_COLLAR_Z))
    upper = Part.makeCylinder(20.40, rim_z - (TB_COLLAR_Z + 3.0), center + V(0, 0, TB_COLLAR_Z + 3.0))
    cup = spigot_lead.fuse(spigot).fuse(flare).fuse(upper)

    # Spherical bowl up to TB_BALL_Z + 2.0, tapering inward to 16.85 mm at rim_z so the 34 mm ball is retained.
    r_split = math.sqrt(TB_CUP_R ** 2 - 2.0 ** 2)
    sphere = Part.makeSphere(TB_CUP_R, center + V(0, 0, TB_BALL_Z)).cut(
        Part.makeCylinder(TB_CUP_R + 1.0, TB_CUP_R, center + V(0, 0, TB_BALL_Z + 2.0))
    )
    rim_cone = Part.makeCone(r_split, 16.85, rim_z - (TB_BALL_Z + 2.0) + 0.5, center + V(0, 0, TB_BALL_Z + 2.0))
    cup = cup.cut(sphere).cut(rim_cone)

    # Central 22 mm lens clearance bore + steep cone into the spherical bowl (zero overhangs > 45 deg).
    lens_bore = Part.makeCylinder(TB_LENS_R, cone_z1 - spigot_z0 + 1.0, center + V(0, 0, spigot_z0 - 0.5))
    cone_cut = Part.makeCone(TB_LENS_R, cone_r1, cone_z1 - (TB_COLLAR_Z + 1.5), center + V(0, 0, TB_COLLAR_Z + 1.5))
    cup = cup.cut(lens_bore).cut(cone_cut)

    # 3 x 3.0 mm ceramic bearing pockets at 120 deg azimuths, 38 deg below equator.
    # Pocket reaches b_center + 1.60*dir_v (> 1.50 mm bearing radius) so the bearing seats accurately at b_center.
    b_r = TB_BEARING_D / 2.0 + 0.02     # 1.52 mm radius (3.04 mm bore for snug press-fit in PLA)
    elev = math.radians(TB_BEARING_ELEV)
    for k in range(3):
        az = math.radians(k * 120.0 + 30.0)
        dir_v = V(math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), -math.sin(elev))
        b_center = center + V(0, 0, TB_BALL_Z) + dir_v * (TB_BALL_R + TB_BEARING_D / 2.0)
        pocket = Part.makeCylinder(b_r, TB_BEARING_D + 2.5, b_center + dir_v * 1.60, -dir_v)
        cup = cup.cut(pocket)

    # Blind alignment-pin clearance pockets in the spigot bottom (45-deg conical roof).
    for sign in (-1, 1):
        rad = math.radians(TB_SENSOR_ROT)
        px = center.x + sign * (TB_HOLE_SPAN / 2.0) * math.cos(rad)
        py = center.y + sign * (TB_HOLE_SPAN / 2.0) * math.sin(rad)
        cup = cup.cut(Part.makeCylinder(1.35, 1.10, V(px, py, spigot_z0 - 0.1)))
        cup = cup.cut(Part.makeCone(1.35, 0.10, 1.25, V(px, py, spigot_z0 + 1.00)))

    # Thumb-side ball removal scoop (front-left) breaking the rim hoop for easy snap-in/out.
    scoop_dir = math.radians(-135.0)
    scoop_pt = center + V(math.cos(scoop_dir) * 20.0, math.sin(scoop_dir) * 20.0, rim_z + 0.5)
    cup = cup.cut(Part.makeSphere(6.5, scoop_pt))

    # Wire exit notch under spigot aligned with trackball-base channel (83 deg), 45-deg roof peak.
    w_dir = V(math.cos(math.radians(83.0)), math.sin(math.radians(83.0)), 0)
    w_perp = V(-w_dir.y, w_dir.x, 0)
    w_prof = [
        w_perp * 3.0 + V(0, 0, spigot_z0 - 0.5),
        -w_perp * 3.0 + V(0, 0, spigot_z0 - 0.5),
        -w_perp * 3.0 + V(0, 0, spigot_z0 + 2.0),
        V(0, 0, spigot_z0 + 5.0),
        w_perp * 3.0 + V(0, 0, spigot_z0 + 2.0),
        w_perp * 3.0 + V(0, 0, spigot_z0 - 0.5),
    ]
    wire_notch = Part.Face(Part.makePolygon([p + center + w_dir * 10.5 for p in w_prof])).extrude(w_dir * 10.0)
    cup = cup.cut(wire_notch)

    # Arc-concentric snap grooves on spigot matching the 2 trackball-base XY-flex latches.
    for a0 in tb_latch_angles():
        g_bot = arc_cone_ring(center, 17.85, 17.15, 17.95, 6.05, 6.75, a0 - 1.0, 20.0)
        g_mid = arc_ring(center, 17.15, 17.95, 6.75, 7.75, a0 - 1.0, 20.0)
        g_top = arc_cone_ring(center, 17.15, 17.85, 17.95, 7.75, 8.45, a0 - 1.0, 20.0)
        cup = cup.cut(g_bot).cut(g_mid).cut(g_top)

    return cup.removeSplitter()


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
    frames = latch_frames(outline)
    parts = {
        "case": build_case(outline, holes, frames),
        "plate-mx": build_plate("mx", outline, switches, holes, diodes),
        "plate-choc": build_plate("choc", outline, switches, holes, diodes),
        "bezel-mx": build_bezel("mx", outline, frames),
        "bezel-choc": build_bezel("choc", outline, frames),
        "trackball-base": build_trackball_base(),
        "trackball-cup": build_trackball_cup(),
    }
    doc = App.newDocument("min34_v5")
    doc.addObject("Part::Feature", "pcb").Shape = pcb_solid(outline, board)
    # Reference 32 mm sensor PCB + 34 mm ball for inspection in FreeCAD.
    tb_c = kicad_to_cad(*TB_CENTER)
    sensor_pcb = Part.makeCylinder(TB_SENSOR_D / 2.0, TB_SENSOR_T, tb_c + V(0, 0, TB_PCB_Z0))
    for sign in (-1, 1):
        rad = math.radians(TB_SENSOR_ROT)
        sensor_pcb = sensor_pcb.cut(Part.makeCylinder(
            2.06 / 2.0, TB_SENSOR_T + 1.0,
            tb_c + V(sign * (TB_HOLE_SPAN / 2.0) * math.cos(rad), sign * (TB_HOLE_SPAN / 2.0) * math.sin(rad), TB_PCB_Z0 - 0.5)
        ))
    doc.addObject("Part::Feature", "tb_sensor_pcb").Shape = sensor_pcb
    doc.addObject("Part::Feature", "tb_ball_34mm").Shape = Part.makeSphere(TB_BALL_R, tb_c + V(0, 0, TB_BALL_Z))
    for name, shape in parts.items():
        doc.addObject("Part::Feature", name.replace("-", "_")).Shape = shape
        export_stl(shape, f"{name}-right.stl")
        export_stl(mirrored(shape), f"{name}-left.stl")
    doc.recompute()
    doc.saveAs(os.path.join(HERE, "min34_v5.FCStd"))
    return parts


main()
