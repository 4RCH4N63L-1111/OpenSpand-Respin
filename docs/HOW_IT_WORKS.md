# How the OpenSpand (Respin) interface works

The OpenSpand has almost no glue logic. A single **RP2350B microcontroller**
(the Olimex Pico2-XL module, 48 GPIOs) sits directly on the ZX81 expansion bus
and *is* the ROM, the RAM, the video generator and the SD/RTC interface, all in
firmware. This respin keeps that architecture unchanged. Only the peripherals
around it were trimmed.

![Schematic](img/schematic.png)

## Block diagram

```
                        ZX81 / ZX80 edge connector (ZXE0)
   D0-D7  A0-A15  /MREQ /IORQ /RD /WR /M1 /RFSH /HALT /RESET  CLK 3.25 MHz
     |       |        |                                         |
     +-------+--------+------------ direct to GPIO -------------+
                              |
                     +--------+---------+         ROMCS, RAMCS --> +5 V
                     |   RP2350B        |         (internal ROM & RAM off)
                     |  Olimex Pico2-XL |
                     |                  |--GPIO12 sync--R5 470R--+--> composite
                     | core 1: Z80 bus  |--GPIO13 data--R4 270R--+    video (RCA)
                     | core 0: SD, RTC, |                        R3 75R + J7
                     |   config, USB    |--SPI1 GPIO28-31--> J3 micro-SD module
                     | PIO: video, line |                   (and J2 ext. SPI)
                     |   counter        |--I2C1 GPIO10/11--> U1 DS1307 + AT24C32
                     +--------+---------+                --> U2 MCP23009 (0x27)
                              |                               GP0 Config button
                       GPIO14/15 LEDs                         GP1 SPI_CS (J2)
                       GPIO8/9 UART --> J5                    GP3-7 open (was joystick)
                       GPIO21 /RESET <-- SW1, C5
```

## Memory: how "additional memory" is provided

On the edge connector, `ROMCS` (A5) and `RAMCS` (C26) are tied to the ZX81's own
+5 V. That permanently de-selects the ZX81's internal 8K ROM and 1K/2K RAM.
From then on, every memory cycle the Z80 makes is answered by the RP2350:

* **Core 1** runs a hard-real-time loop that watches `/MREQ`, `/RD`, `/WR`,
  `/M1` and `/RFSH` and the full 16-bit address bus (GPIO32–47).
  * **Read:** it drives the byte from its internal SRAM onto D0–D7 (GPIO0–7).
  * **Write:** it latches the byte into SRAM.
  * It also decodes the OpenSpand I/O ports on `/IORQ`.
* RAM is 1–56 KiB and mapped by `CONFIG "M=…"`, for example 16–48K for normal
  32K software or 8–40K for WRX hi-res. 8–16K bank switching is also available.
* The ROM image (ZX81, ZX80, Big Bang X2 or a file from SD) and the overlay ROM
  holding the SD commands are served from the same memory.
* To keep up with the 3.25 MHz Z80, the firmware runs the RP2350 overclocked
  to 208 MHz.

The Z80's `/RFSH` cycles are also decoded. That is how the ZX81's character
generator fetches, and so hi-res tricks such as WRX and CHR$64/128, work.

**Voltage levels.** The ZX81 bus is 5 V NMOS/TTL. The RP2350's GPIOs are
5 V-tolerant inputs while their 3.3 V supply is present. Their 3.3 V outputs
easily meet the Z80's 2.0 V input-high threshold. The 3.3 V rail is derived
from the ZX81's 5 V, so both come up together. This is the upstream design and
was not changed.

## Video

The RP2350 regenerates the ZX81 picture itself (most of the ULA's video logic is
emulated in a PIO program) and outputs composite video with a proper back porch
on two GPIOs through a resistor DAC:

| GPIO12 sync | GPIO13 data | Level into a 75 Ω TV | Meaning |
| --- | --- | --- | --- |
| 0 | 0 | 0.00 V | sync tip |
| 1 | 0 | 0.35 V | black |
| 1 | 1 | 0.94 V | white |

(ngspice results, see [TESTING.md](TESTING.md).) Jumper **J7 "Video75"** adds an
on-board 75 Ω termination (R3) for displays that don't terminate their input.
With J7 fitted *and* a terminating TV, the picture gets about half as bright,
so only fit J7 if the picture is too bright or smeared.

## SD card

SPI1 on GPIO28 (MISO), GPIO29 (CS), GPIO30 (SCK) and GPIO31 (MOSI) goes to the
6-pin micro-SD module header J3. The same MISO/MOSI/SCK lines also go to the
external-SPI header J2, whose chip select comes from the MCP23009.

| J3 pin | Module pin | Net | RP2350 |
| --- | --- | --- | --- |
| 1 | GND | GND | – |
| 2 | VCC | +5 V | – |
| 3 | MISO | SD_DI | GPIO28 (SPI1 RX) |
| 4 | MOSI | SD_DO | GPIO31 (SPI1 TX) |
| 5 | SCK | SD_CLK | GPIO30 (SPI1 SCK) |
| 6 | CS | SD_CS | GPIO29 |

(The upstream net names are from the card's point of view: `SD_DI` is the
data the RP2350 receives.)

The module has its own 3.3 V LDO (AMS1117) and a 74LVC125 buffer, and is fed
from the board's +5 V rail. Two consequences:
* The card's current no longer comes from the Pico2-XL's 3.3 V regulator.
* The module's MISO buffer is usually always enabled, so it does not release
  MISO when its CS is high. That is irrelevant to the firmware, which has no
  external SPI device yet. If you later put a second SPI device on J2, use a
  micro-SD module whose MISO tri-states, or a plain 3.3 V breakout.

## I2C devices (GPIO10 SDA, GPIO11 SCL, 400 kHz)

| Address | Device | Use |
| --- | --- | --- |
| 0x27 | MCP23009 (U2) | GP0 = Config button, GP1 = SPI_CS for J2, GP3–7 = joystick (now unconnected) |
| 0x50 | AT24C32 on the Tiny RTC module (U1) | Saved configuration (first 512 bytes) |
| 0x68 | DS1307 on the Tiny RTC module (U1) | Real-time clock |

The I2C bus and +5 V are also on J5, together with the UART (GPIO8 TX,
GPIO9 RX), for the optional Bluetooth keyboard satellite or a serial adapter.

## Power

* The ZX81's +5 V (edge pin A27) goes through **D2 (1N5817)** to the board's +5 V
  rail. That rail feeds:
  * the Pico2-XL's VBUS;
  * the Tiny RTC module;
  * the micro-SD module;
  * J2 and J5.
* The Pico2-XL makes the **+3.3 V** rail, which is an inner copper plane (In1) of
  the 4-layer board. In2 is a solid GND plane.
* D2 lets you power the board from the Pico2-XL's USB-C for firmware updates
  without back-feeding the ZX81.
* Bulk capacitors: C4 (47 µF) on +5 V and C1 (10 µF) on +3.3 V. C2/C3 are 100 nF
  decoupling.

Worst case simulated: a weak 4.75 V ZX81 supply and 400 mA total load still
leave 4.39 V on the rail. That is enough for the SD module's LDO to stay at or
near 3.3 V, and SD cards are specified down to 2.7 V.

## Reset and buttons

* **GPIO21** drives and senses the Z80 `/RESET` line.
* **SW1** pulls the line low directly.
* **C5 (1 µF)** gives power-on delay and debounce.
* **SW0 (Config)** is read through the MCP23009 every 5 ms.

What short, long and very long presses do is described in the upstream manual.

## Complete RP2350 pin map (unchanged from V1.31)

| GPIO | Function | GPIO | Function |
| --- | --- | --- | --- |
| 0–7 | Z80 D0–D7 | 24 | Z80 CLK (3.25 MHz) |
| 8 / 9 | UART1 TX / RX (J5) | 25–27 | *was I2S BCLK/WS/DOUT, now no-connect* |
| 10 / 11 | I2C1 SDA / SCL | 28 | SPI1 MISO (SD_DI) |
| 12 | Video sync | 29 | SD card CS |
| 13 | Video data | 30 | SPI1 SCK |
| 14 / 15 | LED red / green (PWM) | 31 | SPI1 MOSI (SD_DO) |
| 16 | /HALT | 32–47 | Z80 A0–A15 |
| 17 / 18 | /MREQ, /IORQ | | |
| 19 / 20 | /RD, /WR | | |
| 21 | /RESET | | |
| 22 / 23 | /M1, /RFSH | | |
