# Testing and verification

**What this covers:** the design files (schematic, PCB, Gerbers) were verified
with automated electrical checks, against the upstream design, and with circuit
simulation.

**What it does not cover:** no physical OpenSpand Respin board has been built
yet. The last section is a bring-up checklist for the first one.

Every check below is re-run by `tools/build.sh`. Its reports are in
`fabrication/reports/`.

## 1. Schematic ERC: same result as upstream

`kicad-cli sch erc`: 8 items, all present unchanged in upstream V1.31:

| Item | Count | Explanation |
| --- | --- | --- |
| `pin_not_driven` (U3 SWCLK) | 1 | SWD debug pins are intentionally left open |
| `isolated_pin_label` (SWDIO, SWCLK) | 2 | Same, labels only |
| `multiple_net_names` | 3 | SD_DI/SPI1_RX-style alias labels on the same wire |
| `endpoint_off_grid` | 2 | Cosmetic |

All library/footprint-link warnings of upstream (31) are gone.

## 2. PCB DRC: 0 violations, 0 unconnected

`kicad-cli pcb drc --schematic-parity` with the project's JLCPCB rules
(`OpenSpand_Respin.kicad_dru`):

* **0 DRC violations, 0 unconnected items.**
* 7 schematic-parity notes, all cosmetic and inherited from upstream:
  * KiCad's footprint-filter name patterns (4)
  * a whitespace-only difference in the MCP23009 description
  * an empty simulation field on ZXE0
  * the Pico2-XL symbol's QSPI_SD3 pin, which has no pad on the module footprint

For comparison, upstream V1.31 reports 4 `invalid_outline` errors and runs no
further checks. With just its outline repaired, it also passes with 0
violations.

## 3. Pad-by-pad comparison with upstream: PASS

`tools/verify.py` loads the upstream V1.31 board and the respin board and
compares the net on every pad of every part that exists on both:

```
checked 194 pads, 25 footprints; unconnected=0; failures=0
PASS
```

It also asserts that:
* the removed parts are gone;
* the only pads whose net changed are U2 pins 11–15 and U3 GPIO25–27, which
  become no-connect;
* J3/C1/C4/C5 are on exactly the intended nets, and the replaced caps sit on
  the same nets as their SMD predecessors;
* no SMD pads remain other than the edge-connector fingers;
* KiCad's connectivity engine reports zero unconnected items.

During development, the schematic netlists exported before and after the
respin were also diffed. The only differences are the removed parts, J3 taking
over the SD card's nets, and the new no-connect pins.

## 4. Circuit simulation (ngspice)

Decks are in `sim/`; results are written next to them (`*.out`).

### Composite video DAC (`sim/video_dac.cir`)

GPIO modelled as 0/3.3 V behind 30 Ω (12 mA drive):

| State | Sync | Data | TV 75 Ω only | TV + J7 fitted | GPIO current (max) |
| --- | --- | --- | --- | --- | --- |
| Sync tip | 0 | 0 | 0.000 V | 0.000 V | 0 |
| Black | 1 | 0 | 0.354 V | 0.206 V | 6.2 mA |
| White | 1 | 1 | 0.943 V | 0.550 V | 9.2 mA |

* Into a standard 75 Ω input this is close to nominal composite: 0.3 V sync,
  about 1.0 V peak white.
* With J7 also fitted, the levels halve. That matches the manual's advice to
  fit J7 only for unterminated displays.
* The highest GPIO current is about 9 mA, on the data pin. This is the same
  network as upstream.

### +5 V path through D2 (`sim/power_path.cir`)

1N5817 model, total board load 50–400 mA:

| ZX81 +5 V | 100 mA | 200 mA | 400 mA |
| --- | --- | --- | --- |
| 5.00 V | 4.71 V | 4.68 V | 4.64 V |
| 4.75 V (weak supply) | 4.46 V | 4.43 V | 4.39 V |

The micro-SD module's AMS1117-3.3 needs about 4.3–4.4 V for a full 3.3 V
output, and SD cards are specified for 2.7–3.6 V. So even the worst case keeps
the card in spec.

### Status LEDs (`sim/led.cir`)

| LED | Current | Vf |
| --- | --- | --- |
| Red (D1) | 1.56 mA | 1.74 V |
| Green (D0) | 1.03 mA | 2.27 V |

Low GPIO load, visible indicator brightness (unchanged from upstream).

## 5. Firmware compatibility (code review of upstream firmware 0.51.4)

| Function | Hardware it uses | Respin |
| --- | --- | --- |
| Memory / ROM / bus | GPIO0–7, 16–24, 32–47, ROMCS/RAMCS high | unchanged |
| SD card | SPI1 GPIO28–31 | same pins, now on J3 |
| Config button | MCP23009 GP0 via I2C 0x27 | unchanged (chip kept) |
| RTC + saved config | DS1307 0x68, AT24C32 0x50 | unchanged |
| Video | GPIO12/13 | unchanged |
| I2S audio | PIO on GPIO25–27 | pins left open, harmless |
| Joystick | MCP23009 GP3–7 | inputs open with internal pull-ups, so they read "released" |
| Sampled audio | PWM on GPIO14/15 (LEDs) | LEDs only |

No firmware change is required.

## 6. Bring-up checklist for the first board

1. **Bare board, before fitting anything:** check that +5 V, +3.3 V and GND are
   not shorted to each other.
2. **Passives and sockets only, no modules:** power from a bench supply on edge
   pin A27 (+5 V) and A23/A24 (GND), current-limited to 100 mA. Expect
   about 4.7 V after D2 on J5 pin 5/6.
3. **Add the Pico2-XL, nothing else:**
   * Plug in USB.
   * Flash the stock `.uf2`.
   * Check about 3.3 V on C1.
4. **Add the MCP23009, Tiny RTC and SD module.** Over USB serial, the firmware
   should boot normally (not drop into the bootloader). Pressing Config should
   be detected.
5. **In a ZX81:**
   * Check the picture on the RCA output, and that `CONFIG "M=H"` gives 32K
     (`PRINT PEEK 16388+256*PEEK 16389`).
   * Check that `CAT` lists the micro-SD card and that a `SAVE`/`LOAD` round
     trip works.
6. Leave it running for an extended soak with a hi-res (WRX) program to confirm
   the bus timing is unaffected.

Please report results, especially from the first builds.
