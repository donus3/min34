# min34 ZMK Config

ZMK firmware configuration for the **min34** reversible split keyboard (`nrf52840-promicro` / `nice_nano//zmk`).

## Hardware Configuration

- **MCU**: `nrf52840-promicro` (built against `nice_nano//zmk`)
- **Switches**: Direct GPIO (`zmk,kscan-gpio-direct`) for all 17 switches per half (`SW1`–`SW17`)
- **Trackball (right half / peripheral)**: PMW3610 sensor via [badjeff/zmk-pmw3610-driver](https://github.com/badjeff/zmk-pmw3610-driver) on `J2`:
  - `DATA_SCLK` → `P0.08` (`D0`)
  - `SDIO` → `P1.01`
  - `CS` → `P1.02`
  - `MOTION` → `P1.07`
- **ZMK Studio**: Enabled on the central (left) half (`studio-rpc-usb-uart` + physical layout in `min34-layouts.dtsi`). Unlock via `&studio_unlock` on the `Fn` layer.

## Keymap Highlights

- **Base / Num / Nav / Fn** layers with home-row modifiers
- **Auto-mouse layer (`MOUSE`)**: Activates for 1000 ms on trackball movement (`S` = `MCLK`, `D` = `RCLK`, `F` = `LCLK`, `X` = `MB5`, `C` = `MB4`, `V` = hold `SCRL`)
- **Scroll layer (`SCRL`)**: Hold `V` on `MOUSE` (or `G` on `NAV`) to scroll with the trackball

## Build Targets (`build.yaml`)

- `min34_left` (`nice_nano//zmk`, with `studio-rpc-usb-uart` and `CONFIG_ZMK_STUDIO=y`)
- `min34_right` (`nice_nano//zmk`, peripheral with PMW3610 split input)
- `settings_reset` (`nice_nano//zmk`)

See the [ZMK documentation](https://zmk.dev/docs) for local `west` and GitHub Actions build instructions.
