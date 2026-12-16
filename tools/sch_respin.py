#!/usr/bin/env python3
"""Turn the OpenSpand V1.31 schematic into the OpenSpand Respin schematic.

* removes the audio (J8 UDA1334 I2S DAC, J4 sampled-audio header) and the
  joystick (Joy1 DE9, J1/J6 joystick +5V jumpers),
* replaces the SMD SD-card socket with a 6-pin through-hole header for a
  standard SPI micro-SD module,
* moves C1/C4/C5 from 1210 SMD to radial through-hole parts,
* removes the wires, labels and power flags left dangling, and puts
  no-connect flags on the MCU/expander pins that no longer go anywhere.

usage: sch_respin.py in.kicad_sch out.kicad_sch
"""
import copy
import math
import sys
import uuid as uuidlib

import sx
from sx import Q

LIB = "OpenSpand_Respin"
REMOVE_REFS = {"J8", "J4", "Joy1", "J1", "J6", "SDCard0"}
REMOVE_LABELS = {"JOY_U", "JOY_D", "JOY_L", "JOY_R", "JOY_F", "I2S_BCLK",
                 "I2S_WS", "I2S_DOUT", "L_OUT", "R_OUT", "3Vout", "AGND", "GND"}
# pins that lose their only connection -> explicit no-connect flags
NC_PINS = {("U2", n) for n in ("11", "12", "13", "14", "15")} | \
          {("U3", n) for n in ("25", "26", "27")}

FOOTPRINT = {
    "C1": "CP_Radial_D5.0mm_P2.00mm",
    "C4": "CP_Radial_D5.0mm_P2.00mm",
    "C5": "C_Disc_D3.0mm_W1.6mm_P2.50mm",
}
VALUE = {"C1": "10uF 16V", "C4": "47uF 16V", "C5": "1uF 50V X7R"}


_NS = uuidlib.UUID("6f70656e-7370-616e-642d-726573706e31")
_n = [0]


def uid():
    """Deterministic UUIDs so re-running the script keeps sheet<->board links."""
    _n[0] += 1
    return Q(str(uuidlib.uuid5(_NS, "openspand-respin-%d" % _n[0])))


def r(v):
    return round(float(v), 3)


def at(node):
    a = sx.find(node, "at")
    return (r(a[1]), r(a[2]), r(a[3]) if len(a) > 3 else 0.0)


def ref(sym):
    return str(sx.prop(sym, "Reference")[2])


def lib_pins(libsym, unit):
    """[(number, x, y)] of a library symbol for the given unit (lib coords)."""
    out = []
    base = str(libsym[1]).split(":")[-1]
    for sub in sx.findall(libsym, "symbol"):
        name = str(sub[1])
        u = int(name[len(base) + 1:].split("_")[0])
        if u not in (0, unit):
            continue
        for p in sx.findall(sub, "pin"):
            a = sx.find(p, "at")
            num = sx.find(p, "number")[1]
            out.append((str(num), float(a[1]), float(a[2])))
    return out


def sym_pins(sym, libs):
    """Absolute connection points of a placed symbol: {pin_number: (x, y)}."""
    lid = str(sx.find(sym, "lib_id")[1])
    lib = libs.get(lid) or libs[lid.split(":")[-1]]
    unit = int(sx.find(sym, "unit")[1])
    X, Y, rot = at(sym)
    mir = sx.find(sym, "mirror")
    res = []
    for num, x, y in lib_pins(lib, unit):
        y = -y                              # library y is up, sheet y is down
        c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
        x, y = x * c + y * s, -x * s + y * c   # rotate CCW on screen
        if mir is not None and mir[1] == "x":
            y = -y
        if mir is not None and mir[1] == "y":
            x = -x
        res.append((num, (r(X + x), r(Y + y))))
    return res


def wire_pts(w):
    return [(r(p[1]), r(p[2])) for p in sx.find(w, "pts")[1:]]


def on_seg(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    if abs((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) > 1e-3:
        return False
    return min(x1, x2) - 1e-3 <= x <= max(x1, x2) + 1e-3 and \
        min(y1, y2) - 1e-3 <= y <= max(y1, y2) + 1e-3


def main(src, dst):
    t = sx.parse(open(src).read())
    libsec = sx.find(t, "lib_symbols")
    libs = {str(s[1]): s for s in libsec[1:]}

    # ---- 1. remove the parts -------------------------------------------
    t[:] = [x for x in t if not (sx.head(x) == "symbol" and ref(x) in REMOVE_REFS)]
    t[:] = [x for x in t if not (sx.head(x) == "label" and str(x[1]) in REMOVE_LABELS)]

    # ---- 2. iteratively strip what is left dangling ---------------------
    changed = True
    while changed:
        changed = False
        syms = sx.findall(t, "symbol")
        pins = []
        for s in syms:
            pins += [p for _, p in sym_pins(s, libs)]
        pins = set(pins)
        wires = sx.findall(t, "wire")
        segs = [wire_pts(w) for w in wires]
        bus_segs = [wire_pts(b) for b in sx.findall(t, "bus")]
        lab_pts = {at(x)[:2] for x in t if sx.head(x) in ("label", "global_label")}
        nc_pts = {at(x)[:2] for x in sx.findall(t, "no_connect")}
        be_pts = set()
        for b in sx.findall(t, "bus_entry"):
            x, y, _ = at(b)
            sz = sx.find(b, "size")
            be_pts |= {(x, y), (r(x + float(sz[1])), r(y + float(sz[2])))}

        def touches(p, skip=None):
            if p in pins or p in lab_pts or p in nc_pts or p in be_pts:
                return True
            for i, sg in enumerate(segs):
                if i != skip and on_seg(p, sg[0], sg[1]):
                    return True
            return False

        keep = []
        for x in t:
            h = sx.head(x)
            if h == "wire":
                i = wires.index(x)
                a, b = segs[i]
                if not (touches(a, i) and touches(b, i)):
                    changed = True
                    continue
            elif h in ("label", "global_label"):
                p = at(x)[:2]
                if p not in pins and not any(on_seg(p, *sg) for sg in segs + bus_segs):
                    changed = True
                    continue
            elif h == "symbol" and ref(x).startswith("#PWR"):
                p = sym_pins(x, libs)[0][1]
                if not any(on_seg(p, *sg) for sg in segs) and \
                        sum(1 for q in pins if q == p) and \
                        not any(p == q for s in syms if s is not x
                                for _, q in sym_pins(s, libs)):
                    changed = True
                    continue
            elif h == "no_connect":
                if at(x)[:2] not in pins:
                    changed = True
                    continue
            keep.append(x)
        t[:] = keep

    # junctions that no longer join three or more things
    segs = [wire_pts(w) for w in sx.findall(t, "wire")]
    pins = []
    for s in sx.findall(t, "symbol"):
        pins += [p for _, p in sym_pins(s, libs)]
    keep = []
    for x in t:
        if sx.head(x) == "junction":
            p = at(x)[:2]
            n = sum(2 if (on_seg(p, *sg) and p not in sg) else (1 if p in sg else 0) for sg in segs)
            n += pins.count(p)
            if n < 3:
                continue
        keep.append(x)
    t[:] = keep

    # ---- 3. no-connect flags on orphaned pins ---------------------------
    bysym = {ref(s): s for s in sx.findall(t, "symbol")}
    segs = [wire_pts(w) for w in sx.findall(t, "wire")]
    for rf, num in sorted(NC_PINS):
        p = dict(sym_pins(bysym[rf], libs))[num]
        if any(on_seg(p, *sg) for sg in segs):
            raise SystemExit("pin %s.%s still wired" % (rf, num))
        t.insert(t.index(sx.find(t, "sheet_instances")),
                 ["no_connect", ["at", str(p[0]), str(p[1])], ["uuid", uid()]])

    # ---- 4. new micro-SD module header (J3) -----------------------------
    c02 = libs["Library.1.3.1:Conn_01x02"]
    c06 = copy.deepcopy(c02)
    c06[1] = Q("Library.1.3.1:Conn_01x06")
    sx.prop(c06, "Value")[2] = Q("Conn_01x06")
    sx.find(sx.prop(c06, "Value"), "at")[2] = "-17.78"
    sx.prop(c06, "Description")[2] = Q("Generic connector, single row, 01x06")
    sx.prop(c06, "ki_fp_filters")[2] = Q("*_1x??_* MicroSD_Module*")
    body = sx.find(c06, "symbol")
    body[1] = Q("Conn_01x06_1_1")
    rects = sx.findall(body, "rectangle")
    pin_t = sx.findall(body, "pin")[0]
    sx.find(rects[0], "end")[2] = "-13.97"
    body[:] = [x for x in body if sx.head(x) not in ("rectangle", "pin")]
    body.append(rects[0])
    for n in range(6):
        y = -2.54 * n
        rc = copy.deepcopy(rects[1])
        sx.find(rc, "start")[2] = str(r(y + 0.127))
        sx.find(rc, "end")[2] = str(r(y - 0.127))
        body.append(rc)
    for n in range(6):
        p = copy.deepcopy(pin_t)
        sx.find(p, "at")[2] = str(r(-2.54 * n))
        sx.find(p, "name")[1] = Q("Pin_%d" % (n + 1))
        sx.find(p, "number")[1] = Q(str(n + 1))
        body.append(p)
    libsec.append(c06)
    libs[str(c06[1])] = c06

    j7 = bysym["J7"]
    proj = sx.find(sx.find(j7, "instances"), "project")
    project_name, root_path = proj[1], sx.find(proj, "path")[1]
    JX, JY = 156.21, 27.94                      # where the SD socket used to be
    j3 = copy.deepcopy(j7)
    j3[:] = [x for x in j3 if sx.head(x) != "mirror"]
    sx.find(j3, "lib_id")[1] = Q("Library.1.3.1:Conn_01x06")
    sx.find(j3, "at")[1:] = [str(JX), str(JY), "0"]
    sx.find(j3, "uuid")[1] = uid()
    for name, val, dx, dy, hide in (
            ("Reference", "J3", 0, -2.54, False),
            ("Value", "MicroSD_Module", 0, 16.51, False),
            ("Footprint", LIB + ":MicroSD_Module_SPI_1x06", 0, 0, True)):
        pr = sx.prop(j3, name)
        pr[2] = Q(val)
        sx.find(pr, "at")[1:] = [str(r(JX + dx)), str(r(JY + dy)), "0"]
    sx.prop(j3, "Description")[2] = Q(
        "Micro-SD card SPI module (HW-125 / Catalex type): GND, VCC(5V), MISO, MOSI, SCK, CS")
    j3[:] = [x for x in j3 if sx.head(x) != "pin"]
    ins = sx.find(j3, "instances")
    for n in range(6):
        j3.insert(j3.index(ins), ["pin", Q(str(n + 1)), ["uuid", uid()]])
    sx.find(sx.find(sx.find(ins, "project"), "path"), "reference")[1] = Q("J3")
    t.insert(t.index(sx.find(t, "sheet_instances")), j3)
    jp = dict(sym_pins(j3, libs))

    def add_label(name, p):
        t.insert(t.index(sx.find(t, "sheet_instances")),
                 ["label", Q(name), ["at", str(p[0]), str(p[1]), "180"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "right", "bottom"]],
                  ["uuid", uid()]])

    def add_wire(a, b):
        t.insert(t.index(sx.find(t, "sheet_instances")),
                 ["wire", ["pts", ["xy", str(a[0]), str(a[1])], ["xy", str(b[0]), str(b[1])]],
                  ["stroke", ["width", "0"], ["type", "default"]], ["uuid", uid()]])

    pwr_n = [100]

    def add_power(kind, p, rot):
        src = next(s for s in sx.findall(t, "symbol")
                   if str(sx.find(s, "lib_id")[1]) == "Library.1.3.1:" + kind)
        s = copy.deepcopy(src)
        sx.find(s, "at")[1:] = [str(p[0]), str(p[1]), str(rot)]
        sx.find(s, "uuid")[1] = uid()
        pwr_n[0] += 1
        rf = "#PWR%03d" % pwr_n[0]
        sx.prop(s, "Reference")[2] = Q(rf)
        for pr in sx.findall(s, "property"):
            sx.find(pr, "at")[1:3] = [str(p[0]), str(p[1])]
        for pn in sx.findall(s, "pin"):
            sx.find(pn, "uuid")[1] = uid()
        sx.find(sx.find(sx.find(sx.find(s, "instances"), "project"), "path"), "reference")[1] = Q(rf)
        t.insert(t.index(sx.find(t, "sheet_instances")), s)

    def stub(n, length=5.08):
        a = jp[n]
        b = (r(a[0] - length), a[1])
        add_wire(a, b)
        return b

    add_power("GND", stub("1", 7.62), 270)     # symbol points left
    add_power("+5V", stub("2", 15.24), 90)     # symbol points left, clear of GND
    add_label("SD_DI", stub("3"))       # module MISO -> GPIO28 (SPI1 RX)
    add_label("SD_DO", stub("4"))       # module MOSI <- GPIO31 (SPI1 TX)
    add_label("SD_CLK", stub("5"))      # module SCK  <- GPIO30
    gl = copy.deepcopy(next(x for x in sx.findall(t, "global_label") if x[1] == "SD_CS"))
    p6 = stub("6")
    sx.find(gl, "at")[1:] = [str(p6[0]), str(p6[1]), "180"]
    eff = sx.find(gl, "effects")
    eff[:] = [x for x in eff if sx.head(x) != "justify"] + [["justify", "right"]]
    sx.find(gl, "uuid")[1] = uid()
    for pr in sx.findall(gl, "property"):
        sx.find(pr, "at")[1:3] = [str(p6[0]), str(p6[1])]
    t.insert(t.index(sx.find(t, "sheet_instances")), gl)

    # ---- 5. footprints / values, library nicknames, title ---------------
    for s in sx.findall(t, "symbol"):
        rf = ref(s)
        fp = sx.prop(s, "Footprint")
        if rf in ("OH1", "OH2"):          # schematic-only logo; footprint never existed
            fp[2] = Q("")
        elif rf in FOOTPRINT:
            fp[2] = Q(LIB + ":" + FOOTPRINT[rf])
            sx.prop(s, "Value")[2] = Q(VALUE[rf])
        elif str(fp[2]):
            fp[2] = Q(LIB + ":" + str(fp[2]).split(":")[1])
        if rf == "C5":
            sx.find(s, "lib_id")[1] = Q("Library.1.3.1:C")
            sx.prop(s, "Description")[2] = Q("Unpolarized capacitor")
        if rf in ("C1", "C4", "C5", "J3"):           # empty sim fields only
            s[:] = [x for x in s if not (sx.head(x) == "property" and x[1] in ("Sim.Device", "Sim.Pins")
                                         and not str(x[2]))]
    used = {str(sx.find(s, "lib_id")[1]) for s in sx.findall(t, "symbol")}
    libsec[1:] = [s for s in libsec[1:] if str(s[1]) in used or ":" not in str(s[1])]

    tb = sx.find(t, "title_block")
    sx.find(tb, "title")[1] = Q("OpenSpand Respin (THT, no audio / joystick)")
    sx.find(tb, "date")[1] = Q("2026-12-16")
    sx.find(tb, "rev")[1] = Q("R1")
    for c in sx.findall(tb, "comment"):
        tb.remove(c)
    tb += [["comment", "1", Q("Derived from OpenSpand HW 1.3.1 by Adam Klotblixt & ZX-Team")],
           ["comment", "2", Q("Removed: I2S DAC (J8), audio hdr (J4), joystick (Joy1, J1, J6)")],
           ["comment", "3", Q("SD socket -> SPI micro-SD module J3; C1/C4/C5 -> radial THT")]]

    out = sx.dump(t).replace('"Library.1.3.1:', '"' + LIB + ':')
    out = out.replace('(project "%s"' % project_name, '(project "OpenSpand_Respin"')
    open(dst, "w").write(out + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
