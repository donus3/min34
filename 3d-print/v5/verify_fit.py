"""Check that min34_v5 screw-free parts fit the board and each other. Run after gen_case.py with freecadcmd.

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
bezels = {"mx": doc.getObject("bezel_mx").Shape, "choc": doc.getObject("bezel_choc").Shape}
frames = g.latch_frames(outline)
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


# Envelopes of real parts (mm). Hotswap sockets are 1.85 tall, MX lower housing 14 wide.
sockets = [prism(pad_points(s, "B"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
# The left half is the same PCB flipped, with sockets soldered on F; its case is the mirror, so check F pads here.
sockets_left_half = [prism(pad_points(s, "F"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
diode_env = [prism(pad_points(d, "F"), 0.2, g.PCB_TOP, g.PCB_TOP + 1.35) for d in diodes]
# Reversible nRF52840 ProMicro (U1) combined F+B body envelope + both F and B USB-C cable plugs (13 mm wide).
promicro = g.box_xy(94.28, 52.74, 114.77, 88.15, g.PCB_TOP, g.PCB_TOP + 12.0)
usb_plug_f = g.box_xy(105.77 - 6.5, 40.0, 105.77 + 6.5, 55.5, g.PCB_TOP + 0.5, g.PCB_TOP + 12.0)
usb_plug_b = g.box_xy(103.23 - 6.5, 40.0, 103.23 + 6.5, 54.0, g.PCB_TOP + 0.5, g.PCB_TOP + 12.0)
# Reversible MJ-4PP-9 TRRS jack (J1, 5 mm tall) + 8.0 mm diameter TRRS plugs on both F (y=93.0) and B (y=94.75).
trrs_jack = g.box_xy(87.8, 89.9, 102.5, 97.9, g.PCB_TOP, g.PCB_TOP + 5.0)
trrs_plug_f = Part.makeCylinder(4.0, 22.0, g.kicad_to_cad(72.0, 93.0) + V(0, 0, g.PCB_TOP + 2.5), V(1, 0, 0))
trrs_plug_b = Part.makeCylinder(4.0, 22.0, g.kicad_to_cad(72.0, 94.75) + V(0, 0, g.PCB_TOP + 2.5), V(1, 0, 0))
# Repositioned J2 (6-pin trackball header), J3 (reversible side-entry battery JST PH), and side-edge SW_POWER.
header_j2 = g.box_xy(97.20, 107.41, 113.50, 111.00, g.PCB_TOP, g.PCB_TOP + 11.0)
battery_j3_bot = g.box_xy(102.03, 97.72, 110.97, 106.38, g.PCB_BOTTOM - 5.0, g.PCB_BOTTOM)
power_switch = g.box_xy(90.35, 100.20, 94.40, 107.40, g.PCB_TOP, g.PCB_TOP + 1.8)
power_switch_bot = g.box_xy(90.35, 100.20, 94.40, 107.40, g.PCB_BOTTOM - 1.8, g.PCB_BOTTOM)
power_slider = g.box_xy(80.0, 101.55, 90.50, 106.05, g.PCB_BOTTOM - 1.4, g.PCB_TOP + 1.6)

check("case does not touch the PCB", overlap(case, pcb) < 1e-6)
check("case clears hotswap sockets", sum(overlap(case, s) for s in sockets) < 1e-6)
check("mirrored case clears left-half sockets", sum(overlap(case, s) for s in sockets_left_half) < 1e-6)
check("case clears underside battery JST PH (J3)", overlap(case, battery_j3_bot) < 1e-6)
check("USB-C plug path (both F & B ProMicro) is open in case", overlap(case, usb_plug_f) + overlap(case, usb_plug_b) < 1e-6)
check("TRRS jack & 8 mm plug (both F & B J1) clear case",
      overlap(case, trrs_jack) + overlap(case, trrs_plug_f) + overlap(case, trrs_plug_b) < 1e-6)
check("side power switch body & slider access (both F & B) clear case",
      overlap(case, power_switch) + overlap(case, power_switch_bot) + overlap(case, power_slider) < 1e-6)
check("wall stands between USB, TRRS, PWR, and wire openings",
      case.isInside(g.kicad_to_cad(83.5, 75.0) + V(0, 0, g.PCB_TOP), 1e-4, True)
      and case.isInside(g.kicad_to_cad(83.5, 100.2) + V(0, 0, g.PCB_TOP), 1e-4, True)
      and case.isInside(g.kicad_to_cad(83.5, 107.4) + V(0, 0, g.PCB_TOP), 1e-4, True))
check("PCB inside the case cavity", overlap(pcb, g.slab(outline, g.WALL_IN, g.FLOOR, g.CASE_WALL_TOP)) > pcb.Volume - 1e-3)

for kind, plate in plates.items():
    p = g.PLATES[kind]
    bezel = bezels[kind]
    top = g.PCB_TOP + p["top"]
    housings = [g.square(s["x"], s["y"], s["rot"], p["cutout"] - 0.1, g.PCB_TOP, top) for s in switches]
    keycaps = [g.square(s["x"], s["y"], s["rot"], 18.0, top + 1.0, top + 12) for s in switches]
    check(f"{kind}: plate valid solid", plate.isValid() and len(plate.Solids) == 1, f"{len(plate.Solids)} solid(s)")
    check(f"{kind}: bezel valid solid", bezel.isValid() and len(bezel.Solids) == 1, f"{len(bezel.Solids)} solid(s)")
    check(f"{kind}: plate does not touch the PCB", overlap(plate, pcb) < 1e-6)
    check(f"{kind}: plate does not touch the case", overlap(plate, case) < 1e-6)
    check(f"{kind}: bezel does not touch the PCB", overlap(bezel, pcb) < 1e-6)
    check(f"{kind}: bezel does not touch the plate", overlap(bezel, plate) < 1e-6)
    check(f"{kind}: bezel does not touch the case", overlap(bezel, case) < 1e-6)
    check(f"{kind}: bezel clears ProMicro, J1 TRRS + plugs, J2, power switch + slider, USB plugs",
          overlap(bezel, promicro) + overlap(bezel, trrs_jack) + overlap(bezel, trrs_plug_f) + overlap(bezel, trrs_plug_b)
          + overlap(bezel, header_j2) + overlap(bezel, power_switch) + overlap(bezel, power_slider)
          + overlap(bezel, usb_plug_f) + overlap(bezel, usb_plug_b) < 1e-6)
    check(f"{kind}: switch housings pass the cutouts", sum(overlap(plate, h) for h in housings) < 1e-6)
    check(f"{kind}: plate clears diodes", sum(overlap(plate, d) for d in diode_env) < 1e-6)
    check(f"{kind}: plate clears ProMicro, J1 TRRS, J2, power switch",
          overlap(plate, promicro) + overlap(plate, trrs_jack) + overlap(plate, header_j2) + overlap(plate, power_switch) < 1e-6)
    check(f"{kind}: keycaps clear case and bezel", sum(overlap(case, k) + overlap(bezel, k) for k in keycaps) < 1e-6)
    edge_angles = []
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
        check(f"{kind}: {ref} alignment pocket seated on PCB with closed top",
              not inside(0, g.PCB_TOP + 0.5) and inside(g.PIN_CLEAR_R + 0.5, g.PCB_TOP + 0.5) and inside(0, top - 0.1))

    # Check bezel clamps plate flange and left PCB edge, under-TRRS bridge seats cleanly, and all 4 latches lock.
    check(f"{kind}: bezel clamps plate flange",
          bezel.isInside(g.kicad_to_cad(160.0, 50.3) + V(0, 0, top + g.BEZEL_CLEAR + 0.5), 1e-4, True))
    check(f"{kind}: bezel holds left PCB edge",
          bezel.isInside(g.kicad_to_cad(90.3, 73.7) + V(0, 0, g.PCB_TOP + 0.5), 1e-4, True))
    check(f"{kind}: under-TRRS bezel bridge is solid and clear of case notch",
          bezel.isInside(g.kicad_to_cad(84.5, 94.0) + V(0, 0, 7.9), 1e-4, True)
          and not case.isInside(g.kicad_to_cad(84.5, 94.0) + V(0, 0, 7.9), 1e-4, True))
    tooth_mask_b = g.box_uvz(g.TOOTH_U0 - 0.5, g.TOOTH_U1 + 0.5, g.SKIRT_OUT + 0.02, g.TOOTH_OUT + 0.5, g.TOOTH_Z0 - 0.5, g.TOOTH_Z3 + 0.5)
    bezel_rigid = bezel
    for origin, angle in frames:
        bezel_rigid = bezel_rigid.cut(g.place_local(tooth_mask_b, origin, angle))
    check(f"{kind}: bezel slides vertically into case without rigid interference",
          all(overlap(bezel_rigid.translated(V(0, 0, dz)), case) < 1e-6 for dz in (0.5, 2.0, 4.0, 6.0)))
    for i, (origin, angle) in enumerate(frames, 1):
        pt_tooth = g.place_local(Part.Vertex(V((g.TOOTH_U0 + g.TOOTH_U1) / 2, g.TOOTH_OUT - 0.1, (g.TOOTH_Z1 + g.TOOTH_Z2) / 2)), origin, angle).Point
        pt_roof = g.place_local(Part.Vertex(V((g.TOOTH_U0 + g.TOOTH_U1) / 2, g.TOOTH_OUT - 0.1, g.TOOTH_Z3 + 0.3)), origin, angle).Point
        pt_outer_gap = g.place_local(Part.Vertex(V(0.0, (g.SKIRT_OUT + g.OUTER_SLOT_OUT) / 2, g.CASE_WALL_TOP + 1.0)), origin, angle).Point
        pt_tip_free = g.place_local(Part.Vertex(V(g.LATCH_LEN / 2 + g.TIP_GAP / 2, g.SKIRT_OUT - g.BEAM_T / 2, g.CASE_WALL_TOP + 1.0)), origin, angle).Point
        pt_tip_skirt = g.place_local(Part.Vertex(V(g.LATCH_LEN / 2 + g.TIP_GAP / 2, g.SKIRT_OUT - g.BEAM_T / 2, 9.0)), origin, angle).Point
        check(f"{kind}: latch {i} free XY-flex cantilever locked under case catch",
              bezel.isInside(pt_tooth, 1e-4, True)
              and not case.isInside(pt_tooth, 1e-4, True)
              and case.isInside(pt_roof, 1e-4, True)
              and not bezel.isInside(pt_outer_gap, 1e-4, True)
              and not bezel.isInside(pt_tip_free, 1e-4, True)
              and not bezel.isInside(pt_tip_skirt, 1e-4, True))
    pry_ok = all(
        not bezel.isInside(g.place_local(Part.Vertex(V(0.0, g.WALL_OUT - 0.3, g.CASE_WALL_TOP + 0.3)), o, a).Point, 1e-4, True)
        and bezel.isInside(g.place_local(Part.Vertex(V(0.0, g.WALL_OUT - g.PRY_NOTCH_D - 0.5, g.CASE_WALL_TOP + 0.3)), o, a).Point, 1e-4, True)
        for o, a in g.bezel_pry_frames(outline)
    )
    check(f"{kind}: bezel has outer fingernail pry notches at seam", pry_ok)

p_holes = g.plate_holes(holes)
for ref, (x, y) in holes.items():
    c = g.kicad_to_cad(x, y)
    pin_top = g.PIN_PLATE_Z if ref in p_holes else g.PIN_PCB_Z
    check(f"case: {ref} boss holds PCB with alignment pin",
          case.isInside(V(c.x + g.BOSS_R - 0.3, c.y, g.PCB_BOTTOM - 0.05), 1e-4, True)
          and case.isInside(V(c.x, c.y, pin_top - 0.1), 1e-4, True)
          and not pcb.isInside(V(c.x, c.y, g.PCB_TOP - 0.5), 1e-4, True))

check("case valid solid", case.isValid() and len(case.Solids) == 1, f"{len(case.Solids)} solid(s)")

# Plugin 34 mm trackball shell checks (dual-rail 2-connector joint at BOTH inner-side & tilted top mounts).
tb_mounts = g.tb_mount_frames(outline)
(_, o_side, a_side), (_, o_top, a_top) = tb_mounts
tb_base_side = doc.getObject("trackball_base").Shape
tb_cup_side = doc.getObject("trackball_cup_side").Shape
tb_side_sensor = doc.getObject("tb_sensor_pcb").Shape
tb_side_ball = doc.getObject("tb_ball_34mm").Shape

tb_base_top = doc.getObject("trackball_base_top").Shape
tb_cup_top = doc.getObject("trackball_cup_top").Shape
tb_top_sensor = doc.getObject("tb_top_sensor_ref").Shape
tb_top_ball = doc.getObject("tb_top_ball_ref").Shape

tb_base_side_local = g.build_trackball_base_side_local()
tb_cup_side_local = g.build_trackball_cup_side_local()
side_ball_c_local, side_sens_o, side_sens_a = g.side_sensor_frame()
tb_side_ball_local = Part.makeSphere(g.TB_BALL_R, side_ball_c_local)

tb_base_top_local = g.build_trackball_base_top_local()
tb_cup_top_local = g.build_trackball_cup_top_local()
top_ball_c_local = V(0.0, g.TB_TOP_BALL_V, g.TB_TOP_BALL_Z)
tb_top_ball_local = Part.makeSphere(g.TB_BALL_R, top_ball_c_local)

check("trackball-base (side) valid solid", tb_base_side.isValid() and len(tb_base_side.Solids) == 1, f"{len(tb_base_side.Solids)} solid(s)")
check("trackball-cup-side valid solid", tb_cup_side.isValid() and len(tb_cup_side.Solids) == 1, f"{len(tb_cup_side.Solids)} solid(s)")
check("trackball-base-top valid solid", tb_base_top.isValid() and len(tb_base_top.Solids) == 1, f"{len(tb_base_top.Solids)} solid(s)")
check("trackball-cup-top valid solid", tb_cup_top.isValid() and len(tb_cup_top.Solids) == 1, f"{len(tb_cup_top.Solids)} solid(s)")

check("side trackball-base clears case, bezels, ProMicro, TRRS+plugs, SW_POWER+slider, J2, and USB-C",
      overlap(tb_base_side, case) + overlap(tb_base_side, bezels["mx"]) + overlap(tb_base_side, bezels["choc"])
      + overlap(tb_base_side, promicro) + overlap(tb_base_side, trrs_jack) + overlap(tb_base_side, trrs_plug_f)
      + overlap(tb_base_side, trrs_plug_b) + overlap(tb_base_side, header_j2) + overlap(tb_base_side, power_switch)
      + overlap(tb_base_side, power_switch_bot) + overlap(tb_base_side, power_slider)
      + overlap(tb_base_side, usb_plug_f) + overlap(tb_base_side, usb_plug_b) < 1e-6)
check("side trackball-cup clears case, bezels, trackball-base, ProMicro, TRRS+plugs, SW_POWER+slider, J2, and USB-C",
      overlap(tb_cup_side, case) + overlap(tb_cup_side, bezels["mx"]) + overlap(tb_cup_side, bezels["choc"])
      + overlap(tb_cup_side, tb_base_side) + overlap(tb_cup_side, promicro) + overlap(tb_cup_side, trrs_jack)
      + overlap(tb_cup_side, trrs_plug_f) + overlap(tb_cup_side, trrs_plug_b) + overlap(tb_cup_side, header_j2)
      + overlap(tb_cup_side, power_switch) + overlap(tb_cup_side, power_switch_bot) + overlap(tb_cup_side, power_slider)
      + overlap(tb_cup_side, usb_plug_f) + overlap(tb_cup_side, usb_plug_b) < 1e-6)
check("side 32 mm sensor PCB clears trackball-base and trackball-cup-side",
      overlap(tb_side_sensor, tb_base_side) + overlap(tb_side_sensor, tb_cup_side) < 1e-6)
check("trackball-base-top clears case, bezels, and USB-C plugs",
      overlap(tb_base_top, case) + overlap(tb_base_top, bezels["mx"]) + overlap(tb_base_top, bezels["choc"])
      + overlap(tb_base_top, usb_plug_f) + overlap(tb_base_top, usb_plug_b) < 1e-6)
check("top trackball-cup-top clears case, bezels, trackball-base-top, and USB-C plugs",
      overlap(tb_cup_top, case) + overlap(tb_cup_top, bezels["mx"]) + overlap(tb_cup_top, bezels["choc"])
      + overlap(tb_cup_top, tb_base_top) + overlap(tb_cup_top, usb_plug_f) + overlap(tb_cup_top, usb_plug_b) < 1e-6)
check("top 32 mm sensor PCB clears trackball-base-top and trackball-cup-top",
      overlap(tb_top_sensor, tb_base_top) + overlap(tb_top_sensor, tb_cup_top) < 1e-6)
check("34 mm ball clears trackball-cup cavity (side and top)",
      overlap(tb_side_ball, tb_cup_side) + overlap(tb_top_ball, tb_cup_top) < 1e-6)

# Check 3 x 3.0 mm gravity-aligned ceramic bearings seat accurately in pockets on BOTH top cup and side cup.
elev = math.radians(g.TB_BEARING_ELEV)
bearing_ok = True
for az_deg in (30.0, 150.0, 270.0):
    az = math.radians(az_deg)
    dir_v = V(math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), -math.sin(elev))
    b_center = top_ball_c_local + dir_v * (g.TB_BALL_R + g.TB_BEARING_D / 2.0)
    b_sphere = Part.makeSphere(g.TB_BEARING_D / 2.0 - 0.01, b_center)
    b_stop = b_center + dir_v * 2.1
    up_tan = V(math.sin(elev) * math.cos(az), math.sin(elev) * math.sin(az), math.cos(elev))
    b_lip = b_center + up_tan * 2.0
    if overlap(b_sphere, tb_cup_top_local) >= 1e-6 or not tb_cup_top_local.isInside(b_stop, 1e-4, True) or not tb_cup_top_local.isInside(b_lip, 1e-4, True):
        bearing_ok = False
check("3 x 3.0 mm gravity-aligned ceramic bearings seat cleanly in top cup blind pockets", bearing_ok)

side_bearing_ok = True
for az_cad in (70.0, 190.0, 310.0):
    az = math.radians(az_cad)
    dir_v = V(math.cos(elev) * math.sin(az), -math.cos(elev) * math.cos(az), -math.sin(elev))
    b_center = side_ball_c_local + dir_v * (g.TB_BALL_R + g.TB_BEARING_D / 2.0)
    b_sphere = Part.makeSphere(g.TB_BEARING_D / 2.0 - 0.01, b_center)
    if overlap(b_sphere, tb_cup_side_local) >= 1e-6:
        side_bearing_ok = False
check("3 x 3.0 mm gravity-aligned ceramic bearings seat cleanly in side cup pockets", side_bearing_ok)

# Check ball retention lip (< 17.0 mm radius at oblique rim) + bottom push-out hole on top cup and side cup.
ar_top = math.radians(g.TB_TOP_OPEN_TILT)
n_open_top = V(0.0, -math.sin(ar_top), math.cos(ar_top)).normalize()
rot_open_top = App.Rotation(V(0, 0, 1), n_open_top)
top_ret_ok = True
for a_deg in (0.0, 45.0, 90.0, 135.0, 180.0):
    p_in = top_ball_c_local + rot_open_top.multVec(V(math.cos(math.radians(a_deg)) * 16.80, math.sin(math.radians(a_deg)) * 16.80, 3.25))
    p_lip = top_ball_c_local + rot_open_top.multVec(V(math.cos(math.radians(a_deg)) * 16.95, math.sin(math.radians(a_deg)) * 16.95, 3.25))
    if tb_cup_top_local.isInside(p_in, 1e-4, True) or not tb_cup_top_local.isInside(p_lip, 1e-4, True):
        top_ret_ok = False
p_scoop = top_ball_c_local + rot_open_top.multVec(V(0.0, -17.45, 3.25))
if tb_cup_top_local.isInside(p_scoop, 1e-4, True):
    top_ret_ok = False
check("34 mm ball retained by sculpted top cup oblique rim (< 34.0 mm ID) with front finger scoop", top_ret_ok)
check("top cup has 12 mm bottom finger push-out / drain hole and flat print bottom",
      not tb_cup_top_local.isInside(V(0.0, g.TB_TOP_BALL_V, g.TB_TOP_CUP_Z0 + 0.5), 1e-4, True)
      and tb_cup_top_local.isInside(V(7.2, g.TB_TOP_BALL_V, g.TB_TOP_CUP_Z0 + 0.5), 1e-4, True)
      and abs(tb_cup_top_local.optimalBoundingBox().ZMin - g.TB_TOP_CUP_Z0) < 1e-4)

yr = math.radians(g.TB_SIDE_YAW)
s_dir_loc = V(math.sin(yr), math.cos(yr), 0.0)
ar = math.radians(g.TB_SIDE_OPEN_TILT)
n_open_loc = V(-s_dir_loc.x * math.sin(ar), -s_dir_loc.y * math.sin(ar), math.cos(ar)).normalize()
rot_open = App.Rotation(V(0, 0, 1), n_open_loc)
side_ret_ok = True
for a_deg in (0.0, 90.0, 135.0, 180.0, 270.0, 315.0):
    p_in = side_ball_c_local + rot_open.multVec(V(math.cos(math.radians(a_deg)) * 16.95, math.sin(math.radians(a_deg)) * 16.95, 3.25))
    p_wall = side_ball_c_local + rot_open.multVec(V(math.cos(math.radians(a_deg)) * 17.45, math.sin(math.radians(a_deg)) * 17.45, 3.25))
    if tb_cup_side_local.isInside(p_in, 1e-4, True) or not tb_cup_side_local.isInside(p_wall, 1e-4, True):
        side_ret_ok = False
check("34 mm ball retained by sculpted side cup oblique rim (< 34.0 mm ID)", side_ret_ok)

# Check sensor PCB solder relief & solid housing back on BOTH side base and top rear tower base.
side_s_pt = lambda p: g.place_local(Part.Vertex(p), side_sens_o, side_sens_a).Point
cz = g.TB_SIDE_BALL_Z
check("side sensor PCB has back solder clearance, rim seat, and solid housing back",
      not tb_base_side_local.isInside(side_s_pt(V(0.0, g.TB_SENSOR_T + 0.8, cz)), 1e-4, True)
      and tb_base_side_local.isInside(side_s_pt(V(0.0, 6.7, cz)), 1e-4, True)
      and tb_base_side_local.isInside(side_s_pt(V(14.0, g.TB_SENSOR_T + 0.5, cz)), 1e-4, True)
      and tb_base_side_local.isInside(side_s_pt(V(-14.0, g.TB_SENSOR_T + 0.5, cz)), 1e-4, True))

cz_top = g.TB_TOP_BALL_Z
lz_top = g.TB_TOP_LATCH_Z
v_sens = g.TB_TOP_SENS_V
check("top sensor PCB has back solder clearance, rim seat, and solid housing back",
      not tb_base_top_local.isInside(V(0.0, v_sens + g.TB_SENSOR_T + 0.8, cz_top), 1e-4, True)
      and tb_base_top_local.isInside(V(0.0, v_sens + 7.2, cz_top), 1e-4, True)
      and tb_base_top_local.isInside(V(14.0, v_sens + g.TB_SENSOR_T + 0.5, cz_top), 1e-4, True)
      and tb_base_top_local.isInside(V(-14.0, v_sens + g.TB_SENSOR_T + 0.5, cz_top), 1e-4, True))

# Check side tower <-> side cup dual vertical Z-cantilever latches & vertical slide-in dovetail joint.
t_beam_mid = (g.TB_TOWER_BEAM_U0 + g.TB_TOWER_BEAM_U1) * 0.5
t_in_slot = g.TB_TOWER_BEAM_U0 - g.TB_TOWER_SIDE_GAP * 0.5
t_out_slot = g.TB_TOWER_BEAM_U1 + g.TB_TOWER_SIDE_GAP * 0.5
n_beam_mid = g.TB_SIDE_DOV_DEPTH + 0.20 + g.TB_TOWER_BEAM_T * 0.5
n_slot_mid = g.TB_SIDE_DOV_DEPTH + 0.20 + g.TB_TOWER_BEAM_T + g.TB_TOWER_SLOT_GAP * 0.5
for i, sign in enumerate((-1, 1), 1):
    pt_root = side_s_pt(V(sign * t_beam_mid, n_beam_mid, g.TB_SIDE_TOWER_Z0 + 0.25))
    pt_beam = side_s_pt(V(sign * t_beam_mid, n_beam_mid, cz))
    pt_tab = side_s_pt(V(sign * t_beam_mid, n_beam_mid, g.TB_SIDE_TOWER_Z1 + g.TB_TOWER_TAB_H * 0.5))
    pt_slot_back = side_s_pt(V(sign * t_beam_mid, n_slot_mid, cz))
    pt_slot_in = side_s_pt(V(sign * t_in_slot, n_beam_mid, cz))
    pt_slot_out = side_s_pt(V(sign * t_out_slot, n_beam_mid, cz))
    pt_tooth = side_s_pt(V(sign * t_beam_mid, g.TB_SIDE_DOV_DEPTH - 0.20, cz))
    pt_catch_roof = side_s_pt(V(sign * t_beam_mid, g.TB_SIDE_DOV_DEPTH - 0.20, cz + 3.0))
    check(f"side trackball tower latch {i} free vertical Z-cantilever locked in cup dovetail catch",
          tb_base_side_local.isInside(pt_root, 1e-4, True)
          and tb_base_side_local.isInside(pt_beam, 1e-4, True)
          and tb_base_side_local.isInside(pt_tab, 1e-4, True)
          and not tb_base_side_local.isInside(pt_slot_back, 1e-4, True)
          and not tb_base_side_local.isInside(pt_slot_in, 1e-4, True)
          and not tb_base_side_local.isInside(pt_slot_out, 1e-4, True)
          and tb_base_side_local.isInside(pt_tooth, 1e-4, True)
          and not tb_cup_side_local.isInside(pt_tooth, 1e-4, True)
          and tb_cup_side_local.isInside(pt_catch_roof, 1e-4, True))

# Check top tower <-> trackball-cup-top dual vertical Z-cantilever latches & vertical slide-in dovetail joint.
for i, sign in enumerate((-1, 1), 1):
    pt_root = V(sign * t_beam_mid, v_sens + n_beam_mid, 11.0)
    pt_beam = V(sign * t_beam_mid, v_sens + n_beam_mid, lz_top)
    pt_tab = V(sign * t_beam_mid, v_sens + n_beam_mid, g.TB_TOP_TOWER_Z1 + g.TB_TOWER_TAB_H * 0.5)
    pt_slot_back = V(sign * t_beam_mid, v_sens + n_slot_mid, lz_top)
    pt_slot_in = V(sign * t_in_slot, v_sens + n_beam_mid, lz_top)
    pt_slot_out = V(sign * t_out_slot, v_sens + n_beam_mid, lz_top)
    pt_tooth = V(sign * t_beam_mid, v_sens + g.TB_SIDE_DOV_DEPTH - 0.20, lz_top)
    pt_catch_roof = V(sign * t_beam_mid, v_sens + g.TB_SIDE_DOV_DEPTH - 0.20, lz_top + 3.0)
    check(f"top trackball tower latch {i} free vertical Z-cantilever locked in cup dovetail catch",
          tb_base_top_local.isInside(pt_root, 1e-4, True)
          and tb_base_top_local.isInside(pt_beam, 1e-4, True)
          and tb_base_top_local.isInside(pt_tab, 1e-4, True)
          and not tb_base_top_local.isInside(pt_slot_back, 1e-4, True)
          and not tb_base_top_local.isInside(pt_slot_in, 1e-4, True)
          and not tb_base_top_local.isInside(pt_slot_out, 1e-4, True)
          and tb_base_top_local.isInside(pt_tooth, 1e-4, True)
          and not tb_cup_top_local.isInside(pt_tooth, 1e-4, True)
          and tb_cup_top_local.isInside(pt_catch_roof, 1e-4, True))

# Check dual-rail (2-connector) dock joint on BOTH mounts (upper-left inner-side + tilted top index/middle):
slot_front_v = g.TB_RAIL_DEPTH + 0.20
beam_v0 = slot_front_v + g.TB_LATCH_FRONT_GAP
tooth_mask_local = g.box_uvz(-g.TB_LATCH_TOOTH_U1 - 0.5, g.TB_LATCH_TOOTH_U1 + 0.5, 1.4, beam_v0 - 0.02, 3.2, 7.5)
tb_base_side_rigid_local = tb_base_side_local.cut(tooth_mask_local)
tb_base_top_rigid_local = tb_base_top_local.cut(tooth_mask_local)
m_case, m_bmx = map(g.mirrored, (case, bezels["mx"]))

for label, origin, angle in tb_mounts:
    if label == "side":
        b_loc, b_rig_loc, c_loc, ball_loc = tb_base_side_local, tb_base_side_rigid_local, tb_cup_side_local, tb_side_ball_local
    else:
        b_loc, b_rig_loc, c_loc, ball_loc = tb_base_top_local, tb_base_top_rigid_local, tb_cup_top_local, tb_top_ball_local

    mb = g.place_local(b_loc, origin, angle)
    mc = g.place_local(c_loc, origin, angle)
    mball = g.place_local(ball_loc, origin, angle)
    mb_rigid = g.place_local(b_rig_loc, origin, angle)
    pt = lambda p: g.place_local(Part.Vertex(p), origin, angle).Point

    check(f"[{label}] trackball-base and cup clear case and bezels",
          overlap(mb, case) + overlap(mb, bezels["mx"]) + overlap(mb, bezels["choc"])
          + overlap(mc, case) + overlap(mc, bezels["mx"]) + overlap(mc, bezels["choc"]) < 1e-6)
    check(f"[{label}] trackball-base sits flush on desk (z=0) and bridges over BOTH rail tops",
          abs(mb.optimalBoundingBox().ZMin - 0.0) < 1e-4
          and all(
              mb.isInside(pt(V(u_c, 1.1, g.TB_RAIL_Z1 + 0.8)), 1e-4, True)
              and not case.isInside(pt(V(u_c, 1.1, g.TB_RAIL_Z1 + 0.8)), 1e-4, True)
              for u_c in (-g.TB_RAIL_OFFSET, g.TB_RAIL_OFFSET)
          ))
    check(f"[{label}] BOTH dovetail rails captured laterally without pullout",
          all(
              case.isInside(pt(V(u_c - g.TB_RAIL_HW_TIP + 0.7, g.TB_RAIL_DEPTH - 0.4, 7.0)), 1e-4, True)
              and case.isInside(pt(V(u_c + g.TB_RAIL_HW_TIP - 0.7, g.TB_RAIL_DEPTH - 0.4, 7.0)), 1e-4, True)
              and mb.isInside(pt(V(u_c - g.TB_RAIL_HW_TIP - 0.8, g.TB_RAIL_DEPTH - 0.4, 7.0)), 1e-4, True)
              and mb.isInside(pt(V(u_c + g.TB_RAIL_HW_TIP + 0.8, g.TB_RAIL_DEPTH - 0.4, 7.0)), 1e-4, True)
              for u_c in (-g.TB_RAIL_OFFSET, g.TB_RAIL_OFFSET)
          ))
    front_gap_v_mid = slot_front_v + g.TB_LATCH_FRONT_GAP * 0.5
    beam_v_mid = beam_v0 + g.TB_LATCH_BEAM_T * 0.5
    slot_v_mid = beam_v0 + g.TB_LATCH_BEAM_T + g.TB_LATCH_SLOT_GAP * 0.5
    tooth_u_mid = (g.TB_LATCH_TOOTH_U0 + g.TB_LATCH_TOOTH_U1) * 0.5
    latches_ok = all(
        mb.isInside(pt(V(0.0, beam_v_mid, 5.4)), 1e-4, True)
        and mb.isInside(pt(V(s * tooth_u_mid, beam_v_mid, 5.4)), 1e-4, True)
        and not mb.isInside(pt(V(s * 2.8, front_gap_v_mid, 5.4)), 1e-4, True)
        and not mb.isInside(pt(V(s * tooth_u_mid, slot_v_mid, 5.4)), 1e-4, True)
        and not mb.isInside(pt(V(s * (g.TB_LATCH_TIP_U + 0.45), beam_v_mid, 5.4)), 1e-4, True)
        and mb.isInside(pt(V(s * (g.TB_LATCH_TIP_U - 2.0), beam_v_mid, g.TB_DOCK_Z1 + g.TB_LATCH_TAB_H * 0.5)), 1e-4, True)
        and not mb.isInside(pt(V(s * (g.TB_LATCH_TIP_U - 2.0), slot_v_mid + 1.0, g.TB_DOCK_Z1 + g.TB_LATCH_TAB_H * 0.5)), 1e-4, True)
        and mb.isInside(pt(V(s * tooth_u_mid, g.TB_RAIL_DEPTH - 0.20, 5.4)), 1e-4, True)
        and not case.isInside(pt(V(s * tooth_u_mid, g.TB_RAIL_DEPTH - 0.20, 5.4)), 1e-4, True)
        and case.isInside(pt(V(s * tooth_u_mid, g.TB_RAIL_DEPTH - 0.20, 7.0)), 1e-4, True)
        for s in (-1, 1)
    )
    check(f"[{label}] BOTH dock XY-flex cantilever latches free, accessible, and locked under rail catches", latches_ok)
    slide_ok = all(
        overlap(mb_rigid.translated(V(0, 0, dz)), case) < 1e-6
        and overlap(mb_rigid.translated(V(0, 0, dz)), bezels["mx"]) < 1e-6
        and overlap(mb_rigid.translated(V(0, 0, dz)), bezels["choc"]) < 1e-6
        for dz in (0.5, 2.0, 4.0, 6.0, 8.0, 10.0)
    )
    check(f"[{label}] trackball-base slides vertically onto dual rails without rigid interference", slide_ok)

    # Trace 4.0 mm wire harness from sensor PCB exit to J2 wire port (y=110.75), clearing TRRS, SW_POWER & USB-C.
    if label == "side":
        p_w0_loc = side_s_pt(V(0.0, 3.85, 20.5))
        w_top = pt(side_s_pt(V(0.0, 3.85, cz - 1.0)))
        w_b0 = pt(p_w0_loc)
        w_b1 = pt(V(p_w0_loc.x, 10.5, 12.5))
        w_b2 = pt(V(p_w0_loc.x, 10.5, 6.2))
        w_out = pt(V(-16.5, 10.5, 6.2))
        w_pts = [w_top, w_b0, w_b1, w_b2, w_out, V(72.2, -110.75, 6.2), V(79.0, -110.75, 10.2), V(87.0, -110.75, 10.2)]
    else:
        w_top = pt(V(0.0, v_sens + 4.0, cz_top - 2.0))
        w_bot = pt(V(0.0, v_sens + 4.0, 2.1))
        w_out = pt(V(-g.TB_TOP_TOWER_HW - 3.0, v_sens + 4.0, 2.1))
        w_pts = [
            w_top,
            w_bot,
            w_out,
            V(78.0, 9.0, 2.1),
            V(78.0, -110.75, 6.0),
            V(79.0, -110.75, 10.2),
            V(87.0, -110.75, 10.2),
        ]
    wire_segs = [Part.makeCylinder(2.0, (b - a).Length, a, b - a) for a, b in zip(w_pts, w_pts[1:])]
    wire_joints = [Part.makeSphere(2.0, p) for p in w_pts]
    wire_harness = wire_segs[0]
    for s in wire_segs[1:] + wire_joints:
        wire_harness = wire_harness.fuse(s)
    check(f"[{label}] 4.0 mm wire harness passes cleanly to J2 wire port (clearing TRRS, SW_POWER & USB-C)",
          overlap(wire_harness, mb) + overlap(wire_harness, mc) + overlap(wire_harness, case)
          + overlap(wire_harness, bezels["mx"]) + overlap(wire_harness, bezels["choc"])
          + overlap(wire_harness, trrs_plug_f) + overlap(wire_harness, trrs_plug_b)
          + overlap(wire_harness, power_slider) + overlap(wire_harness, usb_plug_f) + overlap(wire_harness, usb_plug_b) < 1e-6)

    kc_ok = True
    for kind in ("mx", "choc"):
        top = g.PCB_TOP + g.PLATES[kind]["top"]
        kcs = [g.square(s["x"], s["y"], s["rot"], 18.0, top + 1.0, top + 12) for s in switches]
        if sum(overlap(mb, k) + overlap(mc, k) + overlap(mball, k) for k in kcs) >= 1e-6:
            kc_ok = False
    check(f"[{label}] trackball assembly clears all MX and Choc keycaps", kc_ok)

    if label == "top":
        top_min_y_cad = min(mb.optimalBoundingBox().YMin, mc.optimalBoundingBox().YMin, mball.optimalBoundingBox().YMin)
        sw3 = next(s for s in switches if s["ref"] == "SW3")
        sw3_north_y_cad = -(sw3["y"] - 9.0)
        gap_sw3 = top_min_y_cad - sw3_north_y_cad
        check("[top] top-row keycap finger clearance >= 8.5 mm behind SW3",
              gap_sw3 >= 8.5, f"gap {gap_sw3:.2f} mm behind SW3 north edge")

    mmb, mmc = g.mirrored(mb), g.mirrored(mc)
    check(f"[{label}] mirrored left-half trackball assembly fits identically",
          overlap(mmb, m_case) + overlap(mmb, m_bmx) + overlap(mmc, mmb) + overlap(mmc, m_case) < 1e-6)

# Check side cup slides straight down vertically onto side tower without rigid interference.
side_teeth_mask_s = g.box_uvz(-22.0, 22.0, 1.5, g.TB_SIDE_DOV_DEPTH + 0.18, cz - 2.5, cz + 2.5)
tb_base_side_cup_rigid = tb_base_side_local.cut(g.place_local(side_teeth_mask_s, side_sens_o, side_sens_a))
mx_top = g.PCB_TOP + g.PLATES["mx"]["top"]
mx_kcs = [g.square(s["x"], s["y"], s["rot"], 18.0, mx_top + 1.0, mx_top + 12) for s in switches]
slide_side_cup_ok = all(
    overlap(tb_cup_side_local.translated(V(0, 0, dz)), tb_base_side_cup_rigid) < 1e-6
    and overlap(g.place_local(tb_cup_side_local.translated(V(0, 0, dz)), o_side, a_side), case) < 1e-6
    and overlap(g.place_local(tb_cup_side_local.translated(V(0, 0, dz)), o_side, a_side), bezels["mx"]) < 1e-6
    and sum(overlap(g.place_local(tb_cup_side_local.translated(V(0, 0, dz)), o_side, a_side), k) for k in mx_kcs) < 1e-6
    for dz in (0.5, 2.0, 5.0, 10.0, 20.0)
)
check("trackball-cup-side slides vertically onto side trackball-base without interference", slide_side_cup_ok)

# Check top trackball-cup-top slides straight down vertically onto top rear tower without rigid interference.
top_teeth_mask = g.box_uvz(-22.0, 22.0, v_sens + 1.5, v_sens + g.TB_SIDE_DOV_DEPTH + 0.18, lz_top - 2.5, lz_top + 2.5)
tb_base_top_cup_rigid = tb_base_top_local.cut(top_teeth_mask)
slide_top_cup_ok = all(
    overlap(tb_cup_top_local.translated(V(0, 0, dz)), tb_base_top_cup_rigid) < 1e-6
    and overlap(g.place_local(tb_cup_top_local.translated(V(0, 0, dz)), o_top, a_top), case) < 1e-6
    and overlap(g.place_local(tb_cup_top_local.translated(V(0, 0, dz)), o_top, a_top), bezels["mx"]) < 1e-6
    and sum(overlap(g.place_local(tb_cup_top_local.translated(V(0, 0, dz)), o_top, a_top), k) for k in mx_kcs) < 1e-6
    for dz in (0.5, 2.0, 5.0, 10.0, 20.0)
)
check("trackball-cup-top slides vertically onto trackball-base-top without interference", slide_top_cup_ok)

for f in sorted(os.listdir(HERE)):
    if f.endswith(".stl"):
        m = Mesh.Mesh(os.path.join(HERE, f))
        check(f"{f} watertight", m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(), f"{m.CountFacets} facets")

print(f"\n{len(failures)} failure(s)", flush=True)
os._exit(1 if failures else 0)   # freecadcmd drops buffered output on sys.exit
