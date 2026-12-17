#!/usr/bin/env python3
"""Turn the OpenSpand V1.31 PCB into the OpenSpand Respin PCB.

step 1 (this file): strip removed parts + orphaned copper, re-net the board
from the respin netlist, place the new through-hole parts, fix silkscreen.
Routing of the few new connections is done by route.py afterwards.

usage: pcb_respin.py in.kicad_pcb netlist.xml out.kicad_pcb
"""
import sys
import xml.etree.ElementTree as ET

import pcbnew
from pcbnew import FromMM as MM, ToMM

import route

LIB = "OpenSpand_Respin"
LIBDIR = "OpenSpand_Respin.pretty"
# pcbnew's SWIG wrapper loses its type table when removed items are garbage
# collected, so everything taken off the board is parked here.
GRAVEYARD = []
REMOVE = {"J8", "J4", "Joy1", "J1", "J6", "SDCard0", "C1", "C4", "C5"}

# +5V copper (RTC feed) that runs where the SD module header has to go; it is
# taken out here and the +5V link is re-made through J3 by route.py.
# (layer or "via", x1, y1, x2, y2) in mm, upstream coordinates
CLEAR_FOR_J3 = [
    ("B.Cu", 166.82, 78.94, 176.54, 78.94),
    ("B.Cu", 176.64, 79.04, 176.54, 78.94),
    ("via", 176.64, 79.04, None, None),
    ("F.Cu", 176.66, 79.06, 176.64, 79.04),
    ("F.Cu", 176.66, 84.68, 176.66, 79.06),
]

# new / replaced through-hole parts:
#   ref -> (footprint, preferred x, y, rotation, search window x0, x1, y0, y1)
# the placer picks the free spot (no other-net copper within the clearance on
# either outer layer, no overlap with another part) nearest the preferred one.
PLACE = {
    "J3": ("MicroSD_Module_SPI_1x06", 171.45, 67.95, 0, 169.5, 175.0, 66.5, 70.0),
    "C1": ("CP_Radial_D5.0mm_P2.00mm", 127.2, 86.5, 0, 110.0, 136.0, 76.0, 92.0),
    "C4": ("CP_Radial_D5.0mm_P2.00mm", 196.0, 91.5, 0, 186.0, 205.0, 85.0, 97.0),
    "C5": ("C_Disc_D3.0mm_W1.6mm_P2.50mm", 129.8, 125.36, 0, 110.0, 140.0, 108.0, 128.0),
}


def load_netlist(path):
    root = ET.parse(path).getroot()
    comps = {}
    for c in root.iter("comp"):
        comps[c.get("ref")] = {
            "value": c.findtext("value"),
            "fp": c.findtext("footprint"),
            "descr": c.findtext("description"),
            "uuid": [x.text for x in c.iter("tstamps")][0] if list(c.iter("tstamps")) else None,
        }
    pins = {}
    for n in root.iter("net"):
        for node in n.iter("node"):
            name = n.get("name")
            if name.startswith("/"):             # "//IOREQ" -> "/{slash}IOREQ"
                name = "/" + name[1:].replace("/", "{slash}")
            pins.setdefault(node.get("ref"), {}).setdefault(node.get("pin"), name)
    return comps, pins


def pt_on_track_end(t, p, tol):
    return (abs(t.GetStart().x - p.x) <= tol and abs(t.GetStart().y - p.y) <= tol) or \
           (abs(t.GetEnd().x - p.x) <= tol and abs(t.GetEnd().y - p.y) <= tol)


def strip_dangling(board, dead):
    """Remove copper that only led to removed parts.

    `dead` is a list of (x, y, layer-or-None) points where removed pads or
    tracks used to be.  Starting from those points only, tracks whose end is
    left touching nothing are removed, and vias that are left joining fewer
    than two layers are removed; the walk continues from whatever was
    removed.  Copper not reachable from a dead point is never touched.
    """
    tol = MM(0.05)
    removed = 0

    def near(a, b):
        return abs(a.x - b.x) <= tol and abs(a.y - b.y) <= tol

    def on_track(o, p):
        a, b = o.GetStart(), o.GetEnd()
        dx, dy = b.x - a.x, b.y - a.y
        L2 = dx * dx + dy * dy
        if L2 == 0:
            return near(a, p)
        t = max(0.0, min(1.0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L2))
        cx, cy = a.x + t * dx, a.y + t * dy
        return (cx - p.x) ** 2 + (cy - p.y) ** 2 <= tol * tol

    def live_links(p, net, layer, skip):
        """Layers on which something of `net` touches point p."""
        layers = set()
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if pad.GetNetCode() == net and pad.HitTest(p):
                    if layer is None or pad.IsOnLayer(layer):
                        layers.add("pad")
        for o in board.GetTracks():
            if o.m_Uuid.AsString() == skip or o.GetNetCode() != net:
                continue
            if o.GetClass() == "PCB_VIA":
                if o.HitTest(p) and layer is not None:
                    layers.add("via")
            elif (layer is None or o.GetLayer() == layer) and on_track(o, p):
                layers.add(o.GetLayer())
        return layers

    queue = list(dead)
    while queue:
        x, y, ly = queue.pop()
        p = pcbnew.VECTOR2I(x, y)
        for t in list(board.GetTracks()):
            net = t.GetNetCode()
            uid = t.m_Uuid.AsString()
            if t.GetClass() == "PCB_VIA":
                if not t.HitTest(p):
                    continue
                links = live_links(t.GetPosition(), net, None, uid)
                if "pad" in links or len(links) >= 2 or in_zone(board, t.GetPosition(), net):
                    continue
                board.Remove(t)
                GRAVEYARD.append(t)
                removed += 1
                queue.append((t.GetPosition().x, t.GetPosition().y, None))
                continue
            if ly is not None and t.GetLayer() != ly:
                continue
            for end, other in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
                if not near(end, p):
                    continue
                if live_links(end, net, t.GetLayer(), uid) or in_zone(board, end, net, t.GetLayer()):
                    continue
                board.Remove(t)
                GRAVEYARD.append(t)
                removed += 1
                queue.append((other.x, other.y, t.GetLayer()))
                queue.append((other.x, other.y, None))
                break
    return removed


def in_zone(board, p, net, layer=None):
    for z in board.Zones():
        if z.GetNetCode() != net:
            continue
        for ly in z.GetLayerSet().Seq():
            if layer is not None and ly != layer:
                continue
            if z.HitTestFilledArea(ly, p):
                return True
    return False


def main(src, netxml, dst):
    board = pcbnew.LoadBoard(src)
    comps, pins = load_netlist(netxml)

    dead = []
    # 1. remove parts
    for fp in list(board.GetFootprints()):
        if fp.GetReference() in REMOVE:
            for pad in fp.Pads():
                dead.append((pad.GetPosition().x, pad.GetPosition().y, None))
            board.Remove(fp)
            GRAVEYARD.append(fp)

    # 2. re-net every remaining pad from the respin netlist
    nets = {}

    def net(name):
        if name not in nets:
            nets[name] = board.FindNet(name)
        if nets[name] is None:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    for fp in list(board.GetFootprints()):
        rf = fp.GetReference()
        for p in list(fp.Pads()):
            nm = pins.get(rf, {}).get(p.GetNumber())
            if nm is None:
                continue
            if nm.startswith("unconnected-") and \
                    (p.GetNetCode() == 0 or p.GetNetname().startswith("unconnected-")):
                continue                       # keep upstream's no-net pads as they are
            if p.GetNetname() != nm:
                p.SetNet(net(nm))

    # 3. tracks on nets that no longer exist anywhere -> remove; then dangling
    live = {p.GetNetCode() for fp in board.GetFootprints() for p in fp.Pads()}
    for t in list(board.GetTracks()):
        if t.GetNetCode() not in live:
            if t.GetClass() == "PCB_VIA":
                dead.append((t.GetPosition().x, t.GetPosition().y, None))
            else:
                dead += [(t.GetStart().x, t.GetStart().y, None), (t.GetEnd().x, t.GetEnd().y, None)]
            board.Remove(t)
            GRAVEYARD.append(t)
    def mm2(v):
        return round(ToMM(v), 2)

    for t in list(board.GetTracks()):
        for ly, x1, y1, x2, y2 in CLEAR_FOR_J3:
            if t.GetClass() == "PCB_VIA" and ly == "via":
                hit = (mm2(t.GetPosition().x), mm2(t.GetPosition().y)) == (x1, y1)
            elif t.GetClass() != "PCB_VIA" and ly == t.GetLayerName():
                ends = {(mm2(t.GetStart().x), mm2(t.GetStart().y)), (mm2(t.GetEnd().x), mm2(t.GetEnd().y))}
                hit = ends == {(x1, y1), (x2, y2)}
            else:
                hit = False
            if hit:
                if t.GetClass() == "PCB_VIA":
                    dead.append((t.GetPosition().x, t.GetPosition().y, None))
                else:
                    dead += [(t.GetStart().x, t.GetStart().y, None), (t.GetEnd().x, t.GetEnd().y, None)]
                board.Remove(t)
                GRAVEYARD.append(t)
                break
    print("dangling removed:", strip_dangling(board, dead))

    # 4. fix the self-intersecting top edge of the upstream outline
    for d in list(board.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_SEGMENT and \
                d.GetStart().y == d.GetEnd().y == MM(61.5):
            board.Remove(d)
            GRAVEYARD.append(d)
    top = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    top.SetLayer(pcbnew.Edge_Cuts)
    top.SetWidth(MM(0.1))
    top.SetStart(pcbnew.VECTOR2I(MM(110.5308), MM(61.5)))
    top.SetEnd(pcbnew.VECTOR2I(MM(204.5308), MM(61.5)))
    board.Add(top)

    # 5. place new parts
    grid = route.Grid(board)
    raw = route.build_maps(board, grid, 0.0)
    for rf, (fpname, x, y, rot, *win) in PLACE.items():
        fp = pcbnew.FootprintLoad(LIBDIR, fpname)
        fp.SetFPID(pcbnew.LIB_ID(LIB, fpname))
        board.Add(fp)
        fp.SetReference(rf)
        fp.SetValue(comps[rf]["value"])
        fp.SetField("Description", comps[rf]["descr"] or "")
        fp.SetOrientationDegrees(rot)
        if comps[rf]["uuid"]:
            fp.SetPath(pcbnew.KIID_PATH("/" + comps[rf]["uuid"]))
        for p in fp.Pads():
            p.SetNet(net(pins[rf][p.GetNumber()]))
        if rf == "C5":                     # value text would land on the edge fingers
            fp.Value().SetVisible(False)
        x, y = route.find_spot(board, grid, raw, fp, (x, y), win)
        print("placed %-3s at (%.2f, %.2f)" % (rf, x, y))

    # upstream left the edge connector footprint as "0" (schematic: ZXE0) and
    # the logo footprint unreferenced; fix both for a clean parity check
    for fp in board.GetFootprints():
        if fp.GetReference() == "0":
            fp.SetReference("ZXE0")
            fp.SetPath(pcbnew.KIID_PATH("/" + comps["ZXE0"]["uuid"]))
        elif fp.GetReference() == "":           # top-left mounting hole
            fp.SetReference("H1")
            fp.SetBoardOnly(True)
            fp.SetExcludedFromBOM(True)

    c5 = board.FindFootprintByReference("C5")
    ref = c5.Reference()
    ref.SetVisible(True)
    ref.SetLayer(pcbnew.F_SilkS)
    ref.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
    ref.SetTextThickness(MM(0.15))
    ref.SetPosition(c5.GetPosition() + pcbnew.VECTOR2I(MM(-2.6), 0))
    ref.SetTextAngleDegrees(0)

    tb = board.GetTitleBlock()
    tb.SetTitle("OpenSpand Respin (THT, no audio / joystick)")
    tb.SetDate("2026-12-16")
    tb.SetRevision("R1")
    tb.SetCompany("Derived from OpenSpand HW 1.3.1 by Adam Klotblixt & ZX-Team - CC BY-SA 4.0")

    # 6. footprint library ids -> project library
    for fp in board.GetFootprints():
        fpid = fp.GetFPID()
        fp.SetFPID(pcbnew.LIB_ID(LIB, str(fpid.GetLibItemName())))

    # upstream's unused edge-connector pins carry the old "0" reference
    for t in [n for n in board.GetNetsByName().keys()]:
        name = str(t)
        if name.startswith("unconnected-(0-"):
            board.FindNet(name).SetNetname(name.replace("unconnected-(0-", "unconnected-(ZXE0-"))

    # 7. drop nets nobody uses any more
    used = {p.GetNetCode() for fp in board.GetFootprints() for p in fp.Pads()} | \
           {t.GetNetCode() for t in board.GetTracks()} | {z.GetNetCode() for z in board.Zones()}
    board.RemoveUnusedNets(None)

    # 8. silkscreen
    for d in list(board.GetDrawings()):
        if d.GetClass() != "PCB_TEXT":
            continue
        if d.GetText() == "Digitized\nAudio":
            board.Remove(d)
            GRAVEYARD.append(d)
        elif d.GetText().startswith("OpenSpand 1.3.1"):
            w0 = d.GetBoundingBox().GetWidth()
            d.SetText("OpenSpand Respin")
            k = w0 / d.GetBoundingBox().GetWidth()       # keep the old width
            sz = d.GetTextSize()
            d.SetTextSize(pcbnew.VECTOR2I(int(sz.x * k), int(sz.y * k)))
            d.SetTextThickness(int(d.GetTextThickness() * k))

    fix_silk_text(board)
    fix_silk_outlines(board)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    board.Save(dst)


def _put(t, x, y, angle=None, hjust=None):
    if angle is not None:
        t.SetTextAngleDegrees(angle)
    if hjust is not None:
        t.SetHorizJustify(hjust)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))


def fix_silk_text(board):
    """Move silkscreen text off pads, other text and outlines, and out from
    under the plug-in modules (Pico2XL, Tiny RTC) where it would be hidden."""
    CENTER, LEFT, RIGHT = (pcbnew.GR_TEXT_H_ALIGN_CENTER, pcbnew.GR_TEXT_H_ALIGN_LEFT,
                           pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    fp = board.FindFootprintByReference

    # board title: front copy was under the Pico2XL (hidden once fitted, and
    # over its USB/value text); back copy ran over U2's pads
    for d in board.GetDrawings():
        if d.GetClass() == "PCB_TEXT" and d.GetText() == "OpenSpand Respin":
            d.SetText("OpenSpand\nRespin")
            d.SetTextSize(pcbnew.VECTOR2I(MM(3.5), MM(3.5)))
            d.SetTextThickness(MM(0.6))
            if d.GetLayer() == pcbnew.F_SilkS:
                _put(d, 126.0, 76.4, hjust=CENTER)       # free top-left corner
            else:
                _put(d, 155.0, 109.0, hjust=CENTER)      # bare underside of the Pico

    # Pico2XL value: horizontal, clear of the USB outline
    _put(fp("U3").Value(), 155.0, 96.6, angle=0, hjust=CENTER)

    # External SPI label sat on C3's value and J2 pin 1: put it above the header
    _put(fp("J2").Value(), 108.4, 87.0, angle=0, hjust=LEFT)

    # D2 reference sat on R3's value: put it inside the diode body
    _put(fp("D2").Reference(), 184.28, 121.0, angle=90, hjust=CENTER)
    for g in fp("D2").GraphicalItems():                  # cathode "K" hit R3 pad 1
        if g.GetClass() == "PCB_TEXT" and g.GetText() == "K":
            _put(g, 184.28, 113.2, angle=0, hjust=CENTER)

    # J7 value ran into J7's outline and the video socket pad
    _put(fp("J7").Value(), 188.6, 110.9, angle=0, hjust=RIGHT)

    # switch labels were cut by the RTC battery outline: put them inside it
    _put(fp("SW0").Value(), 150.6, 71.5, angle=0, hjust=CENTER)
    _put(fp("SW1").Value(), 159.6, 71.5, angle=0, hjust=CENTER)

    # I2C pull-up values were crossed by the RTC battery outline
    _put(fp("R1").Value(), 146.5, 88.1, angle=0, hjust=CENTER)
    _put(fp("R2").Value(), 163.5, 88.1, angle=0, hjust=CENTER)

    # mounting-hole reference printed on its own pad (clipped by the mask)
    fp("H1").Reference().SetVisible(False)


def fix_silk_outlines(board):
    """Video socket outline: drop the tab drawn past the board edge (the
    socket front overhangs it) and keep the 0.254 mm lines 0.15 mm (edge to edge) off the GND pads."""
    vc = board.FindFootprintByReference("VideoConnector1")
    P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
    for g in list(vc.GraphicalItems()):
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() != pcbnew.F_SilkS:
            continue
        (x1, y1), (x2, y2) = [(round(ToMM(v.x), 3), round(ToMM(v.y), 3))
                              for v in (g.GetStart(), g.GetEnd())]
        if max(x1, x2) > 206.2:                       # tab past the edge
            vc.Remove(g)
            GRAVEYARD.append(g)
        elif y1 == y2:                                # top / bottom: clear pad 2
            g.SetStart(P(200.1, y1))
            g.SetEnd(P(max(x1, x2), y1))
        else:                                         # right side: clear side pad 2
            top = min(y1, y2) < 117.7
            g.SetStart(P(x1, 112.62 if top else 119.8))
            g.SetEnd(P(x1, 115.6 if top else 122.78))


if __name__ == "__main__":
    main(*sys.argv[1:4])
