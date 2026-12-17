#!/usr/bin/env python3
"""Generate the through-hole footprints added for the OpenSpand Respin.

usage: make_footprints.py <OpenSpand_Respin.pretty>
"""
import os
import sys
import uuid


_n = [0]


def u():
    _n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "openspand-respin-fp-%d" % _n[0]))


def text(kind, val, x, y, layer, hide=False, size=1.0):
    return ('\t(property "%s" "%s"\n\t\t(at %g %g 0)\n\t\t(layer "%s")%s\n\t\t(uuid "%s")\n'
            '\t\t(effects (font (size %g %g) (thickness 0.15)))\n\t)\n'
            % (kind, val, x, y, layer, "\n\t\t(hide yes)" if hide else "", u(), size, size))


def line(x1, y1, x2, y2, layer, w=0.12):
    return ('\t(fp_line (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (layer "%s") (uuid "%s"))\n'
            % (x1, y1, x2, y2, w, layer, u()))


def rect(x1, y1, x2, y2, layer, w=0.12):
    return ('\t(fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s") (uuid "%s"))\n'
            % (x1, y1, x2, y2, w, layer, u()))


def circle(cx, cy, rad, layer, w=0.12):
    return ('\t(fp_circle (center %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s") (uuid "%s"))\n'
            % (cx, cy, cx + rad, cy, w, layer, u()))


def ftext(s, x, y, layer, size=0.8, rot=0):
    return ('\t(fp_text user "%s" (at %g %g %g) (layer "%s") (uuid "%s")\n'
            '\t\t(effects (font (size %g %g) (thickness 0.15)))\n\t)\n'
            % (s, x, y, rot, layer, u(), size, size))


def pad(num, x, y, size, drill, shape):
    return ('\t(pad "%s" thru_hole %s (at %g %g) (size %g %g) (drill %g) (layers "*.Cu" "*.Mask")'
            ' (remove_unused_layers no) (uuid "%s"))\n' % (num, shape, x, y, size, size, drill, u()))


def footprint(name, descr, tags, body):
    return ('(footprint "%s"\n\t(version 20241229)\n\t(generator "pcbnew")\n\t(generator_version "9.0")\n'
            '\t(layer "F.Cu")\n\t(descr "%s")\n\t(tags "%s")\n%s\t(attr through_hole)\n%s)\n'
            % (name, descr, tags, "", body))


def cp_radial(d, pitch, drill=0.8, padsz=1.6):
    name = "CP_Radial_D%.1fmm_P%.2fmm" % (d, pitch)
    cx = pitch / 2
    r = d / 2
    b = text("Reference", "REF**", cx, -r - 1.25, "F.SilkS")
    b += text("Value", name, cx, r + 1.25, "F.Fab")
    b += text("Footprint", "", 0, 0, "F.Fab", True)
    b += circle(cx, 0, r + 0.12, "F.SilkS")
    b += circle(cx, 0, r, "F.Fab", 0.1)
    b += circle(cx, 0, r + 0.25, "F.CrtYd", 0.05)
    # "+" marking next to pad 1 (outside the body)
    px, py = cx - r - 0.9, -r + 0.6
    b += line(px - 0.5, py, px + 0.5, py, "F.SilkS")
    b += line(px, py - 0.5, px, py + 0.5, "F.SilkS")
    b += ftext("${REFERENCE}", cx, 0, "F.Fab", 0.8)
    b += pad("1", 0, 0, padsz, drill, "rect")
    b += pad("2", pitch, 0, padsz, drill, "circle")
    return name, footprint(name, "CP, Radial series, Radial, pin pitch=%gmm, diameter=%gmm, Electrolytic Capacitor"
                           % (pitch, d), "CP Radial series Radial pin pitch %gmm diameter %gmm Electrolytic Capacitor"
                           % (pitch, d), b)


def microsd_module():
    """Catalex / HW-125 style SPI micro-SD module, 1x06 2.54 mm header.

    Pin 1 at the origin, pins run downward (+Y).  The module body (about
    42 x 24 mm) extends to +X, the card slot is at the far (+X) end.
    """
    name = "MicroSD_Module_SPI_1x06"
    labels = ["GND", "VCC", "MISO", "MOSI", "SCK", "CS"]
    b = text("Reference", "REF**", 9.0, -3.85, "F.SilkS")
    b += text("Value", "MicroSD_Module", 20, 6.35, "F.Fab")
    b += text("Footprint", "", 0, 0, "F.Fab", True)
    x0, x1 = -2.5, 39.5        # body outline (42 mm)
    y0, y1 = 6.35 - 12, 6.35 + 12   # 24 mm wide, centred on the header
    b += rect(x0, y0, x1, y1, "F.Fab", 0.1)
    b += rect(x0 - 0.25, y0 - 0.25, x1 + 0.25, y1 + 0.25, "F.CrtYd", 0.05)
    # silk: body outline (kept on the board: the card end overhangs the PCB
    # edge, which is 36 mm from pin 1 on the OpenSpand Respin) + card marker.
    # The lines stop 2 mm short of the edge so they clear its rounded corner.
    xs = 34.0
    b += line(x0 - 0.12, y0 - 0.12, xs, y0 - 0.12, "F.SilkS")
    b += line(x0 - 0.12, y1 + 0.12, xs, y1 + 0.12, "F.SilkS")
    b += line(x0 - 0.12, y0 - 0.12, x0 - 0.12, y1 + 0.12, "F.SilkS")
    b += line(26.5, 0.35, xs, 0.35, "F.SilkS")
    b += line(26.5, 12.35, xs, 12.35, "F.SilkS")
    b += line(26.5, 0.35, 26.5, 12.35, "F.SilkS")
    b += ftext("micro-SD", 31.5, 6.35, "F.SilkS", 1.0, 90)
    b += ftext("SD module", 18, y0 + 1.6, "F.SilkS", 1.0)
    b += line(-1.27, -1.27, 1.27, -1.27, "F.SilkS")   # pin-1 bar
    for i, lab in enumerate(labels):
        b += ftext(lab, 3.8, i * 2.54, "F.SilkS", 1.0)
        b += pad(str(i + 1), 0, i * 2.54, 1.7, 1.0, "rect" if i == 0 else "circle")
    return name, footprint(name, "SPI micro-SD card module (HW-125 / Catalex type, 5 V supply, on-board 3.3 V regulator "
                           "and level buffer), 1x06 2.54 mm header: GND VCC MISO MOSI SCK CS",
                           "micro SD module SPI HW-125 Catalex", b)


if __name__ == "__main__":
    out = sys.argv[1]
    for name, data in (cp_radial(5.0, 2.0), microsd_module()):
        with open(os.path.join(out, name + ".kicad_mod"), "w") as f:
            f.write(data)
        print("wrote", name)
