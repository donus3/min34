# min34

A minimal split keyboard with 34 keys

![pcb](https://github.com/donus3/min34/blob/main/images/pcb.png)


## Features
 - 34 keys (inspired by Sweep; direct GPIO per switch, no diodes needed)
 - Support a hotswap switch both MX and Kailh low profile (Choc v1) style (inspired by SofleKeyboard)
 - Wireless split using reversible nRF52840 ProMicro (`U1`, e.g. SuperMini nRF52840 / nice!nano v2 compatible; USB-C for flashing and charging, plus optional reversible TRRS jack `J1`)
 - Support a battery switch on/off (`SW_POWER`) and reversible JST PH 2.0 mm battery connector (`J3`)
 - Optional 6-pin trackball header (`J2`) fully routed on PCB to the nRF52840 ProMicro (`VCC`, `GND`, `SCK`, `DIO`, `CS`, `MOT`)
 - Reversible PCB with 5× M2 (2.2 mm NPTH) alignment/mounting holes (`H1`–`H5`)
 - Parametric 3D-printable screw-free v5 case, switch plates, interlocking bezels (MX / Choc v1), and modular 34 mm trackball add-on (inner-side or top mount) generated from the PCB
 - No reset button (it's already on the microcontroller)

I don't focus on adding more features like an OLED display or a rotary encoder because I would like to keep it as simple as possible and I personally
don't use them in my daily life (as a programmer).

## BOM / Components

### PCB & Keyboard Electronics
| Qty | Part | Notes |
| --- | --- | --- |
| 2× | Reversible PCB | Left & right halves; ready-to-fab files in [pcb/gerber.zip](./pcb/gerber.zip) |
| 2× | nRF52840 ProMicro (`U1`) | Reversible footprint (SuperMini nRF52840 / nice!nano v2 compatible; requires `B+`/`B-` pads for battery and back `P1.01`/`P1.02`/`P1.07` pads for trackball) |
| 34× | Switches | Cherry MX style **or** Kailh Choc v1 low-profile (17 per half) |
| 34× | Kailh hotswap sockets | Matching your switch style (MX **or** Choc v1; direct GPIO, no diodes needed) |
| 34× | 1U keycaps | Matching your switch stem (MX or Choc v1) |
| 1× | USB-C cable | For flashing and charging |
| 2× *(optional)* | 3.5 mm TRRS jacks (`J1`, `MJ-4PP-9`) + 1× TRRS cable | Optional footprint on PCB; unused by wireless ZMK firmware |

### Battery Support (Optional, for Wireless)
| Qty | Part | Notes |
| --- | --- | --- |
| 2× | Power slide switches (`SW_POWER`, `MSK 12C02`) | SMD SPDT (`C128955`), 1 per half |
| 2× | JST PH 2.0 mm 2-pin side-entry sockets (`J3`, `S2B-PH-K-S`) | Reversible footprint, 1 per half |
| 2× | 3.7 V LiPo batteries with JST PH 2.0 mm 2-pin plug | Must fit inside the `6.8 mm` under-PCB cavity of the v5 case |

### Trackball Optional Module (`J2`, 1 Half)
| Qty | Part | Notes |
| --- | --- | --- |
| 1× | 34 mm trackball | Standard 34 mm ball |
| 1× | 32 mm circular PMW3610 optical sensor PCB | `1.6 mm` PCB thickness, `2 × 2.06 mm` mounting holes at `26.45 mm` spacing |
| 3× | 3.0 mm ceramic bearing balls | Press-fit into the trackball cup |
| 1× | 6-pin 2.54 mm header (`J2`) + 6-wire harness | Header is optional if soldering wires directly; keep wire bundle `≤ 4.0 mm` diameter |

### 3D-Printed Case, Plates, Bezels & Trackball (v5)
Screw-free and heat-set-insert-free PLA enclosure in [3d-print/v5](./3d-print/v5) (no screws or inserts needed; see the [3D-print case manual](./3d-print/README.md)):

| Qty | Part | STL Files |
| --- | --- | --- |
| 1 left + 1 right | Bottom cases | `case-left.stl`, `case-right.stl` |
| 1 left + 1 right | Switch plates *(choose MX or Choc v1)* | `plate-mx-left.stl`, `plate-mx-right.stl` **or** `plate-choc-left.stl`, `plate-choc-right.stl` |
| 1 left + 1 right | Interlocking bezels *(must match plate)* | `bezel-mx-left.stl`, `bezel-mx-right.stl` **or** `bezel-choc-left.stl`, `bezel-choc-right.stl` |
| 1 set *(optional, trackball half)* | Trackball base + cup *(choose inner-side or top mount)* | **Inner-side:** `trackball-base-left.stl` / `-right.stl` + `trackball-cup-side-left.stl` / `-right.stl`<br>**Top:** `trackball-base-top-left.stl` / `-right.stl` + `trackball-cup-top-left.stl` / `-right.stl` |

## Battery wiring
Solder the power switch (`SW_POWER`) on the same side as the nRF52840 ProMicro (`U1`), then:
 - solder the JST PH 2.0 mm side-entry socket (`J3`, `S2B-PH-K-S`) on the side opposite `U1`, where the battery sits. `J3` has 3 holes: `+` is always the middle one, and the socket's other pin goes in whichever outer hole the silkscreen outline on that side shows
 - solder the `B+` and `B-` pads of `U1` to the matching `B+` and `B-` pads on the PCB (the battery power trace is routed through `SW_POWER` on the PCB)
 - plug in the battery; check with a multimeter that its red wire lands on the `+` pin first, because sellers wire these plugs both ways

The battery only charges over USB while the switch is on.

## Trackball wiring (optional)
`J2` breaks out 6 pins (`VCC`, `GND`, `SCK`, `DIO`, `CS`, `MOT`), all routed on the PCB to the nRF52840 ProMicro (`U1`):
 - `VCC` → `VCC`, `GND` → `GND`
 - `SCK` → `P0.08` (`D0`), `DIO` → `P1.01`, `CS` → `P1.02`, `MOT` → `P1.07`
 - make sure the `P1.01`, `P1.02`, and `P1.07` pads on `U1` are soldered to the PCB

## 3D-Printed Case, Plates & Bezels
STL files and CAD scripts for the screw-free, PLA-friendly v5 enclosure are in [3d-print/v5](./3d-print/v5) (no screws or heat-set inserts required; see the [3D-print case manual](./3d-print/README.md) for printing, assembly, and trackball instructions):
 - **Cases** (`case-left.stl`, `case-right.stl`): 6.8 mm under-PCB clearance for hotswap sockets and battery, 5× stepped alignment pins (`H1`–`H5`) that support and register the PCB and plate, 4 perimeter latch pockets, dual trackball dovetail rails, and wall openings for USB-C, optional TRRS, the power switch, and trackball wiring
 - **MX plates** (`plate-mx-left.stl`, `plate-mx-right.stl`): 14.0 mm cutouts, 5.0 mm above the PCB with a 1.5 mm clip lip, blind alignment pin pockets, and a 2.5 mm perimeter flange
 - **Choc v1 plates** (`plate-choc-left.stl`, `plate-choc-right.stl`): 13.8 mm cutouts, 2.2 mm above the PCB with a 1.2 mm clip lip, diode clearance pockets, blind alignment pin pockets, and a 2.5 mm perimeter flange
 - **Bezels** (`bezel-mx-left.stl`, `bezel-mx-right.stl`, `bezel-choc-left.stl`, `bezel-choc-right.stl`): top frames that clamp the plate flange and left PCB edge down onto the case using 4 in-plane XY-flex PLA cantilever latches (print-bed parallel so latches don't stress Z-layers, with top release slots for opening)
 - **Trackball add-on (optional)** (`trackball-base-*.stl`, `trackball-cup-side-*.stl`, `trackball-base-top-*.stl`, `trackball-cup-top-*.stl`): tool-free 34 mm modular trackball dock and cup in inner-side or top mount configurations

Print orientation (zero supports needed): print `case-*.stl` upright (floor down) and `plate-*.stl` / `bezel-*.stl` upside down (top face flat on the build plate).

To regenerate and verify the models from [pcb/min34.kicad_pcb](./pcb/min34.kicad_pcb) (from inside `3d-print/v5`):
1. Export board geometry with KiCad Python: `python3 export_board.py ../../pcb/min34.kicad_pcb board.json`
2. Build STLs and `min34_v5.FCStd` with FreeCAD: `freecadcmd gen_case.py`
3. Run interference and fit checks: `freecadcmd verify_fit.py`

## Firmware
Please refer to [min34 zmk config](./firmware)

## Thanks to
 - [SofleKeyboard](https://github.com/josefadamcik/SofleKeyboard)
 - [crkbd](https://github.com/foostan/crkbd)
 - [Slice36](https://github.com/MReavley/Slice36)
 - [Sweep](https://github.com/davidphilipbarr/Sweep)
 - Seeed xiao nrf52840 mcu: https://www.seeedstudio.com/Seeed-XIAO-BLE-nRF52840-p-5201.html
 - Seeed Fusion PCBA service: https://www.seeedstudio.com/pcb-assembly.html
 - Seeed Fusion DIY Mechanical Keyboard contest: https://www.seeedstudio.com/seeed-fusion-diy-xiao-mechanical-keyboard-contest.html

## Gallery

<img src="https://github.com/donus3/min34/blob/main/images/case.png?raw=true" width="600px" alt="case" />

<img src="https://github.com/donus3/min34/blob/main/images/case-with-trackball.png?raw=true" width="600px" alt="case with trackball" />
