# OpenSpand Respin

An all-through-hole, cost-reduced respin of the
[OpenSpand](https://codeberg.org/NollKollTroll/OpenSpand) ZX81 / ZX80 expansion,
built for one job: **giving the ZX81 its memory, ROM and SD-card storage**,
exactly as the original OpenSpand does. Sound and joystick hardware are removed.

![Top of the OpenSpand Respin PCB](docs/img/pcb_top.png)

![The 3D-printed two-part case, exploded: front shell, board, back shell](docs/img/case_exploded.png)

*The 3D-printable case: front shell (ZX81 side), board, back shell. See [docs/CASE.md](docs/CASE.md).*

It runs the **unmodified, stock OpenSpand firmware**. Flash any release `.uf2`
from the upstream project. No firmware fork is needed.

## About this project

The Sinclair ZX81 (1981) shipped with just 1 KiB of RAM. For four decades the
fix has been a RAM pack hanging off the rear edge connector.
[OpenSpand](https://codeberg.org/NollKollTroll/OpenSpand), by Adam Klotblixt
and the ZX-Team, is a modern open-source take on that idea, in the spirit of
the ZXpand+. A single RP2350 microcontroller sits directly on the Z80 bus and
does several jobs in firmware:

* it emulates the ROM and up to 56 KiB of RAM;
* it regenerates a clean composite video signal;
* it adds SD-card `LOAD`/`SAVE`, a real-time clock, and much more.

The full OpenSpand also emulates AY/YM sound chips through an I2S DAC and has
an Atari-style joystick port. Many people only want the core features:
memory, SD storage and good video. The original board also needs some SMD
soldering, which puts off a lot of first-time builders.

**OpenSpand Respin** is the same design cut down to exactly that:

* **Same core:** identical bus wiring and memory expansion, compatible with the
  official firmware releases.
* **No sound, no joystick:** the I2S DAC board, audio header, DE-9 and their
  jumpers are gone.
* **Through-hole only:** every part is soldered through the board or plugs in
  on a header. The SD card is now a cheap, common plug-in micro-SD module.
* **Cheaper to build:** fewer parts, and commodity parts where it doesn't cost
  reliability.
* **Reproducible:** the whole respin is generated from the upstream KiCad files
  by scripts. It can be re-applied to future OpenSpand revisions, and each
  change can be reviewed in code instead of trusted by eye.

## What you get

Kept from OpenSpand V1.31, with identical wiring:

* 1–56 KiB of RAM, software-mapped (`CONFIG "M=…"`), including 8–16K WRX RAM and
  bank switching. The ZX81's internal ROM and RAM are switched off (`ROMCS`/`RAMCS`
  held high), and the RP2350 supplies all memory.
* Overlay ROM with the ZXpand-compatible commands; ROM selectable (ZX80, ZX81,
  Big Bang, from file).
* SD-card `LOAD`/`SAVE`/`CAT`, now on a plug-in **micro-SD module**.
* Pseudo and true hi-res (WRX, CHR$64/128).
* Composite video out with a proper back porch, plus the Video75 termination jumper.
* Battery-backed RTC (DS1307) and the configuration EEPROM (AT24C32) on the
  "Tiny RTC" module.
* Config and Reset buttons, red and green status LEDs.
* Serial (UART) + I2C header J5 (e.g. the Bluetooth keyboard satellite) and the
  external SPI header J2.
* Firmware update over the Pico2-XL's USB-C.
* A 3D-printable two-part case that plugs onto the ZX81 as it is
  ([docs/CASE.md](docs/CASE.md)).

Removed:

| Removed | Parts |
| --- | --- |
| AY/YM sound output (I2S DAC) | J8, the Adafruit UDA1334A board |
| Sampled-audio / LED header | J4 "DigitizedAudio" |
| Joystick | Joy1 (DE-9 male), J1 + J6 (joystick +5 V jumpers) |

Changed to through-hole:

| Was (V1.31) | Now (Respin) |
| --- | --- |
| SDCard0, TE 2041021 SMD full-size SD socket | **J3**, 6-pin header for a standard SPI micro-SD module (HW-125 / Catalex type) |
| C1 10 µF 1210 SMD MLCC | 10 µF 16 V radial electrolytic, 5 mm, 2 mm pitch |
| C4 47 µF 1210 SMD MLCC | 47 µF 16 V radial electrolytic, 5 mm, 2 mm pitch |
| C5 1 µF 1210 SMD MLCC | 1 µF 50 V X7R radial MLCC, 2.54 mm pitch |

Apart from the unused gold pass-through fingers on the board edge there is now **no SMD pad on the board**.
Every part is soldered through-hole or plugs in on a header.

See [docs/CHANGES.md](docs/CHANGES.md) for every change and why it was made,
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) for how the interface works, and
[docs/TESTING.md](docs/TESTING.md) for what has been verified so far.

> **Status: design verified in CAD and simulation, not yet built.**
> ERC, DRC, schematic↔PCB parity, a pad-by-pad comparison against upstream V1.31
> and SPICE runs of the analog sections all pass. No physical board has been
> assembled yet. Please treat the first build as a prototype; the bring-up
> checklist is in [docs/TESTING.md](docs/TESTING.md).

## Bill of materials

| Ref | Qty | Part | Notes |
| --- | --- | --- | --- |
| ZXE0 | 1 | **46-way (2×23) double-sided card edge socket**, 0.1" (2.54 mm) pitch, 0.2" (5.08 mm) row spacing, through-hole | Keyed: contact pair 3 missing, to match the ZX81's key slot. Fitted on the bottom side; this is what plugs onto the ZX81 |
| U3 | 1 | **Olimex Pico2-XL** (RP2350B) | Fit on 2×20 headers (two double rows), as on V1.31 |
| U1 | 1 | "Tiny RTC" I2C module, DS1307 + AT24C32 | The EEPROM holds the saved config. See the battery note below |
| U2 | 1 | MCP23009-E/P, DIP-18 | Use a DIP socket. Still needed: the firmware reads the Config button through it |
| J3 | 1 | SPI micro-SD module, 6-pin: GND VCC MISO MOSI SCK CS | HW-125 / Catalex type with 3.3 V regulator + level buffer, fed from 5 V |
| D2 | 1 | 1N5817 Schottky, DO-41 | ZX81 +5 V → board, blocks back-feed from USB |
| D0, D1 | 2 | 5 mm LED, green + red | Fitted on the back, as on V1.31 |
| R1, R2 | 2 | 1 kΩ ¼ W | LED resistors |
| R3 | 1 | 75 Ω ¼ W | Video termination (with J7) |
| R4 | 1 | 270 Ω ¼ W | Video data |
| R5 | 1 | 470 Ω ¼ W | Video sync |
| C1 | 1 | 10 µF 16 V electrolytic, 5 mm × 2 mm pitch | 3.3 V bulk; mind the polarity |
| C4 | 1 | 47 µF 16 V electrolytic, 5 mm × 2 mm pitch | 5 V bulk; mind the polarity |
| C2, C3 | 2 | 100 nF ceramic, 2.5 mm pitch | |
| C5 | 1 | 1 µF 50 V X7R ceramic, 2.5 mm pitch | Reset line |
| SW0, SW1 | 2 | 6×6 mm right-angle tactile switch (PTS645 type) | Config, Reset |
| VideoConnector1 | 1 | PCB RCA/phono socket, same as V1.31 | |
| J2 | 1 | 2×3 right-angle pin header | External SPI (optional) |
| J5 | 1 | 2×4 right-angle pin header | I2C + UART (optional) |
| J7 | 1 | 1×2 pin header + jumper | Video 75 Ω termination |

A machine-readable version is in
[fabrication/OpenSpand_Respin_BOM.csv](fabrication/OpenSpand_Respin_BOM.csv).

Cost notes:
* The UDA1334A DAC board, the DE-9 connector and the two joystick jumpers are gone.
* The SMD SD socket is replaced by one of the cheapest, most common hobby modules
  there is.
* Radial electrolytics are cheaper and easier to buy than 1210 MLCCs.
* The MCP23009 stays on purpose. Removing it would need a firmware fork (see
  [CHANGES](docs/CHANGES.md#why-the-mcp23009-stays)).

### Tiny RTC battery note

Most "Tiny RTC" boards include a charging circuit meant for a rechargeable
LIR2032 cell. If you fit a normal CR2032, disable the charger as described for
your board (usually by removing the charging diode/resistor). Otherwise the
non-rechargeable cell is slowly charged.

## Ordering the PCB

Upload [fabrication/OpenSpand_Respin_gerbers.zip](fabrication/OpenSpand_Respin_gerbers.zip).

* **4 layers**, 1.6 mm, 100.0 × 76.1 mm. Inner layers: In1 = +3.3 V plane, In2 = GND plane.
* Minimum track / gap 0.127 mm (unchanged upstream routing), smallest drill 0.3 mm.
  This is within standard JLCPCB/PCBWay 4-layer rules, so no special options are needed.
* The board connects to the ZX81 through the 46-way card edge socket ZXE0
  (see the BOM), soldered into the two rows of holes along the bottom edge. The
  gold fingers on the board edge itself are an unused pass-through from
  upstream, so HASL is fine and no bevel is needed.

## Assembly notes

1. Solder the low parts first: resistors, D2 (stripe = K, towards the "K" on the
   silkscreen), C2/C3/C5, then the DIP-18 socket for U2.
2. **C1 and C4 are polarised.** The square pad and the "+" on the silkscreen mark
   the positive lead.
3. The **LEDs D0/D1 and buttons SW0/SW1** are mounted as on V1.31. The LEDs go on
   the bottom side.
4. Fit the Tiny RTC module (U1) and the Pico2-XL (U3) on headers.
5. **Micro-SD module (J3):** solder a straight 6-pin header into J3 and mount
   the module flat above the board, so its card slot points at the right-hand
   board edge.
   * The card end overhangs the PCB edge by about 3.5 mm, which makes card
     insertion easy.
   * The pin order is printed next to J3: GND, VCC, MISO, MOSI, SCK, CS. Check
     it against your module before soldering. If yours differs, wire it with
     short jumpers instead.
   * A nylon standoff or a pad of foam tape under the far end of the module is
     recommended.
6. **Case:** print the two shells in `case/` and screw the board in with three
   M2 × 8 screws and washers. Fit the edge socket before the LEDs: the front
   shell then sets the LED height. See [docs/CASE.md](docs/CASE.md).

## Firmware

Flash the latest `OpenSpand_SW_x.y.z.uf2` from the upstream
[Release binaries](https://codeberg.org/NollKollTroll/OpenSpand/src/branch/main/Release%20binaries)
folder, as described in the OpenSpand manual (BOOT + RST on the Pico2-XL,
copy the `.uf2` to the drive that appears).

Behaviour with the stock firmware on this board:

* **Memory, ROM, SD, video, RTC, Config/Reset buttons, UART, I2C: unchanged.**
* AY/YM emulation still runs in the background, but nothing is connected to
  the I2S pins (GPIO25–27), so it is silent. There is nothing to configure.
* The joystick inputs on the MCP23009 (GP3–GP7) are left open. The firmware
  enables the chip's internal pull-ups, so they read as "not pressed".
  Joystick-to-key injection does nothing.
* Sampled audio drives PWM on the LED pins. With the audio header gone, the
  LEDs may only flicker while a program plays samples.

## Rebuilding the design from source

Everything in `hardware/` and `fabrication/` is generated from upstream
OpenSpand **V1.31** (commit `c50be4b`) by the scripts in `tools/`, so the
respin can be re-applied to future upstream versions:

```sh
git clone https://codeberg.org/NollKollTroll/OpenSpand.git upstream
git -C upstream checkout c50be4bd4558dc3396ee5a1b4c22ec126c9bd532
tools/build.sh
```

Requires KiCad 10 (`kicad-cli` and the `pcbnew` Python module), `ngspice`,
`rsvg-convert`, `zip` and OpenSCAD (for the case).

| Script | Does |
| --- | --- |
| `tools/sch_respin.py` | Removes the audio/joystick parts from the schematic, strips the wiring left dangling, adds J3, changes the cap footprints |
| `tools/pcb_respin.py` | Same on the PCB: removes parts and only the copper that led to them, re-nets from the new schematic, fixes the outline, auto-places the new THT parts |
| `tools/route.py` | Small two-layer grid router that adds the few new tracks (SD module, C4, C5) without touching existing copper |
| `tools/verify.py` | Pad-by-pad net comparison against upstream + open-circuit check |
| `tools/make_footprints.py`, `tools/export_symlib.py` | New footprints, project symbol library |
| `sim/*.cir` | ngspice decks for the video DAC, 5 V path and LEDs |
| `tools/build_case.sh`, `tools/case_data.py` | The 3D-printed case: positions from the PCB, STL export, fit checks, renders (needs OpenSCAD) |

Open `hardware/OpenSpand_Respin.kicad_pro` in KiCad 10 to inspect or edit the design.

## Credits and licence

OpenSpand hardware and software are by **Adam Klotblixt & ZX-Team**
(<https://codeberg.org/NollKollTroll/OpenSpand>). This respin is a derivative
work by **4RCH4N63L-1111**.

* Hardware (schematic, PCB, footprints, Gerbers, case, docs): **CC BY-SA 4.0**,
  same as upstream. See [LICENSE-CC-BY-SA-4.0.txt](LICENSE-CC-BY-SA-4.0.txt).
* Scripts in `tools/`: **GPL-3.0**, same as the upstream software. See
  [LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt).

Help and discussion about OpenSpand itself:
[sinclairzxworld.com](https://www.sinclairzxworld.com/viewtopic.php?f=6&t=6123).
