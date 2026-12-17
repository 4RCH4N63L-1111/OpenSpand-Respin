# 3D-printed case

A two-part case for the OpenSpand Respin. The board is clamped between the two
shells by three M2 screws with washers through its three mounting holes. It
plugs straight onto the ZX81 with the case fitted.

| File | What it is |
| --- | --- |
| [`case/OpenSpand_Respin_case_front.stl`](../case/OpenSpand_Respin_case_front.stl) | Front shell: faces the ZX81, has the edge-socket window and LED holes |
| [`case/OpenSpand_Respin_case_back.stl`](../case/OpenSpand_Respin_case_back.stl) | Back shell: covers the component side, takes the screws |
| [`case/openspand_respin_case.scad`](../case/openspand_respin_case.scad) | Parametric OpenSCAD source |
| [`case/board_data.scad`](../case/board_data.scad) | Hole, connector and part positions, generated from the PCB |

![Exploded view](img/case_exploded.png)

## How it sits on the ZX81

The board stands upright behind the ZX81, the same way as the upstream
OpenSpand.

* The **bottom side of the board faces the ZX81**. The 46-way edge socket
  (ZXE0) is fitted on that side, and it pokes through a window in the front
  shell. The ZX81's edge fingers go straight into it.
* The red and green **LEDs** are also on that side. Their domes come through
  two holes in the front shell, above the ZX81, where you can see them.
* The **Config and Reset buttons** come out of the top edge.
* The **micro-SD card**, **composite video (RCA)** and the **I2C/UART header
  J5** are on the right-hand side. The **external SPI header J2** is on the
  left.

The front-shell geometry around the socket copies upstream's V1.31 case: the
same 6.0 mm from the board's bottom face to the outside of the front face, a
socket window about 0.5 mm larger per side than upstream's 62.4 × 11.0 mm, and
10.6 mm from the socket's centre to the bottom of the case (upstream: 10.5 mm). The socket stands as far proud of
the front face as it does in the upstream case, which is known to plug onto a
ZX81.

![Front shell](img/case_front_shell.png)
![Back shell](img/case_back_shell.png)

### Wall openings

Each wall seen from the outside. The line marks the joint between the shells,
with the front shell below it.

![Wall openings](img/case_wall_openings.png)

## What you need

| Qty | Part | Notes |
| --- | --- | --- |
| 1 + 1 | Printed front and back shell | PLA or PETG |
| 3 | M2 × 8 mm screw, pan or cheese head | M2 × 10 also fits |
| 3 | M2 washer, DIN 125 (5 mm OD) | Under the screw heads |
| (3) | M2 heat-set insert, about 3.5 mm OD × 4 mm | Optional, see below |

By default the screws self-tap into 1.7 mm holes in the front shell's
standoffs. That is fine for a case that is rarely opened. If you will open it
often, set `use_inserts = true` in the `.scad` file and fit heat-set inserts.

## Printing

* 0.2 mm layers, 3 perimeters, 20 % infill. **No supports.**
* The STLs are already laid flat for printing. The front shell prints face
  down. The back shell prints upside down, with its outer face (and the
  engraved name) on the bed, so every opening is open towards the top.
* Size: 106.3 × 82.4 mm. The front shell is 9.6 mm tall and the back shell
  20.0 mm, so the closed case is 27.6 mm thick.

## Assembly

1. Solder the 46-way edge socket into ZXE0 on the **bottom side** of the board,
   pressed flat against the board. Its key (contact pair 3 missing) must line
   up with the key slot in the ZX81's edge.
2. Fit the LEDs D0/D1 from the bottom side but **don't solder them yet**. Lay
   the board in the front shell, socket through the window, so the LED domes
   drop into their holes. Then solder the LEDs from the component side. They
   end up at exactly the right height.
3. Fit everything else as described in the README's assembly notes.
4. Put the back shell on. The locating lip on the front shell fits inside its
   edge.
5. From the back, put a washer and an M2 × 8 screw into each of the three deep
   holes. A screwdriver with a shaft under 5.5 mm reaches the screws. Tighten
   until the board is held firmly; don't over-tighten self-tapped plastic.

To flash new firmware, take out the three screws and lift off the back shell.
The Pico2-XL's USB-C socket and its BOOT/RST buttons are then exposed, the
same as upstream.

## Adjusting it

All sizes are parameters at the top of `case/openspand_respin_case.scad`.
These are the values that depend on the parts you buy:

| Parameter | Default | What it is |
| --- | --- | --- |
| `f_clear` | 18.0 | Room above the board. Fits the Tiny RTC on female headers with the battery on top (16 mm) and the Pico2-XL on female headers (14 mm) |
| `sw_z` | 3.6 | Button actuator centre above the board (PTS645 right-angle) |
| `rca_z`, `rca_d` | 6.0, 11.5 | RCA socket centre height and opening |
| `sd_top` | 9.5 | Top of the micro-SD slot above the board. Raise it if your module sits on a taller header |
| `sock_body` | 62.4 × 9.4 × 9.0 | Edge socket size, used for the fit check |
| `win` | 63.4 × 11.6 | Socket window in the front shell |

After changing anything, rebuild and recheck:

```sh
tools/build_case.sh
```

The script regenerates `board_data.scad` from the PCB, so the holes and
openings follow the board if it ever moves. It then writes both STLs and runs
three fit checks:

* No part on the board cuts into the front shell.
* No part on the board cuts into the back shell.
* The two shells don't overlap.

Each check exports the intersection and fails if it encloses any volume.
Touching faces, such as the board resting on the standoffs, have zero volume
and pass.

## Limits of the checks

* The parts are modelled as boxes using the heights in `tools/case_data.py`.
  These are typical values, not measurements of your parts. Check the tallest
  parts (the RTC module with its battery, the electrolytic capacitors, and the
  Pico2-XL on its headers) against `f_clear`.
* The case has not been printed and test-fitted yet. Treat the first print as
  a prototype, the same as the board.
* The board has no mounting hole in its top-right corner. Upstream used the
  UDA1334A audio board's hole there, and that board is gone. A rest post in the
  front shell supports that corner instead.

Licence: CC BY-SA 4.0, like the rest of the hardware.
