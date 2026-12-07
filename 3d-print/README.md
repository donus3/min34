# min34 3D-Printed Case Manual (v5)

<img src="../images/case.png" width="520" alt="min34 v5 case" />
<img src="../images/case-with-trackball.png" width="520" alt="min34 v5 case with trackball" />

The **v5 enclosure** (`v5/`) is a screw-free, heat-set-insert-free, support-free PLA-friendly case system generated directly from [pcb/min34.kicad_pcb](../pcb/min34.kicad_pcb). It supports both **Cherry MX** and **Kailh Choc v1** switches, the reversible **nRF52840 ProMicro** (`U1`), optional **TRRS** (`J1`), side **power switch** (`SW_POWER`), underside **JST PH battery connector** (`J3`), and an optional modular **34 mm trackball** (`J2`) in either an **inner-side** or **top** mounting position.

---

## 1. Parts List

All pre-exported STL files are in [v5/](./v5). Every part has a `-right.stl` and mirrored `-left.stl` variant.

### Core Enclosure (print 1 left + 1 right set)

| Part | Left Half | Right Half | Notes |
| --- | --- | --- | --- |
| **Bottom Case** | [`case-left.stl`](./v5/case-left.stl) | [`case-right.stl`](./v5/case-right.stl) | `6.8 mm` under-PCB cavity, 5 stepped alignment pins (`H1`–`H5`), dual trackball rail mounts on inner-side & top walls |
| **Switch Plate (MX)** | [`plate-mx-left.stl`](./v5/plate-mx-left.stl) | [`plate-mx-right.stl`](./v5/plate-mx-right.stl) | `14.0 mm` cutouts, `5.0 mm` above PCB, `1.5 mm` clip lip |
| **Switch Plate (Choc v1)** | [`plate-choc-left.stl`](./v5/plate-choc-left.stl) | [`plate-choc-right.stl`](./v5/plate-choc-right.stl) | `13.8 mm` cutouts, `2.2 mm` above PCB, `1.2 mm` clip lip, underside diode pockets |
| **Bezel (MX)** | [`bezel-mx-left.stl`](./v5/bezel-mx-left.stl) | [`bezel-mx-right.stl`](./v5/bezel-mx-right.stl) | Matches MX plate; 4 XY-flex cantilever latches + 2 seam pry notches |
| **Bezel (Choc v1)** | [`bezel-choc-left.stl`](./v5/bezel-choc-left.stl) | [`bezel-choc-right.stl`](./v5/bezel-choc-right.stl) | Matches Choc v1 plate; 4 XY-flex cantilever latches + 2 seam pry notches |

> **Important:** Match your bezel to your plate (`plate-mx-*` with `bezel-mx-*`, or `plate-choc-*` with `bezel-choc-*`).

### Optional 34 mm Trackball Add-on (pick one mount style per trackball half)

| Mount Option | Base STL | Cup STL | Placement |
| --- | --- | --- | --- |
| **Inner-side mount** | [`trackball-base-left.stl`](./v5/trackball-base-left.stl) / [`-right.stl`](./v5/trackball-base-right.stl) | [`trackball-cup-side-left.stl`](./v5/trackball-cup-side-left.stl) / [`-right.stl`](./v5/trackball-cup-side-right.stl) | Docks to the upper-inner wall above TRRS & `SW_POWER`; ball hovers beside the controller column (`SW6`/`SW11`) |
| **Top mount** | [`trackball-base-top-left.stl`](./v5/trackball-base-top-left.stl) / [`-right.stl`](./v5/trackball-base-top-right.stl) | [`trackball-cup-top-left.stl`](./v5/trackball-cup-top-left.stl) / [`-right.stl`](./v5/trackball-cup-top-right.stl) | Docks to the top wall behind the index/middle columns (`SW2`/`SW3`), seated flat on the desk |

### Non-Printed Hardware (Trackball Add-on Only)

- `1×` **34 mm trackball**
- `1×` **32 mm circular optical sensor PCB** (PMW3610, `1.6 mm` PCB thickness, `2 × 2.06 mm` holes at `26.45 mm` spacing)
- `3×` **3.0 mm ceramic bearing balls**
- **6-wire harness** (`≤ 4.0 mm` bundle diameter) wired to `J2` (`VCC`, `GND`, `SCK`, `SDIO`, `CS`, `MOT`)

---

## 2. Slicing & Print Orientation

All 18 STL files are designed for **zero supports** (all overhangs, internal wire arches, and latch ramps are `≤ 45°`).

| STL Group | Build-Plate Orientation | Why |
| --- | --- | --- |
| `case-*.stl` | **Upright** (flat floor down) | Prints cavity, stepped pins, and wall rails cleanly without supports |
| `plate-mx-*.stl`, `plate-choc-*.stl` | **Upside down** (flat top face down) | Top surface sits flat on the bed; avoids bridging switch clip reliefs |
| `bezel-mx-*.stl`, `bezel-choc-*.stl` | **Upside down** (flat top face down) | Keeps the 4 XY-flex latch beams parallel to the build plate and makes the `45°` pry notches support-free |
| `trackball-base-*.stl`, `trackball-base-top-*.stl` | **Upright** (flat desk bottom down) | Sensor tower, Z-cantilever latches, and wire tunnels print without supports |
| `trackball-cup-side-*.stl`, `trackball-cup-top-*.stl` | **Upright** (flat trimmed bottom down) | Bowl overhangs stay `≤ 41°`; bearing pockets and dovetails print cleanly |

### Recommended Print Settings

- **Material:** **PLA** (the cantilever snap latches are tuned for PLA stiffness and flex parallel to the XY plane so Z-layers are not stressed during assembly).
- **Supports:** **Off** everywhere.
- **Line width / perimeter tuning:** Ensure your slicer resolves the thin flex beams cleanly (`1.10 mm` bezel latches, `0.85 mm` trackball dock latches, `1.65 mm` trackball tower latches) without fusing adjacent `0.80–1.60 mm` clearance slots.
- **First-layer elephant's foot compensation:** Enable mild elephant's foot compensation (e.g. `0.1–0.2 mm`) so bezel latch tips (`0.90 mm` end gap) and dovetail slots do not bind at layer 1.

---

## 3. Enclosure Assembly

1. **Finish PCB soldering and bench-test first**
   - Follow the [root README](../README.md) for soldering the hotswap sockets, diodes, `nrf52840-promicro`, optional `J3` JST PH battery socket, `SW_POWER`, `J1` TRRS, and `J2` trackball wires.
   - If using a trackball, route the wire harness out through the `J2` wire exit port on the controller edge before closing the bezel (or leave enough slack to feed through the port).
2. **Place the battery and PCB into the case**
   - Lay the battery flat inside the `6.8 mm` under-PCB cavity (make sure wires clear the `H1`–`H5` bosses).
   - Lower the PCB onto the **5 stepped alignment pins** (`H1`–`H5`). Verify that the USB-C port, `SW_POWER` slider, and optional TRRS jack line up cleanly with the case wall cutouts.
   - Note: `H2` (inside the controller area) stops flush inside the PCB, while `H1`, `H3`, `H4`, and `H5` extend `1.2 mm` above the PCB to register the switch plate.
3. **Install switches into the plate and seat onto the PCB**
   - Snap all 17 switches into `plate-mx-*.stl` or `plate-choc-*.stl` first so their housing clips lock onto the plate lip.
   - Support the underside of the PCB / hotswap sockets while pressing the switch pins into the sockets, aligning the plate's 4 blind pockets (`H1`, `H3`, `H4`, `H5`) onto the case's outer alignment pins and resting the plate flange on the case's inner shelf.
4. **Snap the bezel onto the case**
   - Place the matching `bezel-mx-*.stl` or `bezel-choc-*.stl` over the case. Its controller-side frame holds down the PCB's inner edge and bridges over `SW_POWER` and the `J2` wire port while leaving USB-C and TRRS open from above.
   - Press firmly and evenly around the perimeter until all **4 XY-flex latches** (top, outer side, thumb edge, and upper-inner edge) snap into the case pockets.

### Opening the Case (Tool-Free Disassembly)

- Two `12 mm` wide `45°` **fingernail pry notches** sit along the bezel-to-case seam on the **top edge** and **outer side edge**.
- Lift gently at those notches with a fingernail or thin plastic spudger to release the perimeter latches without tools or damage.

---

## 4. Trackball Add-on Assembly (Optional)

The trackball module is completely tool-free and detaches cleanly from the keyboard case via dual dovetail rails.

1. **Seat the 3 ceramic bearings**
   - Press `3× 3.0 mm` ceramic bearing balls into the three spherical pockets (`38°` below the equator, spaced `120°` apart) inside `trackball-cup-side-*.stl` or `trackball-cup-top-*.stl` until each seats against its rear hard stop.
2. **Install the 32 mm sensor PCB and route wires**
   - Seat the `32 mm` circular sensor PCB onto the two `1.80 mm` alignment pins (`26.45 mm` spacing) inside the vertical tower of `trackball-base-*.stl` or `trackball-base-top-*.stl`.
   - Tuck the soldered leads into the `1.6 mm` rear solder-relief pocket and route the wire bundle down the internal channel:
     - **Inner-side base:** feeds down the angled internal chute behind the dock and exits the south pedestal face below the TRRS plug, then enters the case's `J2` wire port.
     - **Top base:** drops straight to desk level (`z = 0`) and exits out the left (`-u`) Gothic-arch wire tunnel toward the case's `J2` wire port.
3. **Slide the cup onto the base tower**
   - Slide `trackball-cup-side-*.stl` or `trackball-cup-top-*.stl` **straight down vertically** into the tower's two flanking dovetail channels until the **dual vertical Z-cantilever latches** click into place.
   - *To remove the cup later:* flex the two top release paddles at the top of the sensor tower and pull the cup straight up.
4. **Dock the trackball base onto the case**
   - Slide the base **straight down vertically** onto the matching **dual dovetail rails** on the case wall (upper-inner wall for the side mount, or top wall for the top mount) until the base rests flat on the desk (`z = 0`) and both **XY-flex dock latches** click under the rail catches.
   - *To undock:* press the two flared release paddles on the dock (the side base provides finger-access cutouts behind the paddles) and lift straight up.
5. **Insert and remove the 34 mm ball**
   - Press the `34 mm` ball firmly through the sculpted oblique opening (`33.70 mm` retention rim with a front finger scoop that allows slight PLA flex).
   - *To remove the ball for cleaning:* push upward through the `12 mm` bottom push-out/drain hole on **top-mount** cups, or pop it out via the SE rim scoop on **side-mount** cups.

---

## 5. Regenerating & Verifying STLs from the PCB

If you modify [pcb/min34.kicad_pcb](../pcb/min34.kicad_pcb) or parameters in [gen_case.py](./v5/gen_case.py), regenerate and verify all models from inside `3d-print/v5/`:

1. **Export PCB geometry** using KiCad's Python environment (`pcbnew`):
   ```bash
   python3 export_board.py ../../pcb/min34.kicad_pcb board.json
   ```
2. **Generate `min34_v5.FCStd` and all 18 STL files** using FreeCAD:
   ```bash
   freecadcmd gen_case.py
   ```
3. **Run fit, clearance, latch, and watertight-mesh checks**:
   ```bash
   freecadcmd verify_fit.py
   ```
   `verify_fit.py` exits `0` only if every geometric clearance, latch engagement, wire path, keycap clearance, and STL watertightness check passes.
