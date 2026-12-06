# min34

A minimal split keyboard with 34 keys

![pcb](https://github.com/donus3/min34/blob/main/images/pcb.png)


## Features
 - 34 keys (inspired by Sweep)
 - Support a hotswap switch both MX and Kailh low profile (Choc v1) style (inspired by SofleKeyboard)
 - Wireless split using Seeed Studio XIAO BLE (nRF52840) (TRRS removed; USB-C for flashing and charging)
 - Support a battery switch on/off and reversible JST PH 2.0 mm battery connector (`J3`)
 - Optional 6-pin trackball header (`J2`) with `CS` and `MOT` hand-wire pads
 - Reversible PCB with 5× M2 (2.2 mm NPTH) mounting holes (`H1`–`H5`)
 - Parametric 3D-printable screw-free v5 case, switch plates, and interlocking bezels (MX / Choc v1) generated from the PCB
 - No reset button (it's already on the microcontroller)

I don't focus on adding more features like an OLED display or a rotary encoder because I would like to keep it as simple as possible and I personally
don't use them in my daily life (as a programmer).

## Components
 - 2x PCBs (for left and right; ready-to-fab files in [pcb/gerber.zip](./pcb/gerber.zip))
 - 2x Seeed Studio XIAO BLE (nRF52840) boards
 - 34 switches of MX or Kailh low profile (Choc v1) style
 - 34 kailh switch sockets (MX or Kailh low profile)
 - 34 diodes `1N4148W`
 - 34 keycaps
 - 1x USB cable
 - (optional; only for battery support) 2x power switches (`MSK 12C02`)
 - (optional; only for battery support) 2x JST PH 2.0 mm 2-pin side-entry sockets (`S2B-PH-K-S`) and 2x batteries
 - (optional; only for trackball support) 1x 6-pin 2.54 mm header (`J2`) and trackball module

## Battery wiring
Solder the power switch on the same side as the XIAO, then:
 - solder the JST PH 2.0 mm side-entry socket (J3, S2B-PH-K-S) on the side opposite the XIAO, where the battery sits. J3 has 3 holes: `+` is always the middle one, and the socket's other pin goes in whichever outer hole the silkscreen outline on that side shows
 - plug in the battery; check with a multimeter that its red wire lands on the `+` pin first, because sellers wire these plugs both ways
 - short wire from the `BAT` pad → `BAT+` pad on the underside of the XIAO

The battery only charges over USB while the switch is on.

## Trackball wiring (optional)
`J2` breaks out 6 pins (`VCC`, `GND`, `SCK`, `SDIO`, `CS`, `MOT`):
 - `VCC`, `GND`, `SCK`, and `SDIO` are routed on the PCB to the XIAO
 - solder short wires from the `CS` and `MOT` pads to the `NFC1` (`P0.09`) and `NFC2` (`P0.10`) pads on the underside of the XIAO BLE

## 3D-Printed Case, Plates & Bezels
STL files and CAD scripts for the screw-free, PLA-friendly v5 enclosure are in [3d-print/v5](./3d-print/v5) (no screws or heat-set inserts required):
 - **Cases** (`case-left.stl`, `case-right.stl`): 6.8 mm under-PCB clearance for hotswap sockets and battery, 5× stepped alignment pins (`H1`–`H5`) that support and register the PCB and plate, 4 perimeter latch pockets, and wall openings for USB, the power switch, and trackball wiring
 - **MX plates** (`plate-mx-left.stl`, `plate-mx-right.stl`): 14.0 mm cutouts, 5.0 mm above the PCB with a 1.5 mm clip lip, blind alignment pin pockets, and a 2.5 mm perimeter flange
 - **Choc v1 plates** (`plate-choc-left.stl`, `plate-choc-right.stl`): 13.8 mm cutouts, 2.2 mm above the PCB with a 1.2 mm clip lip, diode clearance pockets, blind alignment pin pockets, and a 2.5 mm perimeter flange
 - **Bezels** (`bezel-mx-left.stl`, `bezel-mx-right.stl`, `bezel-choc-left.stl`, `bezel-choc-right.stl`): top frames that clamp the plate flange and left PCB edge down onto the case using 4 in-plane XY-flex PLA cantilever latches (print-bed parallel so latches don't stress Z-layers, with top release slots for opening)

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

<img src="https://github.com/donus3/min34/blob/main/images/wire-prototype.jpg?raw=true" width="600px" alt="min34-wire" />

<img src="https://github.com/donus3/min34/blob/main/images/no-wire-prototype.jpg?raw=true" width="600px" alt="min34-no-wire" />

<img src="https://github.com/donus3/min34/blob/main/images/back.jpg?raw=true" width="600px" alt="min34-back" />
