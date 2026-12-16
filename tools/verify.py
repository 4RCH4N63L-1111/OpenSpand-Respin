#!/usr/bin/env python3
"""Pad-by-pad comparison of the upstream V1.31 board and the respin board.

For every part present on both boards, every pad's net is compared.  Any
difference that is not one of the intended changes is reported as FAIL.
Also checks that every multi-pad net on the respin board is a single copper
island (no opens) using KiCad's own connectivity.

usage: verify.py upstream.kicad_pcb respin.kicad_pcb
"""
import sys

import pcbnew

# intended changes: (ref, pad) -> net on the respin board
EXPECTED = {("U2", n): "unconnected" for n in ("11", "12", "13", "14", "15")}
EXPECTED.update({("U3", n): "unconnected" for n in ("25", "26", "27")})
RENAMED_REFS = {"0": "ZXE0", "": "H1"}
REMOVED = {"J8", "J4", "Joy1", "J1", "J6", "SDCard0"}
NEW = {"J3": {"1": "GND", "2": "+5V", "3": "/SD_DI", "4": "/SD_DO", "5": "/SD_CLK", "6": "SD_CS"}}
REPLACED = {"C1": {"1": "+3.3V", "2": "GND"}, "C4": {"1": "+5V", "2": "GND"},
            "C5": {"1": "/RST", "2": "GND"}}


def norm(n):
    return "unconnected" if n.startswith("unconnected-") or n == "" else n


def pads(board):
    out = {}
    for fp in board.GetFootprints():
        rf = RENAMED_REFS.get(fp.GetReference(), fp.GetReference())
        for p in fp.Pads():
            out.setdefault((rf, p.GetNumber()), set()).add(norm(p.GetNetname()))
    return out


def main(up_path, new_path):
    up, new = pcbnew.LoadBoard(up_path), pcbnew.LoadBoard(new_path)
    a, b = pads(up), pads(new)
    fails = 0
    checked = 0
    for key, nets in sorted(a.items()):
        rf, num = key
        if rf in REMOVED or rf in REPLACED:
            if key in b and rf in REMOVED:
                print("FAIL removed part still present:", key)
                fails += 1
            continue
        if key not in b:
            print("FAIL pad missing on respin:", key)
            fails += 1
            continue
        want = {EXPECTED[key]} if key in EXPECTED else nets
        checked += 1
        if b[key] != want:
            print("FAIL %s.%s upstream %s respin %s" % (rf, num, sorted(nets), sorted(b[key])))
            fails += 1
    for rf, m in list(NEW.items()) + list(REPLACED.items()):
        for num, net in m.items():
            checked += 1
            if b.get((rf, num)) != {net}:
                print("FAIL %s.%s expected %s got %s" % (rf, num, net, b.get((rf, num))))
                fails += 1
    # replaced parts sit on the same nets as upstream
    for rf, m in REPLACED.items():
        for num, net in m.items():
            if a.get((rf, num)) != {net}:
                print("FAIL upstream %s.%s was %s, not %s" % (rf, num, a.get((rf, num)), net))
                fails += 1

    # SMD check: no SMD copper pads except the card-edge fingers
    for fp in new.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and fp.GetReference() != "ZXE0":
                print("FAIL SMD pad on", fp.GetReference(), p.GetNumber())
                fails += 1

    # opens: every net with 2+ pads must be one connected cluster
    new.BuildConnectivity()
    conn = new.GetConnectivity()
    opens = conn.GetUnconnectedCount(False)
    if opens:
        print("FAIL %d unconnected items" % opens)
        fails += 1

    print("checked %d pads, %d footprints; unconnected=%d; failures=%d"
          % (checked, len(list(new.GetFootprints())), opens, fails))
    print("PASS" if not fails else "FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
