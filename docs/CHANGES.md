# Changes from OpenSpand HW V1.31

Base: `OpenSpand_HW/V1.31` from <https://codeberg.org/NollKollTroll/OpenSpand>,
commit `c50be4bd4558dc3396ee5a1b4c22ec126c9bd532` (2026-11-14).
All changes are made by the scripts in `tools/` (see the README), so each one
is reproducible and can be reviewed in code.

Goals of the respin:

1. Keep the memory expansion (and the rest of the core: ROM, SD, video, RTC)
   exactly as designed.
2. Remove all sound hardware and the joystick port.
3. Use through-hole parts only.
4. Make it cheaper to build, without losing compatibility or reliability.

## 1. Removed

| Ref | Part | Nets that went with it |
| --- | --- | --- |
| J8 | Adafruit UDA1334A I2S DAC board (15-pin) | I2S_BCLK, I2S_WS, I2S_DOUT, 3Vout, L_OUT, R_OUT, AGND |
| J4 | 1×4 "DigitizedAudio" header (+5 V, GND, LED_RED, LED_GREEN PWM audio) | (LED nets kept, only the header removed) |
| Joy1 | DE-9 male joystick connector | JOY_U, JOY_D, JOY_L, JOY_R, JOY_F |
| J1, J6 | Jumpers putting +5 V on joystick pins 7 and 5 | Net-(J1-Pin_2), Net-(J6-Pin_2) |

* The pins these freed up get explicit no-connect flags:
  * RP2350 GPIO25, 26, 27 (U3)
  * MCP23009 GP3–GP7 (U2 pins 11–15)
* On the PCB, the scripts removed 50 tracks and vias, but only those that led
  *exclusively* to the removed parts. Any copper still joining two remaining
  pads was left exactly where it was.
* The "Digitized Audio" silkscreen label was removed.

## 2. SMD → through-hole

| Ref | V1.31 | Respin | Why this part |
| --- | --- | --- | --- |
| SDCard0 → **J3** | TE 2041021 full-size SD socket (SMD, mounted on the back) | 1×6 2.54 mm header for an SPI micro-SD module (HW-125 / Catalex type) | No hobby-friendly through-hole SD socket exists. The module is the cheapest and most widely available option, it is through-hole to fit, and it brings its own 3.3 V LDO and buffer. |
| C1 | 10 µF 10 V 1210 MLCC | 10 µF 16 V radial electrolytic, D5 × P2.0 mm | Bulk cap on the 3.3 V plane. The Pico2-XL and the 100 nF ceramics already handle high-frequency decoupling, so a cheap electrolytic is enough. |
| C4 | 47 µF 16 V 1210 MLCC | 47 µF 16 V radial electrolytic, D5 × P2.0 mm | Bulk cap on +5 V. Same reasoning. |
| C5 | 1 µF 10 V 1210 MLCC | 1 µF 50 V X7R radial MLCC, P2.5 mm | On /RESET. It stays a ceramic (non-polarised, low leakage) so the reset timing is unchanged. |

The SD module is wired with **the same nets and the same RP2350 pins** as the
old socket: SD_DI → MISO, SD_DO → MOSI, SD_CLK → SCK, SD_CS → CS. It is fed
from +5 V instead of +3.3 V because its regulator needs it.

## 3. Kept on purpose

### Why the MCP23009 stays

With the joystick gone, the MCP23009 I/O expander only serves the **Config
button (GP0)** and the **J2 chip select (GP1)**. Moving those to the freed
GPIO25/26 would remove the chip, but:

* The stock firmware reads the button state from the expander (I2C 0x27) into
  `joyAndButtonStatus`, a zero-initialised global, and treats a 0 in bit GP0 as
  "Config pressed". At boot it waits while Config is held and **reboots into the
  UF2 bootloader after 100 ms** (`OpenSpand_SW.ino`, lines 80–89). Without the
  chip that byte stays 0, so the stock firmware would never start, only the
  bootloader would.
* Keeping it means anyone can flash the official upstream `.uf2` releases, now and
  in the future, with no forked firmware to maintain.

The chip is already a through-hole DIP-18. It stays, with its joystick inputs
left open. The firmware turns on its internal pull-ups, so they read as
"released".

### Everything else is unchanged

The bus wiring (D0–D7, A0–A15, control lines, CLK) is unchanged. So are ROMCS
and RAMCS tied high (memory expansion), the video DAC and Video75 jumper, the
RTC module, D2, the LEDs, the buttons, J2, J5, and the whole 4-layer stack with
its inner +3.3 V and GND planes. `tools/verify.py` checks this pad by pad.

## 4. PCB layout changes

| Item | Change |
| --- | --- |
| J3 (SD module header) | Placed at (171.5, 68.0) mm in the area freed by the UDA1334A. Pin 1 is at the top, and the module body extends right, so the card slot overhangs the right board edge by about 3.5 mm. |
| RTC +5 V feed | A +5 V track ran across that area (U1 VCC → D2). It was removed, and the link was re-made through J3's VCC pin, so the RTC, J2 and J3 are now fed via J3. |
| C1 | At (127.25, 87.0) mm, in the area freed by the old SD socket. It connects to the +3.3 V and GND planes directly. |
| C4 | At (196.0, 91.5) mm, where J4 was. It has a new +5 V track. |
| C5 | At (127.25, 125.25) mm, where J6 was. It has new /RESET tracks. The old 1210 pads had also been joining two /RESET track sections, and the router reconnects those. |
| New tracks | 0.3 mm signals and 0.5 mm +5 V, 1.0 / 0.4 mm vias. Routed with ≥ 0.25 mm clearance, ≥ 1.0 mm from the Pico2-XL's NPTH holes and ≥ 0.55 mm hole-to-hole. |
| Silkscreen | Board title "OpenSpand 1.3.1" → "OpenSpand Respin". The front copy moved from under the Pico2XL (where the fitted module hid it) to the free top-left corner. The back copy now sits between the Pico header rows, clear of U2's pads. The J3 (SD module) and video socket outlines were pulled inside the board edge and trimmed clear of the socket's GND pads. Labels that collided with pads, outlines or each other were moved: External SPI, Pico2XL, D2/K, Video75, Config/Reset and the two 1k values. The H1 reference was printed on its own pad, so it is now hidden. No text overlaps anything (checked with KiCad's silk_overlap and silk_over_copper DRC checks). Pin names printed next to J3. |

The part positions were chosen by `pcb_respin.py`'s placer. Each part goes in
the free spot nearest its original location that has no other net's copper on
either outer layer within the clearance and no courtyard overlap.

## 5. Upstream issues found and fixed along the way

These are faults in the V1.31 source files, not in the boards people have built:

1. **Malformed board outline.** The top edge was made of overlapping
   Edge.Cuts segments, which makes the outline self-intersecting. KiCad then
   stops DRC after the outline errors and never checks clearances. It is now a
   single segment. Upstream V1.31 with only this fix passes DRC with 0
   violations, so the original copper itself was fine.
2. **Edge connector reference.** The footprint was called `0` on the PCB but
   `ZXE0` in the schematic, so the schematic/PCB parity check reported a missing
   and an extra footprint. Renamed to `ZXE0`, along with its unused-pin net names.
3. **Unreferenced footprint.** The top-left mounting hole had no reference. It is
   now `H1` and marked board-only.
4. **Missing logo footprint.** The OSHW logo symbols OH1/OH2 pointed at a footprint
   that does not exist. They are schematic-only artwork, so the footprint field
   was cleared.
5. **Library tables.** They listed nine project libraries that are not in the
   repository. They are replaced by one self-contained library,
   `OpenSpand_Respin` (`.pretty` + `.kicad_sym`). Every footprint and symbol the
   design uses is now in the repo.

## 6. Firmware

None needed. The respin uses the stock OpenSpand firmware. See the README for
how the removed features behave.
