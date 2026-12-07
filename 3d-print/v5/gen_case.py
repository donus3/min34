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

# XY-flex PLA bezel latch geometry (true free-tip cantilever separated from outer bezel rim, zero overhangs > 45 deg).
LATCH_LEN = 14.0
BEAM_T = 1.10               # radial beam thickness (v = 3.80 .. 4.90)
SLOT_IN = 2.65              # radial flex slot behind beam (v = 2.65 .. 3.80)
OUTER_SLOT_OUT = 5.80       # outer separation slot (v = 4.90 .. 5.80) leaving 1.30 mm outer bezel rim
TIP_GAP = 0.90              # free-tip end cut width at +LATCH_LEN/2
TOOTH_OUT = 5.50            # 0.40 mm snap engagement past POCKET_OUT (5.10) for easy tool-free disassembly
RECESS_OUT = 5.75           # 0.25 mm radial clearance behind tooth (1.35 mm outer case wall)
TOOTH_U0 = 1.5              # tooth span in local u (near free tip at +LATCH_LEN/2)
TOOTH_U1 = 6.8
TOOTH_Z0 = 7.1              # 7.1..7.7 45-deg lead-in, 7.7..8.4 land, 8.4..9.4 gentler ~31-deg retention ramp
TOOTH_Z1 = 7.7
TOOTH_Z2 = 8.4
TOOTH_Z3 = 9.4
BEZEL_LIP_T = 1.5           # top clamping bezel thickness over plate top
BEZEL_CLEAR = 0.15          # vertical clearance above plate top
PRY_NOTCH_W = 12.0          # fingernail pry notch width along outer bezel-case seam (z = CASE_WALL_TOP)
PRY_NOTCH_D = 1.2           # 45-deg inward bevel depth & height (zero overhang upside-down)

# MX: plate top 5.0 mm above the PCB, 1.5 mm lip for the clips.
# Choc v1: plate top 2.2 mm above the PCB, 1.2 mm lip.
PLATES = {
    "mx": dict(top=5.0, bottom=2.0, cutout=14.0, lip=1.5),
    "choc": dict(top=2.2, bottom=0.0, cutout=13.8, lip=1.2),
}
RELIEF = 15.0               # pocket under the lip so the switch clips can catch

# nRF52840 ProMicro (U1), TRRS (J1), power switch, battery JST (J3) and trackball header (J2): no plate here.
CONTROLLER = (81.4, 49.4, 116.0, 120.0)
# Case wall openings (KiCad x0, y0, x1, y1):
# 0: Top USB-C (clears reversible nrf52840-promicro F center 105.77 & B center 103.23)
# 1: Left TRRS MJ-4PP-9 (F center y=93.00 & B center y=94.75, open top through bezel with under-TRRS bridge)
# 2: Left power slide switch MSK_12C02 at (91.70, 103.80), actuator travel y=101.85..105.75, bridged by bezel
# 3: Left trackball wire exit right beside J2 (y=109.20), bridged by bezel on both MX & Choc
USB_OPENING = (95.5, 40.0, 113.5, 58.0)
TRRS_OPENING = (75.0, 87.5, 91.5, 99.6)
PWR_OPENING = (75.0, 100.8, 91.5, 106.8)
WIRE_OPENING = (75.0, 108.0, 91.5, 113.5)
WALL_OPENING_FLOOR = PCB_BOTTOM - 1.5
TRRS_BRIDGE_TOP = 9.0           # bezel under-TRRS bridge top (4.4 mm below TRRS centerline z=13.4)
PWR_OPENING_TOP = 12.8          # power switch slot top (5.0 mm tall, clears F/B MSK_12C02 & Choc bezel lip=13.25)
WIRE_OPENING_TOP = 12.8         # wire port top (5.0 mm tall, clears Choc bezel lip_bottom=13.25)
# Left PCB edge hold-down tabs (away from U1 >= 94.28, J1 y=89.9..97.8, SW_POWER y=99.6..108.0, J2 >= 97.20, & openings).
LEFT_HOLD_Y = [(63.0, 84.5), (113.8, 115.2)]
LEFT_HOLD_X = (88.5, 91.0)

# Plugin 34 mm trackball + 32 mm circular sensor PCB (2 x 2.06 mm holes, 26.45 mm apart).
# Trackball geometry is defined in mount-local (u, v, z) coordinates:
#   +u: tangent along case outer wall (right-handed with +v outward, +z up)
#   +v: outward normal away from case wall into the trackball
#   +z: upward from desk (z = 0)
TB_TOP_X = 155.0                # top mount center X (midpoint of index col SW2=145.6 & middle col SW3=164.6)
TB_TOP_BALL_V = 25.0            # ball center outward from north case wall v = 0 (clears dock & top-row keys)
TB_TOP_BALL_Z = 25.5            # ball center Z (mm; ball top 42.5 mm, low & ergonomic for index/middle fingers)
TB_TOP_OPEN_TILT = 30.0         # sculpted bowl opening tilt (deg from +Z toward fingers -v; clears 22 mm lens bore)
TB_TOP_BOWL_R_OUT = 19.6        # outer spherical shell radius (17.6 inner + 2.0 mm wall)
TB_TOP_BASE_Z = 6.0             # solid desk-seated baseplate thickness connecting dock to rear vertical sensor tower
TB_TOP_CUP_Z0 = 6.1             # flat print-bed bottom of top cup (seated 0.1 mm above baseplate; zero overhangs)
TB_TOP_TOWER_Z1 = 43.5          # top of vertical rear sensor tower (clears 32 mm PCB z <= 41.5)
TB_TOP_TOWER_HW = 23.0          # half-width of rear sensor tower along u (46 mm total)
TB_TOP_TOWER_BACK = 8.0         # tower depth along +v behind sensor front face (1.5 mm rear wall behind wire tunnel)
TB_TOP_LATCH_Z = 28.0           # tower XY-flex snap-latch tooth center Z (well above floor for smooth flex)

# Inner-side trackball (upper-left wall mount, ball hovering over controller column beside SW6/SW11, above TRRS & SW_POWER).
TB_SIDE_Y = 74.5                # upper-left dual-rail mount center Y (KiCad mm; solid wall 62.1..87.5 above TRRS)
TB_SIDE_BALL_X = 96.0           # ball center X (KiCad/CAD mm; hugs SW6/SW11 keycaps at x=117.48)
TB_SIDE_BALL_Y = 98.5           # ball center Y (KiCad mm; straddles SW6=88.6 & SW11=107.7, clears SW16 thumb)
TB_SIDE_BALL_Z = 40.5           # ball center Z (mm; clears MX bezel, TRRS plug, SW_POWER, ProMicro U1 & J2)
TB_SIDE_YAW = 50.0              # sensor normal yaw (deg NW from -X toward +Y_cad)
TB_SIDE_OPEN_TILT = 30.0        # bowl opening tilt (deg from +Z toward SE thumb/index fingers; max overhang 41 deg)
TB_SIDE_BOWL_R_OUT = 19.6       # outer spherical shell radius (17.6 inner + 2.0 mm wall)
TB_SIDE_CUP_Z0 = 21.5           # flat print-bed bottom of side cup (clears TRRS plug, bezel-mx & J2)
TB_SIDE_TOWER_Z0 = 24.1         # bottom stop of vertical sensor housing & cup dovetail channels (clears 32 mm PCB z>=24.5)
TB_SIDE_TOWER_Z1 = 57.5         # top of vertical sensor housing (clears 32 mm PCB z<=56.5)
TB_SIDE_TOWER_HW = 23.0         # half-width of sensor housing along local t (46 mm total)
TB_SIDE_DOV_T = 19.0            # flanking vertical dovetail centers at t = +-19.0 mm (clear of 32 mm PCB r=16.0)
TB_SIDE_DOV_HW_BASE = 1.4       # dovetail root half-width (2.8 mm)
TB_SIDE_DOV_HW_TIP = 2.2        # dovetail tip half-width (4.4 mm)
TB_SIDE_DOV_DEPTH = 2.2         # dovetail depth along +n into sensor tower
TB_SIDE_DOV_CLEAR = 0.15        # parallel flank clearance on cup-to-tower vertical dovetails
TB_SENSOR_D = 32.0
TB_SENSOR_T = 1.6
TB_HOLE_SPAN = 26.45
TB_HOLE_PIN_R = 0.90            # 1.80 mm pin for 2.06 mm sensor PCB holes
TB_BALL_D = 34.0
TB_BALL_R = TB_BALL_D / 2.0
TB_CUP_R = TB_BALL_R + 0.6      # 17.6 mm inner bowl radius
TB_BEARING_D = 3.0              # 3 x 3.0 mm ceramic bearing balls at 120 deg, 38 deg below equator
TB_BEARING_ELEV = 38.0
TB_SENSOR_TO_BALL = 8.0         # PCB top to ball pole (lens + focal gap)
TB_PCB_SOLDER_GAP = 1.6         # behind-PCB pocket depth for DIP pins / wire solder joints
TB_LENS_R = 11.0                # 22 mm center lens bore in cup
TB_TOP_SENS_V = TB_TOP_BALL_V + TB_BALL_R + TB_SENSOR_TO_BALL  # 50.0 mm: top rear sensor PCB front face plane

# Dual-rail (2-connector) vertical dovetail joint on case wall + symmetric dual XY-flex latches on dock.
TB_RAIL_OFFSET = 8.5            # two rails at u = -8.5 and u = +8.5 (17.0 mm center-to-center)
TB_RAIL_HW_TIP = 4.0            # 8.0 mm rail tip width (total outer tip span 25.0 mm <= 27.8 mm slanted wall)
TB_RAIL_HW_BASE = 2.8           # 5.6 mm rail root width (1.2 mm undercut per flank)
TB_RAIL_DEPTH = 2.2             # protrusion outward along +v
TB_RAIL_EMBED = 1.0             # embed depth into case outer wall (clears Latch #3 recess at 1.2 mm depth)
TB_RAIL_Z1 = 9.4                # top of male rails (under dock roof at 9.65..11.4, clear of bezel 11.7)
TB_RAIL_CLEAR = 0.15            # parallel normal clearance per dovetail flank
TB_DOCK_V0 = 0.35               # dock back face clearance from datum plane v = 0
TB_DOCK_HALF_U = 16.0           # dock half-width (32.0 mm total)
TB_DOCK_Z1 = 11.4               # top of dock block (below CASE_WALL_TOP = 11.7)
TB_DOCK_V1 = 7.1                # rear face of dock block (leaves 1.40 mm rear wall behind flex slot)
TB_LATCH_FRONT_GAP = 0.85       # front clearance gap freeing beam from center dovetail jaw (v = 2.40 .. 3.25)
TB_LATCH_BEAM_T = 0.85          # radial cantilever beam thickness (v = 3.25 .. 4.10; ~3 N push force)
TB_LATCH_SLOT_GAP = 1.60        # radial flex slot behind beam (v = 4.10 .. 5.70; >2x required travel)
TB_LATCH_ROOT_U = 1.4           # center spine half-width (2.8 mm solid anchor)
TB_LATCH_TIP_U = 12.6           # free outer tip of each beam (11.2 mm true cantilever length)
TB_LATCH_TOOTH_U0 = 9.0         # snap tooth inner edge in |u| (near free tip for full deflection)
TB_LATCH_TOOTH_U1 = 11.2        # snap tooth outer edge in |u|
TB_LATCH_TOOTH_ENGAGE = 0.35    # tooth engagement past TB_RAIL_DEPTH (v = 1.85; backward-compatible with case)
TB_LATCH_TAB_H = 3.2            # ergonomic release paddle height above TB_DOCK_Z1
TB_LATCH_POCKET_U0 = 6.5        # matching rail catch pocket in |u|
TB_LATCH_POCKET_U1 = 11.5

# Vertical Z-cantilever snap latches on side & top sensor towers (zero overhangs, built-in rear over-travel stop).
TB_TOWER_BEAM_T = 1.65          # vertical cantilever thickness along +n (n = 2.40 .. 4.05)
TB_TOWER_SLOT_GAP = 2.00        # rear flex slot & over-travel stop (n = 4.05 .. 6.05; max stress < 14 MPa)
TB_TOWER_BEAM_U0 = 17.2         # vertical beam inner edge in |t| / |u| (3.6 mm wide, centered at 19.0)
TB_TOWER_BEAM_U1 = 20.8         # vertical beam outer edge in |t| / |u|
TB_TOWER_SIDE_GAP = 0.80        # flanking vertical clearance slots on both sides of beam
TB_TOWER_TOOTH_U0 = 17.6        # snap tooth inner edge
TB_TOWER_TOOTH_U1 = 20.4        # snap tooth outer edge
TB_TOWER_TOOTH_ENGAGE = 0.35    # tooth engagement past TB_SIDE_DOV_DEPTH (n = 1.85; compatible with existing cups)
TB_TOWER_TAB_H = 3.5            # comfortable finger release paddle height above tower top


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


def bezel_pry_frames(outline):
    """Return 2 (origin_cad, angle_deg) frames for outer fingernail pry notches: right & top straight walls."""
    specs = [
        ((213.0, 69.977366), (213.0, 118.419956), (213.0, 111.5)),
        ((99.8, 52.1), (177.209918, 52.1), (124.5, 52.1)),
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


def tb_mount_frames(outline):
    """Return [('side', origin, angle), ('top', origin, angle)] for the two dual-rail mounts.

    Local frame at each mount:
      +u (local X): tangent along case outer wall (right-handed with +v outward, +z up)
      +v (local Y): outward normal away from case wall into the trackball
    """
    # Mount 1 ('side'): upper-left straight wall (x = 89.8, y = 62.1..87.5), completely above TRRS & SW_POWER.
    p_s1 = kicad_to_cad(89.8, 114.92008)
    p_s2 = kicad_to_cad(89.8, 62.1)
    u1 = (p_s2 - p_s1).normalize()
    v1 = V(-u1.y, u1.x, 0)
    if outline.isInside(kicad_to_cad(89.8, TB_SIDE_Y) + v1 * 0.5, 1e-4, True):
        u1 = -u1
        v1 = V(-u1.y, u1.x, 0)
    o1 = kicad_to_cad(89.8, TB_SIDE_Y) + v1 * WALL_OUT
    a1 = math.degrees(math.atan2(u1.y, u1.x))

    # Mount 2 ('top'): straight top wall (y = 52.1), centered between index (SW2) and middle (SW3) columns.
    p_t1 = kicad_to_cad(99.8, 52.1)
    p_t2 = kicad_to_cad(177.209918, 52.1)
    u2 = (p_t2 - p_t1).normalize()
    v2 = V(-u2.y, u2.x, 0)
    if outline.isInside(kicad_to_cad(TB_TOP_X, 52.1) + v2 * 0.5, 1e-4, True):
        u2 = -u2
        v2 = V(-u2.y, u2.x, 0)
    o2 = kicad_to_cad(TB_TOP_X, 52.1) + v2 * WALL_OUT
    a2 = math.degrees(math.atan2(u2.y, u2.x))

    return [("side", o1, a1), ("top", o2, a2)]


def side_sensor_frame():
    """Return (ball_local, sens_origin_local, sens_angle_deg) in side-mount local (u, v, z) coords.

    Side-mount local frame has origin at (89.8 - WALL_OUT, -TB_SIDE_Y, 0), +u = +Y_cad (north), +v = -X_cad (west).
    Sensor-local frame (t, n, z) has:
      origin at sensor PCB front face (d = TB_BALL_R + TB_SENSOR_TO_BALL = 25.0 mm along NW s_dir from ball center, z=0)
      +n (local Y): along s_dir (outward from ball into sensor tower, NW)
      +t (local X): right-handed horizontal tangent (NE)
      +z: vertical upward (same as mount +z)
    """
    ball_local = V(TB_SIDE_Y - TB_SIDE_BALL_Y, (89.8 - WALL_OUT) - TB_SIDE_BALL_X, TB_SIDE_BALL_Z)
    yr = math.radians(TB_SIDE_YAW)
    s_dir = V(math.sin(yr), math.cos(yr), 0.0)   # in mount-local (u, v): +u north, +v west -> NW
    d_pcb = TB_BALL_R + TB_SENSOR_TO_BALL        # 25.0 mm focal distance
    sens_origin = V(ball_local.x + d_pcb * s_dir.x, ball_local.y + d_pcb * s_dir.y, 0.0)
    return ball_local, sens_origin, -TB_SIDE_YAW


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


def build_case(outline, holes, frames, tb_mounts):
    case = slab(outline, WALL_OUT, 0, CASE_WALL_TOP)
    case = case.cut(slab(outline, WALL_IN, FLOOR, CASE_WALL_TOP + 1))
    # Step down shelf for plate flange (d = 0.5 .. 2.45) and skirt pocket (d = 2.45 .. 4.80).
    case = case.cut(slab(outline, POCKET_IN, SHELF_Z, CASE_WALL_TOP + 1))
    case = case.cut(
        slab(outline, POCKET_OUT, POCKET_BOTTOM, CASE_WALL_TOP + 1).cut(
            slab(outline, POCKET_IN, POCKET_BOTTOM - 1, CASE_WALL_TOP + 2)
        )
    )
    # Wall openings: USB-C on top, TRRS (cut down to POCKET_BOTTOM for under-TRRS bezel bridge), power switch, and J2 wire port.
    case = case.cut(box_xy(*USB_OPENING, WALL_OPENING_FLOOR, CASE_WALL_TOP + 1))
    case = case.cut(box_xy(*TRRS_OPENING, POCKET_BOTTOM, CASE_WALL_TOP + 1))
    case = case.cut(box_xy(*PWR_OPENING, WALL_OPENING_FLOOR, CASE_WALL_TOP + 1))
    case = case.cut(box_xy(*WIRE_OPENING, WALL_OPENING_FLOOR, CASE_WALL_TOP + 1))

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

    # Dual-rail (2-connector) vertical male dovetail mounts on upper-left side wall + straight top wall.
    # Each rail has a 45-deg support-free bottom chamfer, top lead-in chamfer, and front snap-latch catch pocket.
    def make_single_rail(u_c):
        pts = [
            V(u_c - TB_RAIL_HW_BASE, -TB_RAIL_EMBED, 0),
            V(u_c - TB_RAIL_HW_BASE, 0.0, 0),
            V(u_c - TB_RAIL_HW_TIP, TB_RAIL_DEPTH, 0),
            V(u_c + TB_RAIL_HW_TIP, TB_RAIL_DEPTH, 0),
            V(u_c + TB_RAIL_HW_BASE, 0.0, 0),
            V(u_c + TB_RAIL_HW_BASE, -TB_RAIL_EMBED, 0),
            V(u_c - TB_RAIL_HW_BASE, -TB_RAIL_EMBED, 0),
        ]
        bot_chamfer = prism_uvz(
            u_c - TB_RAIL_HW_TIP - 0.5,
            u_c + TB_RAIL_HW_TIP + 0.5,
            [
                (-0.35, -0.1),
                (TB_RAIL_DEPTH + 0.1, -0.1),
                (TB_RAIL_DEPTH + 0.1, TB_RAIL_DEPTH + 0.45),
            ],
        )
        top_chamfer = prism_uvz(
            u_c - TB_RAIL_HW_TIP - 0.5,
            u_c + TB_RAIL_HW_TIP + 0.5,
            [
                (TB_RAIL_DEPTH - 0.5, TB_RAIL_Z1 + 0.1),
                (TB_RAIL_DEPTH + 0.1, TB_RAIL_Z1 + 0.1),
                (TB_RAIL_DEPTH + 0.1, TB_RAIL_Z1 - 0.5),
            ],
        )
        u0 = TB_LATCH_POCKET_U0 if u_c > 0 else -TB_LATCH_POCKET_U1
        u1 = TB_LATCH_POCKET_U1 if u_c > 0 else -TB_LATCH_POCKET_U0
        catch = prism_uvz(
            u0,
            u1,
            [
                (TB_RAIL_DEPTH + 0.1, 4.2),
                (TB_RAIL_DEPTH - 0.70, 4.9),
                (TB_RAIL_DEPTH - 0.70, 5.9),
                (TB_RAIL_DEPTH + 0.1, 6.6),
            ],
        )
        return Part.Face(Part.makePolygon(pts)).extrude(V(0, 0, TB_RAIL_Z1)).cut(bot_chamfer).cut(top_chamfer).cut(catch)

    rail_pair = make_single_rail(-TB_RAIL_OFFSET).fuse(make_single_rail(TB_RAIL_OFFSET))
    for _label, origin, angle in tb_mounts:
        case = case.fuse(place_local(rail_pair, origin, angle))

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

    # Reinforce under-TRRS bridge (z = SKIRT_BOTTOM..TRRS_BRIDGE_TOP) flush with outer wall so bezel stays one solid
    # while TRRS opening stays completely open on top for MJ-4PP-9 jack + plug on both MX and Choc.
    trrs_bridge = box_xy(
        89.8 - WALL_OUT,
        TRRS_OPENING[1] + 0.20,
        89.8 - SKIRT_IN,
        TRRS_OPENING[3] - 0.20,
        SKIRT_BOTTOM,
        TRRS_BRIDGE_TOP,
    )
    bezel = bezel.fuse(trrs_bridge)

    # Openings: USB-C open full height; TRRS open above under-TRRS bridge; power switch & J2 wire port bridged across top.
    bezel = bezel.cut(box_xy(*USB_OPENING, SKIRT_BOTTOM - 1, bezel_top + 1))
    bezel = bezel.cut(box_xy(*TRRS_OPENING, TRRS_BRIDGE_TOP, bezel_top + 1))
    bezel = bezel.cut(box_xy(*PWR_OPENING, SKIRT_BOTTOM - 1, PWR_OPENING_TOP))
    bezel = bezel.cut(box_xy(*WIRE_OPENING, SKIRT_BOTTOM - 1, WIRE_OPENING_TOP))

    # 4 true free-tip XY-flex cantilever latches (inner slot + outer separation slot + tip gap: zero overhangs).
    beam_in = SKIRT_OUT - BEAM_T
    inner_slot = box_uvz(-LATCH_LEN / 2, LATCH_LEN / 2 + TIP_GAP, SLOT_IN, beam_in, SKIRT_BOTTOM - 1, bezel_top + 1)
    outer_slot = box_uvz(-LATCH_LEN / 2, LATCH_LEN / 2 + TIP_GAP, SKIRT_OUT, OUTER_SLOT_OUT, SKIRT_BOTTOM - 1, bezel_top + 1)
    tip_cut = box_uvz(LATCH_LEN / 2, LATCH_LEN / 2 + TIP_GAP, SLOT_IN, OUTER_SLOT_OUT, SKIRT_BOTTOM - 1, bezel_top + 1)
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
        bezel = bezel.cut(place_local(inner_slot, origin, angle))
        bezel = bezel.cut(place_local(outer_slot, origin, angle))
        bezel = bezel.cut(place_local(tip_cut, origin, angle))
        bezel = bezel.fuse(place_local(tooth, origin, angle))

    # 2 subtle 45-deg chamfered fingernail pry notches along the bezel-case seam for effortless tool-free removal.
    pry_notch = prism_uvz(
        -PRY_NOTCH_W / 2,
        PRY_NOTCH_W / 2,
        [
            (WALL_OUT - PRY_NOTCH_D, CASE_WALL_TOP - 0.05),
            (WALL_OUT + 0.1, CASE_WALL_TOP - 0.05),
            (WALL_OUT + 0.1, CASE_WALL_TOP + PRY_NOTCH_D),
        ],
    )
    for origin, angle in bezel_pry_frames(outline):
        bezel = bezel.cut(place_local(pry_notch, origin, angle))

    return bezel.removeSplitter()


def _add_tb_dock_features(base):
    """Cut dual female dovetail slots + dual true XY-flex cantilever latches into a trackball base dock block."""
    slope = (TB_RAIL_HW_TIP - TB_RAIL_HW_BASE) / TB_RAIL_DEPTH
    hw_clear = TB_RAIL_CLEAR * math.hypot(1.0, slope)
    slot_front_v = TB_RAIL_DEPTH + 0.20

    # Two parallel female dovetail slots (0.15 mm parallel flank clearance; closed top bridge roof at z = 9.65..11.4).
    def slot_hw(v):
        return TB_RAIL_HW_BASE + hw_clear + v * slope

    hw_mouth = slot_hw(TB_DOCK_V0)
    hw_front = slot_hw(slot_front_v)
    for u_c in (-TB_RAIL_OFFSET, TB_RAIL_OFFSET):
        slot_pts = [
            V(u_c - hw_mouth, -0.5, -0.5),
            V(u_c - hw_mouth, TB_DOCK_V0, -0.5),
            V(u_c - hw_front, slot_front_v, -0.5),
            V(u_c + hw_front, slot_front_v, -0.5),
            V(u_c + hw_mouth, TB_DOCK_V0, -0.5),
            V(u_c + hw_mouth, -0.5, -0.5),
            V(u_c - hw_mouth, -0.5, -0.5),
        ]
        slot = Part.Face(Part.makePolygon(slot_pts)).extrude(V(0, 0, TB_RAIL_Z1 + 0.75))
        base = base.cut(slot)

    # Dual symmetric XY-flex cantilever latches rooted at the center spine, freed in front of the beam from the
    # dovetail jaws by TB_LATCH_FRONT_GAP so the full 11.2 mm span flexes smoothly (~3 N finger push force).
    beam_v0 = slot_front_v + TB_LATCH_FRONT_GAP      # 3.25
    beam_v1 = beam_v0 + TB_LATCH_BEAM_T              # 4.10
    slot_v1 = beam_v1 + TB_LATCH_SLOT_GAP            # 5.70
    tooth_v = TB_RAIL_DEPTH - TB_LATCH_TOOTH_ENGAGE  # 1.85
    dv = beam_v0 - tooth_v                           # 1.40 (45-deg top & bottom ramps -> zero overhang)
    for sign in (-1, 1):
        def u_span(a, b):
            return (a, b) if sign > 0 else (-b, -a)

        # Front clearance slot freeing beam from dovetail jaws, rear flex slot, and free tip end cut.
        base = base.cut(box_uvz(*u_span(TB_LATCH_ROOT_U, TB_LATCH_TIP_U + 0.9), slot_front_v, beam_v0, -0.5, TB_DOCK_Z1 + 1.5))
        base = base.cut(box_uvz(*u_span(TB_LATCH_ROOT_U, TB_LATCH_TIP_U + 0.9), beam_v1, slot_v1, -0.5, TB_DOCK_Z1 + 1.5))
        base = base.cut(box_uvz(*u_span(TB_LATCH_TIP_U, TB_LATCH_TIP_U + 0.9), slot_front_v - 0.05, slot_v1, -0.5, TB_DOCK_Z1 + 1.5))

        # Ergonomic 45-deg flared thumb/finger release paddle at free tip (zero overhang).
        release_tab = prism_uvz(
            *u_span(TB_LATCH_TIP_U - 4.2, TB_LATCH_TIP_U),
            [
                (beam_v0, TB_DOCK_Z1 - 0.1),
                (beam_v1, TB_DOCK_Z1 - 0.1),
                (beam_v1, TB_DOCK_Z1),
                (beam_v1 + 0.65, TB_DOCK_Z1 + 0.65),
                (beam_v1 + 0.65, TB_DOCK_Z1 + TB_LATCH_TAB_H),
                (beam_v0, TB_DOCK_Z1 + TB_LATCH_TAB_H),
            ],
        )
        tooth = prism_uvz(
            *u_span(TB_LATCH_TOOTH_U0, TB_LATCH_TOOTH_U1),
            [
                (beam_v0 + 0.05, 4.90 - dv),
                (tooth_v, 4.90),
                (tooth_v, 5.75),
                (beam_v0 + 0.05, 5.75 + dv),
            ],
        )
        base = base.fuse(release_tab).fuse(tooth)
    return base


def _add_tb_tower_latches(tower, z_root, z_top, lz):
    """Cut dual vertical Z-cantilever snap latches with built-in rear over-travel stop into a sensor tower."""
    slot_n_front = TB_SIDE_DOV_DEPTH + 0.20          # 2.40
    beam_n0 = slot_n_front                           # 2.40
    beam_n1 = beam_n0 + TB_TOWER_BEAM_T              # 4.05
    slot_n1 = beam_n1 + TB_TOWER_SLOT_GAP            # 6.05
    tooth_n = TB_SIDE_DOV_DEPTH - TB_TOWER_TOOTH_ENGAGE  # 1.85
    dn = (beam_n0 + 0.05) - tooth_n                  # 0.60 (45-deg top & bottom ramps -> zero overhang)
    s_u0 = TB_TOWER_BEAM_U0 - TB_TOWER_SIDE_GAP      # 16.40
    s_u1 = TB_TOWER_BEAM_U1 + TB_TOWER_SIDE_GAP      # 21.60
    for sign in (-1, 1):
        def span(a, b):
            return (a, b) if sign > 0 else (-b, -a)

        # Flanking vertical clearance slots + rear flex/over-travel slot (100% vertical walls, zero overhangs).
        tower = tower.cut(box_uvz(*span(s_u0, TB_TOWER_BEAM_U0), beam_n0, slot_n1, z_root, z_top + 1.0))
        tower = tower.cut(box_uvz(*span(TB_TOWER_BEAM_U1, s_u1), beam_n0, slot_n1, z_root, z_top + 1.0))
        tower = tower.cut(box_uvz(*span(s_u0, s_u1), beam_n1, slot_n1, z_root, z_top + 1.0))

        rel_tab = box_uvz(*span(TB_TOWER_BEAM_U0, TB_TOWER_BEAM_U1), beam_n0, beam_n1, z_top - 0.2, z_top + TB_TOWER_TAB_H)
        tooth = prism_uvz(
            *span(TB_TOWER_TOOTH_U0, TB_TOWER_TOOTH_U1),
            [
                (beam_n0 + 0.05, lz - 1.4 - dn),
                (tooth_n, lz - 1.4),
                (tooth_n, lz + 1.4),
                (beam_n0 + 0.05, lz + 1.4 + dn),
            ],
        )
        tower = tower.fuse(rel_tab).fuse(tooth)
    return tower


def gothic_cyl_y(r, n0, n1, z_c, flat_cap=None):
    """Cylinder along +Y (n0..n1) centered at (0, *, z_c) with a 45-deg peaked Gothic-arch top (zero overhang)."""
    cyl = Part.makeCylinder(r, n1 - n0, V(0, n0, z_c), V(0, 1, 0))
    # 45-deg tangent roof above z = z_c + r*cos(45): peak at z = z_c + r*sqrt(2) (optionally flat-capped for tiny <=2mm bridge).
    s = r * math.sqrt(0.5)
    peak = r * math.sqrt(2.0)
    if flat_cap is not None and flat_cap < peak:
        half_top = peak - flat_cap
        pts = [
            V(-s, n0, z_c + s),
            V(-half_top, n0, z_c + flat_cap),
            V(half_top, n0, z_c + flat_cap),
            V(s, n0, z_c + s),
            V(-s, n0, z_c + s),
        ]
    else:
        pts = [V(-s, n0, z_c + s), V(0, n0, z_c + peak), V(s, n0, z_c + s), V(-s, n0, z_c + s)]
    roof = Part.Face(Part.makePolygon(pts)).extrude(V(0, n1 - n0, 0))
    return cyl.fuse(roof)


def build_trackball_base_side_local():
    """Build elevated side-sensor trackball-base in upper-left mount-local (u, v, z) coords.

    Docks onto the upper-left dual rails (above TRRS & SW_POWER), rises from the desk (z = 0) to hold the
    32 mm circular sensor PCB vertically on the NW side of the ball, and mates to trackball-cup-side via
    flanking vertical dovetail channels + dual horizontal XY-flex cantilever snap latches.
    """
    _ball_loc, sens_o, sens_a = side_sensor_frame()
    cz = TB_SIDE_BALL_Z
    hw = TB_SIDE_TOWER_HW
    tower_n_back = 7.8   # leaves 1.75 mm solid outer back wall behind 2.0 mm flex slot & wire drop channel

    # 1. Upper-left dual-rail dock block (u = -14.2..+15.0 clears TRRS plug at y_kc >= 89.0 & SW_POWER at 103.8).
    dock = box_uvz(-14.2, 15.0, TB_DOCK_V0, TB_DOCK_V1, 0.0, TB_DOCK_Z1)

    # 2. Desk-seated pedestal column (z = 0..18.4, strictly outside case wall v >= 4.8 and north of TRRS u >= -13.5)
    #    plus a <= 45-deg support-free lofted corbel (z = 18.2..TB_SIDE_TOWER_Z0+0.2) up to the sensor tower base.
    ped_pts_bot = [
        V(-13.5, 4.8, 0.0),
        V(14.5, 4.8, 0.0),
        V(14.5, 22.5, 0.0),
        V(-13.5, 22.5, 0.0),
        V(-13.5, 4.8, 0.0),
    ]
    ped = Part.Face(Part.makePolygon(ped_pts_bot)).extrude(V(0, 0, 18.4))

    def s_to_m(t, n, z):
        return place_local(Part.Vertex(V(t, n, z)), sens_o, sens_a).Point

    # Planar-faced corbel (same sensor-frame orientation on both ends -> zero OCCT ruled-surface twist, strictly inside ped).
    w_bot = Part.makePolygon([
        s_to_m(-14.0, 3.0, 18.2),
        s_to_m(-3.0, 3.0, 18.2),
        s_to_m(-3.0, tower_n_back, 18.2),
        s_to_m(-14.0, tower_n_back, 18.2),
        s_to_m(-14.0, 3.0, 18.2),
    ])
    w_top = Part.makePolygon([
        s_to_m(-hw, 0.0, TB_SIDE_TOWER_Z0 + 0.1),
        s_to_m(hw, 0.0, TB_SIDE_TOWER_Z0 + 0.1),
        s_to_m(hw, tower_n_back, TB_SIDE_TOWER_Z0 + 0.1),
        s_to_m(-hw, tower_n_back, TB_SIDE_TOWER_Z0 + 0.1),
        s_to_m(-hw, 0.0, TB_SIDE_TOWER_Z0 + 0.1),
    ])
    corbel = Part.makeLoft([w_bot, w_top], True, True)

    # 3. Vertical sensor tower (z = TB_SIDE_TOWER_Z0 .. TB_SIDE_TOWER_Z1) in sensor-local (t, n, z).
    tower_s = box_uvz(-hw, hw, 0.0, tower_n_back, TB_SIDE_TOWER_Z0, TB_SIDE_TOWER_Z1)
    # Chamfer top outer corners slightly (1.2 mm, clear of vertical cantilever latches at |t| <= 21.6).
    for sign in (-1, 1):
        c_pts = [
            V(sign * (hw - 1.2), -1.0, TB_SIDE_TOWER_Z1 + 1.0),
            V(sign * (hw + 1.0), -1.0, TB_SIDE_TOWER_Z1 + 1.0),
            V(sign * (hw + 1.0), -1.0, TB_SIDE_TOWER_Z1 - 1.2),
            V(sign * (hw - 1.2), -1.0, TB_SIDE_TOWER_Z1 + 1.0),
        ]
        tower_s = tower_s.cut(Part.Face(Part.makePolygon(c_pts)).extrude(V(0, tower_n_back + 2.0, 0)))

    # Cut 32 mm circular sensor PCB pocket (n = -0.5..1.65) + under-PCB solder relief (n = 1.5..3.25) with 45-deg roofs.
    pcb_pocket = gothic_cyl_y(TB_SENSOR_D / 2.0 + 0.25, -0.5, TB_SENSOR_T + 0.05, cz, flat_cap=16.7)
    solder_pocket = gothic_cyl_y(12.2, TB_SENSOR_T - 0.1, TB_SENSOR_T + TB_PCB_SOLDER_GAP + 0.05, cz, flat_cap=13.0)
    tower_s = tower_s.cut(pcb_pocket).cut(solder_pocket)

    # Cut flanking vertical female dovetail channels at t = +-TB_SIDE_DOV_T (open top, closed bottom floor at TOWER_Z0).
    d_slope = (TB_SIDE_DOV_HW_TIP - TB_SIDE_DOV_HW_BASE) / TB_SIDE_DOV_DEPTH
    d_clear = TB_SIDE_DOV_CLEAR * math.hypot(1.0, d_slope)
    slot_n_front = TB_SIDE_DOV_DEPTH + 0.20

    def dov_hw(n):
        return TB_SIDE_DOV_HW_BASE + d_clear + n * d_slope

    hw_m, hw_f = dov_hw(0.0), dov_hw(slot_n_front)
    for t_c in (-TB_SIDE_DOV_T, TB_SIDE_DOV_T):
        s_pts = [
            V(t_c - hw_m, -0.5, TB_SIDE_TOWER_Z0),
            V(t_c - hw_m, 0.0, TB_SIDE_TOWER_Z0),
            V(t_c - hw_f, slot_n_front, TB_SIDE_TOWER_Z0),
            V(t_c + hw_f, slot_n_front, TB_SIDE_TOWER_Z0),
            V(t_c + hw_m, 0.0, TB_SIDE_TOWER_Z0),
            V(t_c + hw_m, -0.5, TB_SIDE_TOWER_Z0),
            V(t_c - hw_m, -0.5, TB_SIDE_TOWER_Z0),
        ]
        tower_s = tower_s.cut(Part.Face(Part.makePolygon(s_pts)).extrude(V(0, 0, TB_SIDE_TOWER_Z1 - TB_SIDE_TOWER_Z0 + 1.0)))

    # Dual vertical Z-cantilever snap latches behind the dovetail channels (rooted at z = TB_SIDE_TOWER_Z0 + 0.5).
    tower_s = _add_tb_tower_latches(tower_s, TB_SIDE_TOWER_Z0 + 0.5, TB_SIDE_TOWER_Z1, cz)

    # Fuse 2 sensor PCB alignment pins at t = +-TB_HOLE_SPAN/2, z = cz (staying inside n = 0.15..1.65 so cup slides cleanly!).
    for sign in (-1, 1):
        tx = sign * (TB_HOLE_SPAN / 2.0)
        pin = Part.makeCylinder(TB_HOLE_PIN_R, TB_SENSOR_T - 0.30, V(tx, TB_SENSOR_T + 0.10, cz), V(0, -1, 0))
        tip = Part.makeCone(TB_HOLE_PIN_R, TB_HOLE_PIN_R - 0.30, 0.25, V(tx, 0.40, cz), V(0, -1, 0))
        tower_s = tower_s.fuse(pin).fuse(tip)

    base = dock.fuse(ped).fuse(corbel).fuse(place_local(tower_s, sens_o, sens_a))

    # Cut vertical 6.0 x 4.4 mm wire drop channel from sensor solder pocket down to z = 20.0, then a 33-deg
    # support-free angled chute down to (u=-1.9, v=10.5, z=12.5), then straight down behind the dock (v >= 7.5)
    # and out the south pedestal face below TRRS plug toward J2 WIRE_OPENING.
    wire_drop_s = box_uvz(-3.0, 3.0, TB_SENSOR_T + 0.05, 6.05, 20.0, cz + 2.0)
    base = base.cut(place_local(wire_drop_s, sens_o, sens_a))
    p_w0 = place_local(Part.Vertex(V(0.0, 3.85, 20.5)), sens_o, sens_a).Point
    p_w1 = V(p_w0.x, 10.5, 12.5)
    p_w2 = V(p_w0.x, 10.5, 6.2)
    chute1 = Part.makeCylinder(2.6, (p_w1 - p_w0).Length, p_w0, p_w1 - p_w0)
    chute2 = Part.makeCylinder(2.6, (p_w2 - p_w1).Length, p_w1, p_w2 - p_w1)
    chute_j = Part.makeSphere(2.6, p_w1).fuse(Part.makeSphere(2.6, p_w0)).fuse(Part.makeSphere(2.6, p_w2))
    base = base.cut(chute1).cut(chute2).cut(chute_j)
    w_exit_pts = [
        V(-16.0, 7.5, 3.6),
        V(-16.0, 13.5, 3.6),
        V(-16.0, 13.5, 6.6),
        V(-16.0, 10.5, 9.6),
        V(-16.0, 7.5, 6.6),
        V(-16.0, 7.5, 3.6),
    ]
    base = base.cut(Part.Face(Part.makePolygon(w_exit_pts)).extrude(V(16.0 + p_w0.x, 0, 0)))

    # Finger-access terraces in pedestal directly behind both dock release paddles (clear of corbel & wire chute).
    for sign in (-1, 1):
        u0, u1 = (7.6, 15.0) if sign > 0 else (-15.0, -7.6)
        base = base.cut(box_uvz(u0, u1, 4.0, 8.8, TB_DOCK_Z1, 19.0))

    # Vertical dual-rail dovetail slots & dual XY-flex dock latches on the upper-left wall face.
    base = _add_tb_dock_features(base)
    return base.removeSplitter()


def build_trackball_cup_side_local():
    """Build sculpted Photo-1/Photo-2 side trackball cup in upper-left mount-local (u, v, z) coords.

    Prints upright on its flat z = TB_SIDE_CUP_Z0 bottom (zero supports, max bowl overhang 41 deg < 45 deg),
    holds the 34 mm ball on 3 gravity-aligned 3.0 mm ceramic bearings, exposes the SE dome toward thumb and
    index finger under a sleek NW protective shroud, and slides straight down vertically onto trackball-base.
    """
    ball_c, sens_o, sens_a = side_sensor_frame()
    cz = TB_SIDE_BALL_Z
    r_out = TB_SIDE_BOWL_R_OUT

    # 1. Spherical outer shell + flat z = TB_SIDE_CUP_Z0 bottom + vertical neck/flange connecting to sensor plane n = 0.
    outer_sphere = Part.makeSphere(r_out, ball_c)
    neck_s = gothic_cyl_y(16.2, -25.0, -0.15, cz)
    # Intersect neck with z >= TB_SIDE_TOWER_Z0 so neck stays completely above ProMicro/J2/bezel/TRRS!
    neck_s = neck_s.common(box_uvz(-22.0, 22.0, -26.0, 0.0, TB_SIDE_TOWER_Z0, TB_SIDE_TOWER_Z1))
    # Vertical back mounting plate (n = -3.0..-0.15, t = -22.5..+22.5, z = TB_SIDE_TOWER_Z0..53.0) with chamfered top.
    flange_s = box_uvz(-22.2, 22.2, -3.2, -0.15, TB_SIDE_TOWER_Z0, 53.0)
    # Trim flange bottom corners at 45 deg outside the neck so flange transitions cleanly into the spherical neck.
    for sign in (-1, 1):
        c_top = [
            V(sign * 18.2, -4.0, 54.0),
            V(sign * 23.0, -4.0, 54.0),
            V(sign * 23.0, -4.0, 49.2),
            V(sign * 18.2, -4.0, 54.0),
        ]
        flange_s = flange_s.cut(Part.Face(Part.makePolygon(c_top)).extrude(V(0, 5.0, 0)))

    # Two flanking vertical male dovetail rails on the back of the flange (n = -0.20..TB_SIDE_DOV_DEPTH, z = 26.0..52.0).
    for t_c in (-TB_SIDE_DOV_T, TB_SIDE_DOV_T):
        r_pts = [
            V(t_c - TB_SIDE_DOV_HW_BASE, -0.4, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c - TB_SIDE_DOV_HW_BASE, 0.0, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c - TB_SIDE_DOV_HW_TIP, TB_SIDE_DOV_DEPTH, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c + TB_SIDE_DOV_HW_TIP, TB_SIDE_DOV_DEPTH, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c + TB_SIDE_DOV_HW_BASE, 0.0, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c + TB_SIDE_DOV_HW_BASE, -0.4, TB_SIDE_TOWER_Z0 + 0.10),
            V(t_c - TB_SIDE_DOV_HW_BASE, -0.4, TB_SIDE_TOWER_Z0 + 0.10),
        ]
        rail = Part.Face(Part.makePolygon(r_pts)).extrude(V(0, 0, 52.0 - (TB_SIDE_TOWER_Z0 + 0.10)))
        # 45-deg bottom lead-in chamfer + snap-latch catch pocket at z = 38.0..42.0
        bot_ch = prism_uvz(
            t_c - TB_SIDE_DOV_HW_TIP - 0.5,
            t_c + TB_SIDE_DOV_HW_TIP + 0.5,
            [
                (TB_SIDE_DOV_DEPTH - 0.5, TB_SIDE_TOWER_Z0),
                (TB_SIDE_DOV_DEPTH + 0.2, TB_SIDE_TOWER_Z0),
                (TB_SIDE_DOV_DEPTH + 0.2, TB_SIDE_TOWER_Z0 + 0.7),
            ],
        )
        catch = prism_uvz(
            t_c - TB_SIDE_DOV_HW_TIP - 0.5,
            t_c + TB_SIDE_DOV_HW_TIP + 0.5,
            [
                (TB_SIDE_DOV_DEPTH + 0.1, cz - 2.45),
                (TB_SIDE_DOV_DEPTH - 0.65, cz - 1.75),
                (TB_SIDE_DOV_DEPTH - 0.65, cz + 1.75),
                (TB_SIDE_DOV_DEPTH + 0.1, cz + 2.45),
            ],
        )
        flange_s = flange_s.fuse(rail.cut(bot_ch).cut(catch))

    cup = outer_sphere.fuse(place_local(neck_s.fuse(flange_s), sens_o, sens_a))
    # Trim bottom flat at z = TB_SIDE_CUP_Z0 (21.5 mm) for clean upright printing + clearance over TRRS & bezel-mx.
    cup = cup.cut(box_uvz(-60.0, 60.0, -60.0, 60.0, -10.0, TB_SIDE_CUP_Z0))

    # 2. Sculpted oblique opening facing UP + SE (toward thumb & index fingers), retaining 34 mm ball (< 34.0 mm ID).
    yr = math.radians(TB_SIDE_YAW)
    s_dir = V(math.sin(yr), math.cos(yr), 0.0)   # NW in mount-local (u, v)
    ar = math.radians(TB_SIDE_OPEN_TILT)
    n_open = V(-s_dir.x * math.sin(ar), -s_dir.y * math.sin(ar), math.cos(ar)).normalize()

    # Build oblique opening cuts in a temporary frame where +Z_tmp = n_open, centered at ball_c:
    def orient_to_open(shape):
        rot = App.Rotation(V(0, 0, 1), n_open)
        s = shape.copy()
        s.Placement = App.Placement(ball_c, rot)
        return s

    r_split = math.sqrt(TB_CUP_R ** 2 - 2.0 ** 2)
    rim_off = 3.4
    # Cut spherical inner cavity up to +2.0 mm along n_open, then inward retention cone to 16.85 mm at +3.4 mm, then open!
    inner_sphere = Part.makeSphere(TB_CUP_R, V(0, 0, 0)).cut(
        Part.makeCylinder(TB_CUP_R + 1.0, TB_CUP_R + 2.0, V(0, 0, 2.0))
    )
    rim_cone = Part.makeCone(r_split, 16.85, rim_off - 2.0 + 0.3, V(0, 0, 2.0))
    top_slice = Part.makeCylinder(35.0, 35.0, V(0, 0, rim_off))
    cup = cup.cut(orient_to_open(inner_sphere)).cut(orient_to_open(rim_cone)).cut(orient_to_open(top_slice))

    # 3. 22 mm optical lens bore with flat-capped 45-deg Gothic-arch top (stays clear of NW shroud rim, zero overhang).
    lens_bore_s = gothic_cyl_y(TB_LENS_R, -19.0, 0.5, cz, flat_cap=11.5)
    cup = cup.cut(place_local(lens_bore_s, sens_o, sens_a))

    # 4. 3 x 3.0 mm ceramic bearing pockets oriented symmetrically around gravity (-Z), 38 deg below horizontal equator.
    #    In side-mount local (u=+Y_cad, v=-X_cad), CAD azimuths 70, 190, 310 deg avoid the NW sensor bore cleanly!
    b_r = TB_BEARING_D / 2.0 + 0.02
    elev = math.radians(TB_BEARING_ELEV)
    for az_cad in (70.0, 190.0, 310.0):
        az = math.radians(az_cad)
        # Convert CAD unit XY (cos az, sin az) to side-mount local (u = +y_cad, v = -x_cad):
        dir_v = V(math.cos(elev) * math.sin(az), -math.cos(elev) * math.cos(az), -math.sin(elev))
        b_center = ball_c + dir_v * (TB_BALL_R + TB_BEARING_D / 2.0)
        pocket = Part.makeCylinder(b_r, TB_BEARING_D + 2.5, b_center + dir_v * 1.60, -dir_v)
        cup = cup.cut(pocket)

    # 5. Subtle ball-removal scoop on the SE lower rim edge so the 34 mm ball snaps in/out cleanly.
    scoop_dir = V(-s_dir.x * math.cos(ar), -s_dir.y * math.cos(ar), -math.sin(ar)).normalize()
    scoop_pt = ball_c + n_open * (rim_off + 0.8) + scoop_dir * 20.5
    cup = cup.cut(Part.makeSphere(5.5, scoop_pt))

    return cup.removeSplitter()


def build_side_sensor_pcb_local():
    """Reference 32 mm circular sensor PCB placed inside build_trackball_base_side_local()."""
    _ball_c, sens_o, sens_a = side_sensor_frame()
    cz = TB_SIDE_BALL_Z
    pcb_s = Part.makeCylinder(TB_SENSOR_D / 2.0, TB_SENSOR_T, V(0, 0.0, cz), V(0, 1, 0))
    for sign in (-1, 1):
        tx = sign * (TB_HOLE_SPAN / 2.0)
        pcb_s = pcb_s.cut(Part.makeCylinder(2.06 / 2.0, TB_SENSOR_T + 1.0, V(tx, -0.5, cz), V(0, 1, 0)))
    return place_local(pcb_s, sens_o, sens_a)


def build_trackball_base_top_local():
    """Build rear-sensor trackball-base-top in top mount-local (u, v, z) for index/middle finger top mount.

    Docks onto the top dual rails, sits completely flat on the desk (z = 0) with a solid 6.0 mm baseplate,
    holds the 32 mm circular sensor PCB vertically behind the ball (+v), routes the wire harness out the
    left (-u) side at desk level toward J2, and mates to trackball-cup-top via flanking vertical dovetails
    and dual in-plane XY-flex cantilever snap latches (zero overhangs > 45 deg, zero supports).
    """
    v_sens = TB_TOP_SENS_V
    cz = TB_TOP_BALL_Z
    lz = TB_TOP_LATCH_Z
    hw = TB_TOP_TOWER_HW
    t_back = TB_TOP_TOWER_BACK

    # 1. Dual-rail front dock block + solid trapezoidal desk baseplate (z = 0..TB_TOP_BASE_Z) to rear tower.
    dock = box_uvz(-TB_DOCK_HALF_U, TB_DOCK_HALF_U, TB_DOCK_V0, TB_DOCK_V1, 0.0, TB_DOCK_Z1)
    plate_pts = [
        V(-TB_DOCK_HALF_U, TB_DOCK_V0, 0.0),
        V(TB_DOCK_HALF_U, TB_DOCK_V0, 0.0),
        V(hw, v_sens + 0.5, 0.0),
        V(-hw, v_sens + 0.5, 0.0),
        V(-TB_DOCK_HALF_U, TB_DOCK_V0, 0.0),
    ]
    baseplate = Part.Face(Part.makePolygon(plate_pts)).extrude(V(0, 0, TB_TOP_BASE_Z))

    # 2. Rear vertical sensor tower built in tower-local (u, n, z) where n = v - v_sens (n = 0 is sensor PCB face).
    tower = box_uvz(-hw, hw, 0.0, t_back, 0.0, TB_TOP_TOWER_Z1)
    for sign in (-1, 1):
        c_pts = [
            V(sign * (hw - 1.2), -1.0, TB_TOP_TOWER_Z1 + 1.0),
            V(sign * (hw + 1.0), -1.0, TB_TOP_TOWER_Z1 + 1.0),
            V(sign * (hw + 1.0), -1.0, TB_TOP_TOWER_Z1 - 1.2),
            V(sign * (hw - 1.2), -1.0, TB_TOP_TOWER_Z1 + 1.0),
        ]
        tower = tower.cut(Part.Face(Part.makePolygon(c_pts)).extrude(V(0, t_back + 2.0, 0)))

    # 32 mm circular sensor PCB pocket (n = -0.5..1.65) + under-PCB solder relief (n = 1.5..3.25), 45-deg Gothic roofs.
    pcb_pocket = gothic_cyl_y(TB_SENSOR_D / 2.0 + 0.25, -0.5, TB_SENSOR_T + 0.05, cz, flat_cap=16.7)
    solder_pocket = gothic_cyl_y(12.2, TB_SENSOR_T - 0.1, TB_SENSOR_T + TB_PCB_SOLDER_GAP + 0.05, cz, flat_cap=13.0)
    tower = tower.cut(pcb_pocket).cut(solder_pocket)

    # Flanking vertical female dovetail channels at u = +-TB_SIDE_DOV_T (open top, closed floor at z = TB_TOP_BASE_Z).
    d_slope = (TB_SIDE_DOV_HW_TIP - TB_SIDE_DOV_HW_BASE) / TB_SIDE_DOV_DEPTH
    d_clear = TB_SIDE_DOV_CLEAR * math.hypot(1.0, d_slope)
    slot_n_front = TB_SIDE_DOV_DEPTH + 0.20

    def dov_hw(n):
        return TB_SIDE_DOV_HW_BASE + d_clear + n * d_slope

    hw_m, hw_f = dov_hw(0.0), dov_hw(slot_n_front)
    for u_c in (-TB_SIDE_DOV_T, TB_SIDE_DOV_T):
        s_pts = [
            V(u_c - hw_m, -0.5, TB_TOP_BASE_Z),
            V(u_c - hw_m, 0.0, TB_TOP_BASE_Z),
            V(u_c - hw_f, slot_n_front, TB_TOP_BASE_Z),
            V(u_c + hw_f, slot_n_front, TB_TOP_BASE_Z),
            V(u_c + hw_m, 0.0, TB_TOP_BASE_Z),
            V(u_c + hw_m, -0.5, TB_TOP_BASE_Z),
            V(u_c - hw_m, -0.5, TB_TOP_BASE_Z),
        ]
        tower = tower.cut(Part.Face(Part.makePolygon(s_pts)).extrude(V(0, 0, TB_TOP_TOWER_Z1 - TB_TOP_BASE_Z + 1.0)))

    # Dual vertical Z-cantilever snap latches behind dovetail channels (rooted at z = 11.5 to match side tower spring rate).
    tower = _add_tb_tower_latches(tower, 11.5, TB_TOP_TOWER_Z1, lz)

    # 2 sensor PCB alignment pins at u = +-TB_HOLE_SPAN/2, z = cz (recessed behind n = 0 so cup slides past cleanly).
    for sign in (-1, 1):
        ux = sign * (TB_HOLE_SPAN / 2.0)
        pin = Part.makeCylinder(TB_HOLE_PIN_R, TB_SENSOR_T - 0.30, V(ux, TB_SENSOR_T + 0.10, cz), V(0, -1, 0))
        tip = Part.makeCone(TB_HOLE_PIN_R, TB_HOLE_PIN_R - 0.30, 0.25, V(ux, 0.40, cz), V(0, -1, 0))
        tower = tower.fuse(pin).fuse(tip)

    # Vertical wire drop from solder pocket to desk + 45-deg Gothic-arched left (-u) desk-level wire tunnel toward J2.
    tower = tower.cut(box_uvz(-2.5, 2.5, TB_SENSOR_T + 0.05, 6.5, -0.1, cz + 2.0))
    w_tun = prism_uvz(
        -hw - 1.0,
        2.5,
        [
            (1.5, -0.1),
            (6.5, -0.1),
            (6.5, 2.7),
            (4.0, 5.2),
            (1.5, 2.7),
        ],
    )
    tower = tower.cut(w_tun)
    tower.translate(V(0.0, v_sens, 0.0))

    base = dock.fuse(baseplate).fuse(tower)
    base = _add_tb_dock_features(base)
    return base.removeSplitter()


def build_trackball_cup_top_local():
    """Build sculpted top trackball cup in top mount-local (u, v, z) mating vertically to trackball-base-top.

    Prints upright on its flat z = TB_TOP_CUP_Z0 bottom with ZERO overhangs > 45 deg (zero supports), holds
    the 34 mm ball on 3 gravity-aligned 3.0 mm ceramic bearings, tilts the bowl opening 24 deg toward the
    index/middle fingers with a front finger scoop (breaking the hoop for effortless snap-in/out), includes
    a 12 mm bottom push-out/drain hole, and slides straight down onto trackball-base-top.
    """
    ball_c = V(0.0, TB_TOP_BALL_V, TB_TOP_BALL_Z)
    v_sens = TB_TOP_SENS_V
    cz = TB_TOP_BALL_Z
    lz = TB_TOP_LATCH_Z
    z0 = TB_TOP_CUP_Z0
    r_out = TB_TOP_BOWL_R_OUT

    # 1. Outer spherical shell + 45-deg support-free tangent cone foot down to flat print bed z = z0.
    outer_sphere = Part.makeSphere(r_out, ball_c)
    z_tan = cz - r_out * math.sqrt(0.5)
    r_tan = r_out * math.sqrt(0.5)
    r_bot = r_tan - (z_tan - z0)
    cone_foot = Part.makeCone(r_bot, r_tan, z_tan - z0, V(0.0, TB_TOP_BALL_V, z0))

    # Sleek neck connecting bowl to rear flange, with flat-bottomed <=45-deg skirt on z = z0 (zero overhang).
    neck_cyl = gothic_cyl_y(15.5, TB_TOP_BALL_V, v_sens - 0.15, cz, flat_cap=16.0)
    z_nt = cz - 15.5 * math.sqrt(0.5)
    u_nt = 15.5 * math.sqrt(0.5)
    skirt_pts = [
        V(-8.5, TB_TOP_BALL_V, z0),
        V(8.5, TB_TOP_BALL_V, z0),
        V(u_nt, TB_TOP_BALL_V, z_nt),
        V(u_nt, TB_TOP_BALL_V, cz),
        V(-u_nt, TB_TOP_BALL_V, cz),
        V(-u_nt, TB_TOP_BALL_V, z_nt),
        V(-8.5, TB_TOP_BALL_V, z0),
    ]
    neck_skirt = Part.Face(Part.makePolygon(skirt_pts)).extrude(V(0.0, (v_sens - 0.15) - TB_TOP_BALL_V, 0.0))

    # Vertical back mounting flange resting flush on z = z0 + chamfered top corners + flanking male dovetail rails.
    flange = box_uvz(-22.2, 22.2, v_sens - 3.2, v_sens - 0.15, z0, 41.5)
    for sign in (-1, 1):
        c_top = [
            V(sign * 18.2, v_sens - 4.0, 42.5),
            V(sign * 23.0, v_sens - 4.0, 42.5),
            V(sign * 23.0, v_sens - 4.0, 37.7),
            V(sign * 18.2, v_sens - 4.0, 42.5),
        ]
        flange = flange.cut(Part.Face(Part.makePolygon(c_top)).extrude(V(0, 5.0, 0)))

    for u_c in (-TB_SIDE_DOV_T, TB_SIDE_DOV_T):
        r_pts = [
            V(u_c - TB_SIDE_DOV_HW_BASE, v_sens - 0.4, z0),
            V(u_c - TB_SIDE_DOV_HW_BASE, v_sens, z0),
            V(u_c - TB_SIDE_DOV_HW_TIP, v_sens + TB_SIDE_DOV_DEPTH, z0),
            V(u_c + TB_SIDE_DOV_HW_TIP, v_sens + TB_SIDE_DOV_DEPTH, z0),
            V(u_c + TB_SIDE_DOV_HW_BASE, v_sens, z0),
            V(u_c + TB_SIDE_DOV_HW_BASE, v_sens - 0.4, z0),
            V(u_c - TB_SIDE_DOV_HW_BASE, v_sens - 0.4, z0),
        ]
        rail = Part.Face(Part.makePolygon(r_pts)).extrude(V(0, 0, 40.5 - z0))
        bot_ch = prism_uvz(
            u_c - TB_SIDE_DOV_HW_TIP - 0.5,
            u_c + TB_SIDE_DOV_HW_TIP + 0.5,
            [
                (v_sens + TB_SIDE_DOV_DEPTH - 0.5, z0 - 0.1),
                (v_sens + TB_SIDE_DOV_DEPTH + 0.2, z0 - 0.1),
                (v_sens + TB_SIDE_DOV_DEPTH + 0.2, z0 + 0.7),
            ],
        )
        catch = prism_uvz(
            u_c - TB_SIDE_DOV_HW_TIP - 0.5,
            u_c + TB_SIDE_DOV_HW_TIP + 0.5,
            [
                (v_sens + TB_SIDE_DOV_DEPTH + 0.1, lz - 2.45),
                (v_sens + TB_SIDE_DOV_DEPTH - 0.65, lz - 1.75),
                (v_sens + TB_SIDE_DOV_DEPTH - 0.65, lz + 1.75),
                (v_sens + TB_SIDE_DOV_DEPTH + 0.1, lz + 2.45),
            ],
        )
        flange = flange.fuse(rail.cut(bot_ch).cut(catch))

    cup = outer_sphere.fuse(cone_foot).fuse(neck_cyl).fuse(neck_skirt).fuse(flange)
    # Add 3 compact spherical backing domes behind the bearing pockets so every 3 mm ceramic bearing has a 1.5 mm solid hard stop.
    elev = math.radians(TB_BEARING_ELEV)
    bearing_dirs = []
    for az_deg in (30.0, 150.0, 270.0):
        az = math.radians(az_deg)
        dir_v = V(math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), -math.sin(elev))
        b_center = ball_c + dir_v * (TB_BALL_R + TB_BEARING_D / 2.0)
        bearing_dirs.append((dir_v, b_center))
        cup = cup.fuse(Part.makeSphere(3.0, b_center))
    cup = cup.cut(box_uvz(-60.0, 60.0, -20.0, 90.0, -20.0, z0))

    # 2. Sculpted oblique bowl opening tilted 30 deg toward index/middle fingers (-v), retaining 34 mm ball (< 34 mm ID).
    ar = math.radians(TB_TOP_OPEN_TILT)
    n_open = V(0.0, -math.sin(ar), math.cos(ar)).normalize()

    def orient_to_open(shape):
        rot = App.Rotation(V(0, 0, 1), n_open)
        s = shape.copy()
        s.Placement = App.Placement(ball_c, rot)
        return s

    split_h = 1.0
    rim_off = 3.4
    r_split = math.sqrt(TB_CUP_R ** 2 - split_h ** 2)
    r_rim = 16.85
    # Extrapolate cone +0.3 mm past rim_off so the rim ID at h = rim_off is exactly r_rim (33.70 mm ID).
    r_cone_top = r_rim + (r_rim - r_split) * 0.3 / (rim_off - split_h)
    inner_sphere = Part.makeSphere(TB_CUP_R, V(0, 0, 0)).cut(
        Part.makeCylinder(TB_CUP_R + 1.0, TB_CUP_R + 2.0, V(0, 0, split_h))
    )
    rim_cone = Part.makeCone(r_split, r_cone_top, rim_off - split_h + 0.3, V(0, 0, split_h))
    # Radius 21.6 mm cleanly slices bowl & neck top without clipping the rear vertical flange at v = 46.8.
    top_slice = Part.makeCylinder(21.6, 35.0, V(0, 0, rim_off))
    cup = cup.cut(orient_to_open(inner_sphere)).cut(orient_to_open(rim_cone)).cut(orient_to_open(top_slice))

    # 3. 22 mm optical lens bore with 45-deg flat-capped Gothic roof into the rear sensor plane (clears north shroud rim).
    lens_bore = gothic_cyl_y(TB_LENS_R, TB_TOP_BALL_V + 14.5, v_sens + 0.5, cz, flat_cap=11.3)
    cup = cup.cut(lens_bore)

    # 4. 3 x 3.0 mm gravity-aligned blind ceramic bearing pockets symmetric around -Z (30, 150, 270 deg; solid back stop).
    b_r = TB_BEARING_D / 2.0 + 0.02
    for dir_v, b_center in bearing_dirs:
        pocket = Part.makeCylinder(b_r, TB_BEARING_D + 2.5, b_center + dir_v * 1.52, -dir_v)
        cup = cup.cut(pocket)

    # 5. Front (-v) ergonomic finger scoop breaking the retention hoop for easy PLA flex snap-in/out (clears 270-deg bearing).
    front_dir = V(0.0, -math.cos(ar), -math.sin(ar)).normalize()
    scoop_pt = ball_c + n_open * (rim_off + 2.0) + front_dir * 19.0
    cup = cup.cut(Part.makeSphere(4.5, scoop_pt))

    # 6. 12 mm bottom finger push-out & dust-drain hole straight through the bowl floor.
    cup = cup.cut(Part.makeCylinder(6.0, 6.0, V(0.0, TB_TOP_BALL_V, z0 - 0.5)))

    return cup.removeSplitter()


def build_top_sensor_pcb_local():
    """Reference 32 mm circular sensor PCB placed inside build_trackball_base_top_local()."""
    v_sens = TB_TOP_SENS_V
    cz = TB_TOP_BALL_Z
    pcb_s = Part.makeCylinder(TB_SENSOR_D / 2.0, TB_SENSOR_T, V(0.0, v_sens, cz), V(0, 1, 0))
    for sign in (-1, 1):
        ux = sign * (TB_HOLE_SPAN / 2.0)
        pcb_s = pcb_s.cut(Part.makeCylinder(2.06 / 2.0, TB_SENSOR_T + 1.0, V(ux, v_sens - 0.5, cz), V(0, 1, 0)))
    return pcb_s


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
    tb_mounts = tb_mount_frames(outline)
    (_, o_side, a_side), (_, o_top, a_top) = tb_mounts

    tb_base_side_local = build_trackball_base_side_local()
    tb_cup_side_local = build_trackball_cup_side_local()
    tb_side_sensor_local = build_side_sensor_pcb_local()
    side_ball_c, _, _ = side_sensor_frame()
    tb_side_ball_local = Part.makeSphere(TB_BALL_R, side_ball_c)

    tb_base_top_local = build_trackball_base_top_local()
    tb_cup_top_local = build_trackball_cup_top_local()
    tb_top_sensor_local = build_top_sensor_pcb_local()
    tb_top_ball_local = Part.makeSphere(TB_BALL_R, V(0.0, TB_TOP_BALL_V, TB_TOP_BALL_Z))

    parts = {
        "case": build_case(outline, holes, frames, tb_mounts),
        "plate-mx": build_plate("mx", outline, switches, holes, diodes),
        "plate-choc": build_plate("choc", outline, switches, holes, diodes),
        "bezel-mx": build_bezel("mx", outline, frames),
        "bezel-choc": build_bezel("choc", outline, frames),
        "trackball-base": place_local(tb_base_side_local, o_side, a_side),
        "trackball-cup-side": place_local(tb_cup_side_local, o_side, a_side),
        "trackball-base-top": place_local(tb_base_top_local, o_top, a_top),
        "trackball-cup-top": place_local(tb_cup_top_local, o_top, a_top),
    }
    doc = App.newDocument("min34_v5")
    doc.addObject("Part::Feature", "pcb").Shape = pcb_solid(outline, board)
    # Reference 32 mm sensor PCB + 34 mm ball at elevated inner-side mount and rear-sensor top mount.
    doc.addObject("Part::Feature", "tb_sensor_pcb").Shape = place_local(tb_side_sensor_local, o_side, a_side)
    doc.addObject("Part::Feature", "tb_ball_34mm").Shape = place_local(tb_side_ball_local, o_side, a_side)
    doc.addObject("Part::Feature", "tb_top_sensor_ref").Shape = place_local(tb_top_sensor_local, o_top, a_top)
    doc.addObject("Part::Feature", "tb_top_ball_ref").Shape = place_local(tb_top_ball_local, o_top, a_top)
    for name, shape in parts.items():
        doc.addObject("Part::Feature", name.replace("-", "_")).Shape = shape
        export_stl(shape, f"{name}-right.stl")
        export_stl(mirrored(shape), f"{name}-left.stl")
    doc.recompute()
    doc.saveAs(os.path.join(HERE, "min34_v5.FCStd"))
    return parts


main()
