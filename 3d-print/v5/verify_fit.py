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


# Envelopes of real parts (mm). Hotswap sockets are 1.85 tall, SOD-123 1.35, MX lower housing 14 wide.
sockets = [prism(pad_points(s, "B"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
# The left half is the same PCB flipped, with sockets soldered on F; its case is the mirror, so check F pads here.
sockets_left_half = [prism(pad_points(s, "F"), 0.5, g.PCB_BOTTOM - 1.85, g.PCB_BOTTOM) for s in switches]
diode_env = [prism(pad_points(d, "F"), 0.2, g.PCB_TOP, g.PCB_TOP + 1.35) for d in diodes]
xiao = g.box_xy(92.0, 57.1, 112.8, 81.2, g.PCB_TOP, g.PCB_TOP + 9)
header_j2 = g.box_xy(92.2, 104.2, 108.5, 107.8, g.PCB_TOP, g.PCB_TOP + 11)
power_switch = prism(pad_points(footprint("SW_POWER_F1"), "F", False), 1.0, g.PCB_TOP, g.PCB_TOP + 3)
usb_plug = g.box_xy(96.0, 40.0, 106.0, 59.5, g.PCB_TOP + 0.5, g.PCB_TOP + 9)

check("case does not touch the PCB", overlap(case, pcb) < 1e-6)
check("case clears hotswap sockets", sum(overlap(case, s) for s in sockets) < 1e-6)
check("mirrored case clears left-half sockets", sum(overlap(case, s) for s in sockets_left_half) < 1e-6)
check("USB plug path through the wall is open", overlap(case, usb_plug) < 1e-6)
check("wall stands between the two v4 openings", case.isInside(g.kicad_to_cad(83.5, 75.0) + V(0, 0, g.PCB_TOP), 1e-4, True))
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
    check(f"{kind}: bezel clears Xiao, J2, power switch, USB plug",
          overlap(bezel, xiao) + overlap(bezel, header_j2) + overlap(bezel, power_switch) + overlap(bezel, usb_plug) < 1e-6)
    check(f"{kind}: switch housings pass the cutouts", sum(overlap(plate, h) for h in housings) < 1e-6)
    check(f"{kind}: plate clears diodes", sum(overlap(plate, d) for d in diode_env) < 1e-6)
    check(f"{kind}: plate clears Xiao, J2, power switch", overlap(plate, xiao) + overlap(plate, header_j2) + overlap(plate, power_switch) < 1e-6)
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

    # Check bezel clamps plate flange and left PCB edge, and all 4 latches engage under case catch roofs.
    check(f"{kind}: bezel clamps plate flange",
          bezel.isInside(g.kicad_to_cad(160.0, 50.3) + V(0, 0, top + g.BEZEL_CLEAR + 0.5), 1e-4, True))
    check(f"{kind}: bezel holds left PCB edge",
          bezel.isInside(g.kicad_to_cad(90.3, 73.7) + V(0, 0, g.PCB_TOP + 0.5), 1e-4, True))
    for i, (origin, angle) in enumerate(frames, 1):
        pt_tooth = g.place_local(Part.Vertex(V((g.TOOTH_U0 + g.TOOTH_U1) / 2, g.TOOTH_OUT - 0.1, (g.TOOTH_Z1 + g.TOOTH_Z2) / 2)), origin, angle).Point
        pt_roof = g.place_local(Part.Vertex(V((g.TOOTH_U0 + g.TOOTH_U1) / 2, g.TOOTH_OUT - 0.1, g.TOOTH_Z3 + 0.3)), origin, angle).Point
        check(f"{kind}: latch {i} tooth locked under case catch",
              bezel.isInside(pt_tooth, 1e-4, True) and not case.isInside(pt_tooth, 1e-4, True) and case.isInside(pt_roof, 1e-4, True))

p_holes = g.plate_holes(holes)
for ref, (x, y) in holes.items():
    c = g.kicad_to_cad(x, y)
    pin_top = g.PIN_PLATE_Z if ref in p_holes else g.PIN_PCB_Z
    check(f"case: {ref} boss holds PCB with alignment pin",
          case.isInside(V(c.x + g.BOSS_R - 0.3, c.y, g.PCB_BOTTOM - 0.05), 1e-4, True)
          and case.isInside(V(c.x, c.y, pin_top - 0.1), 1e-4, True)
          and not pcb.isInside(V(c.x, c.y, g.PCB_TOP - 0.5), 1e-4, True))

check("case valid solid", case.isValid() and len(case.Solids) == 1, f"{len(case.Solids)} solid(s)")

# Plugin 34 mm trackball shell checks.
tb_base = doc.getObject("trackball_base").Shape
tb_cup = doc.getObject("trackball_cup").Shape
tb_sensor = doc.getObject("tb_sensor_pcb").Shape
tb_ball = doc.getObject("tb_ball_34mm").Shape
check("trackball-base valid solid", tb_base.isValid() and len(tb_base.Solids) == 1, f"{len(tb_base.Solids)} solid(s)")
check("trackball-cup valid solid", tb_cup.isValid() and len(tb_cup.Solids) == 1, f"{len(tb_cup.Solids)} solid(s)")
check("trackball-base clears case and bezels",
      overlap(tb_base, case) + overlap(tb_base, bezels["mx"]) + overlap(tb_base, bezels["choc"]) < 1e-6)
check("trackball-cup clears case, bezels, and trackball-base",
      overlap(tb_cup, case) + overlap(tb_cup, bezels["mx"]) + overlap(tb_cup, bezels["choc"]) + overlap(tb_cup, tb_base) < 1e-6)
check("32 mm sensor PCB clears trackball-base and trackball-cup",
      overlap(tb_sensor, tb_base) + overlap(tb_sensor, tb_cup) < 1e-6)
check("34 mm ball clears trackball-cup cavity",
      overlap(tb_ball, tb_cup) < 1e-6)

# Check 3 x 3.0 mm ceramic bearings seat accurately in pockets without interference and support the 34 mm ball.
tb_c = g.kicad_to_cad(*g.TB_CENTER)
elev = math.radians(g.TB_BEARING_ELEV)
bearing_ok = True
for k in range(3):
    az = math.radians(k * 120.0 + 30.0)
    dir_v = V(math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), -math.sin(elev))
    b_center = tb_c + V(0, 0, g.TB_BALL_Z) + dir_v * (g.TB_BALL_R + g.TB_BEARING_D / 2.0)
    b_sphere = Part.makeSphere(g.TB_BEARING_D / 2.0 - 0.01, b_center)
    if overlap(b_sphere, tb_cup) >= 1e-6:
        bearing_ok = False
check("3 x 3.0 mm ceramic bearings seat cleanly in cup pockets", bearing_ok)

# Check ball retention lip (< 17.0 mm radius at rim_z) while ball rolls clear of rim.
rim_z = g.TB_BALL_Z + 3.4
ret_ok = all(
    not tb_cup.isInside(tb_c + V(math.cos(math.radians(a)) * 16.95, math.sin(math.radians(a)) * 16.95, rim_z - 0.15), 1e-4, True)
    and tb_cup.isInside(tb_c + V(math.cos(math.radians(a)) * 17.40, math.sin(math.radians(a)) * 17.40, rim_z - 0.15), 1e-4, True)
    for a in (0.0, 90.0, 180.0)
)
check("34 mm ball retained by top cup rim (< 34.0 mm ID)", ret_ok)

# Check sensor PCB underside solder relief and rim support.
check("sensor PCB has under-board solder clearance and rim seat",
      not tb_base.isInside(tb_c + V(0, 0, g.TB_BASE_FLOOR + 0.5), 1e-4, True)
      and tb_base.isInside(tb_c + V(0, 0, g.TB_BASE_FLOOR - 0.3), 1e-4, True)
      and tb_base.isInside(tb_c + V(14.5, 0, g.TB_PCB_Z0 - 0.2), 1e-4, True))

# Check trackball-base <-> trackball-cup XY-flex cantilever latches are free to flex and locked in grooves.
for i, a0 in enumerate(g.tb_latch_angles(), 1):
    ar = math.radians(a0 - 15.0)
    am = math.radians(a0 + 9.0)
    at = math.radians(a0 + 20.0)
    pt_root = tb_c + V(math.cos(ar) * 18.6, math.sin(ar) * 18.6, 5.0)
    pt_slot = tb_c + V(math.cos(am) * 19.7, math.sin(am) * 19.7, 5.0)
    pt_floor_cut = tb_c + V(math.cos(am) * 17.2, math.sin(am) * 17.2, 2.5)
    pt_tip_cut = tb_c + V(math.cos(at) * 18.6, math.sin(at) * 18.6, 5.0)
    pt_t = tb_c + V(math.cos(am) * 17.55, math.sin(am) * 17.55, 7.25)
    pt_r = tb_c + V(math.cos(am) * 17.55, math.sin(am) * 17.55, 8.80)
    check(f"trackball cup latch {i} free cantilever locked in spigot groove",
          tb_base.isInside(pt_root, 1e-4, True)
          and not tb_base.isInside(pt_slot, 1e-4, True)
          and not tb_base.isInside(pt_floor_cut, 1e-4, True)
          and not tb_base.isInside(pt_tip_cut, 1e-4, True)
          and tb_base.isInside(pt_t, 1e-4, True)
          and not tb_cup.isInside(pt_t, 1e-4, True)
          and tb_cup.isInside(pt_r, 1e-4, True))

# Check dovetail dock joint on BOTH mounts (side wall + bottom thumb-cluster edge):
# flush desk seating, top roof stop, parallel flank clearances, free Y-cantilever latch, sliding path, keycaps, wire & mirror.
side_origin = g.kicad_to_cad(*g.TB_RAIL_MOUNTS[0][0])
case_wall_x = 89.8 - g.WALL_OUT
rail_cy = (g.TB_RAIL_Y0 + g.TB_RAIL_Y1) / 2.0
rail_hw_tip = (g.TB_RAIL_Y1 - g.TB_RAIL_Y0) / 2.0
rail_front_x = case_wall_x - g.TB_RAIL_DEPTH
slot_front_x = rail_front_x - 0.20

def mount_xform(obj, target_xy, rot_deg):
    s = obj.copy()
    s.translate(-side_origin)
    s.rotate(V(0, 0, 0), V(0, 0, 1), rot_deg)
    s.translate(g.kicad_to_cad(*target_xy))
    return s

def mount_pt(pt, target_xy, rot_deg):
    d = pt - side_origin
    rad = math.radians(rot_deg)
    c, s = math.cos(rad), math.sin(rad)
    return g.kicad_to_cad(*target_xy) + V(d.x * c - d.y * s, d.x * s + d.y * c, d.z)

tooth_mask = Part.makeBox(2.0, 6.0, 4.0, V(slot_front_x + 0.02, -109.0, 3.5))
tb_base_rigid = tb_base.cut(tooth_mask)
p1 = tb_c + V(math.cos(math.radians(83.0)) * 21.4, math.sin(math.radians(83.0)) * 21.4, 0)
p2 = V(69.5, -92.0, 0)
p3 = V(82.4, -92.0, 0)
m_case, m_bmx = map(g.mirrored, (case, bezels["mx"]))

for label, (m_xy, m_rot) in zip(("side", "bottom-thumb"), g.TB_RAIL_MOUNTS):
    mb = mount_xform(tb_base, m_xy, m_rot)
    mc = mount_xform(tb_cup, m_xy, m_rot)
    mball = mount_xform(tb_ball, m_xy, m_rot)
    mb_rigid = mount_xform(tb_base_rigid, m_xy, m_rot)
    pt = lambda p: mount_pt(p, m_xy, m_rot)

    check(f"[{label}] trackball-base and cup clear case and bezels",
          overlap(mb, case) + overlap(mb, bezels["mx"]) + overlap(mb, bezels["choc"])
          + overlap(mc, case) + overlap(mc, bezels["mx"]) + overlap(mc, bezels["choc"]) < 1e-6)
    check(f"[{label}] trackball-base sits flush on desk (z=0) and bridges over rail top",
          abs(mb.BoundBox.ZMin - 0.0) < 1e-4
          and mb.isInside(pt(V(81.5, -rail_cy, g.TB_RAIL_Z1 + 0.8)), 1e-4, True)
          and not case.isInside(pt(V(81.5, -rail_cy, g.TB_RAIL_Z1 + 0.8)), 1e-4, True))
    check(f"[{label}] dovetail flanks capture rail laterally without pullout",
          case.isInside(pt(V(rail_front_x + 0.5, -rail_cy - rail_hw_tip + 0.8, 7.0)), 1e-4, True)
          and mb.isInside(pt(V(rail_front_x + 0.5, -rail_cy - rail_hw_tip - 0.8, 7.0)), 1e-4, True)
          and mb.isInside(pt(V(rail_front_x + 0.5, -rail_cy + rail_hw_tip + 0.8, 7.0)), 1e-4, True))
    check(f"[{label}] dock XY-flex cantilever latch free and locked under rail catch",
          mb.isInside(pt(V(79.6, -113.5, 5.0)), 1e-4, True)
          and not mb.isInside(pt(V(78.5, -106.0, 5.0)), 1e-4, True)
          and not mb.isInside(pt(V(79.6, -100.2, 5.0)), 1e-4, True)
          and mb.isInside(pt(V(80.7, -rail_cy, 5.0)), 1e-4, True)
          and not case.isInside(pt(V(80.7, -rail_cy, 5.0)), 1e-4, True)
          and case.isInside(pt(V(80.7, -rail_cy, 6.8)), 1e-4, True))
    slide_ok = all(
        overlap(mb_rigid.translated(V(0, 0, dz)), case) < 1e-6
        and overlap(mb_rigid.translated(V(0, 0, dz)), bezels["mx"]) < 1e-6
        and overlap(mb_rigid.translated(V(0, 0, dz)), bezels["choc"]) < 1e-6
        for dz in (0.5, 2.0, 4.0, 6.0, 8.0, 10.0)
    )
    check(f"[{label}] trackball-base slides vertically onto rail without rigid interference", slide_ok)

    w_pts = [
        pt(tb_c + V(math.cos(math.radians(83.0)) * 12.0, math.sin(math.radians(83.0)) * 12.0, 5.6)),
        pt(V(p1.x, p1.y, 5.6)),
        pt(V(p2.x, p2.y, 5.6)),
        pt(V(p3.x, p3.y, 10.2)),
    ]
    if label == "bottom-thumb":
        w_pts.extend([V(82.0, -124.0, 10.2), V(77.5, -106.0, 10.2), V(79.0, -92.0, 10.2)])
    w_pts.append(V(86.0, -92.0, 10.2))
    wire_segs = [Part.makeCylinder(2.0, (b - a).Length, a, b - a) for a, b in zip(w_pts, w_pts[1:])]
    wire_joints = [Part.makeSphere(2.0, p) for p in w_pts]
    wire_harness = wire_segs[0]
    for s in wire_segs[1:] + wire_joints:
        wire_harness = wire_harness.fuse(s)
    check(f"[{label}] 4.0 mm wire harness passes cleanly from sensor PCB into Opening 2",
          overlap(wire_harness, mb) + overlap(wire_harness, mc) + overlap(wire_harness, case)
          + overlap(wire_harness, bezels["mx"]) + overlap(wire_harness, bezels["choc"]) < 1e-6)

    kc_ok = True
    for kind in ("mx", "choc"):
        top = g.PCB_TOP + g.PLATES[kind]["top"]
        kcs = [g.square(s["x"], s["y"], s["rot"], 18.0, top + 1.0, top + 12) for s in switches]
        if sum(overlap(mb, k) + overlap(mc, k) + overlap(mball, k) for k in kcs) >= 1e-6:
            kc_ok = False
    check(f"[{label}] trackball assembly clears all MX and Choc keycaps", kc_ok)

    mmb, mmc = g.mirrored(mb), g.mirrored(mc)
    check(f"[{label}] mirrored left-half trackball assembly fits identically",
          overlap(mmb, m_case) + overlap(mmb, m_bmx) + overlap(mmc, mmb) + overlap(mmc, m_case) < 1e-6)

cup_teeth_mask = Part.makeCylinder(17.95, 4.0, tb_c + V(0, 0, 5.5))
tb_base_cup_rigid = tb_base.cut(cup_teeth_mask)
slide_cup_ok = all(
    overlap(tb_cup.translated(V(0, 0, dz)), tb_base_cup_rigid) < 1e-6
    for dz in (0.5, 2.0, 4.0, 6.0)
)
check("trackball-cup slides vertically into trackball-base without rigid interference", slide_cup_ok)

for f in sorted(os.listdir(HERE)):
    if f.endswith(".stl"):
        m = Mesh.Mesh(os.path.join(HERE, f))
        check(f"{f} watertight", m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(), f"{m.CountFacets} facets")

print(f"\n{len(failures)} failure(s)", flush=True)
os._exit(1 if failures else 0)   # freecadcmd drops buffered output on sys.exit
