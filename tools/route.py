#!/usr/bin/env python3
"""Tiny two-layer grid router for the handful of new OpenSpand Respin links.

Existing copper is left untouched.  Each requested pad is routed (F.Cu/B.Cu,
45-degree, with vias) to the nearest existing copper of the same net, keeping
CLEAR mm away from copper of every other net and from the board edge.

usage: route.py board.kicad_pcb REF.PAD[:width_mm] ...
"""
import heapq
import math
import sys
from array import array

import pcbnew
from pcbnew import FromMM as MM, ToMM

RES = 0.1          # grid pitch, mm
CLEAR = 0.25       # copper clearance used by the router (rules say 0.2)
EDGE = 0.5         # copper to board edge
VIA_D, VIA_DRILL = 1.0, 0.4     # board netclass minimum via is 1.0 mm
NPTH_CLEAR = 1.0  # Pico2 XL footprint asks for 0.95 mm round its NPTH holes
HOLE_HOLE = 0.55  # hole-to-hole, rules say 0.5 (different net) / 0.254
VIA_COST = 60      # in grid steps
TURN_COST = 4
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
GRAVEYARD = []


class Grid:
    def __init__(self, board):
        bb = board.GetBoardEdgesBoundingBox()
        self.x0, self.y0 = ToMM(bb.GetX()), ToMM(bb.GetY())
        self.w = int(ToMM(bb.GetWidth()) / RES) + 2
        self.h = int(ToMM(bb.GetHeight()) / RES) + 2

    def cell(self, x, y):
        return int(round((x - self.x0) / RES)), int(round((y - self.y0) / RES))

    def xy(self, i, j):
        return self.x0 + i * RES, self.y0 + j * RES

    def new(self, v=0):
        return array("i", [v]) * (self.w * self.h)


def poly_cells(grid, poly):
    """Yield (i, j) grid cells whose centres lie inside a SHAPE_POLY_SET."""
    for o in range(poly.OutlineCount()):
        ch = poly.Outline(o)
        pts = [(ToMM(ch.CPoint(k).x), ToMM(ch.CPoint(k).y)) for k in range(ch.PointCount())]
        if len(pts) < 3:
            continue
        ys = [p[1] for p in pts]
        j0 = max(0, int(math.floor((min(ys) - grid.y0) / RES)))
        j1 = min(grid.h - 1, int(math.ceil((max(ys) - grid.y0) / RES)))
        n = len(pts)
        for j in range(j0, j1 + 1):
            y = grid.y0 + j * RES
            xs = []
            for k in range(n):
                (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % n]
                if (ya <= y < yb) or (yb <= y < ya):
                    xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                i0 = max(0, int(math.ceil((a - grid.x0) / RES)))
                i1 = min(grid.w - 1, int(math.floor((b - grid.x0) / RES)))
                for i in range(i0, i1 + 1):
                    yield i, j


def item_poly(item, layer, inflate):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, MM(inflate), MM(0.005), pcbnew.ERROR_OUTSIDE)
    return ps


def copper_items(board):
    for fp in board.GetFootprints():
        for p in fp.Pads():
            yield p
    for t in board.GetTracks():
        yield t


def build_maps(board, grid, inflate):
    """Per layer: 0 free, >0 the only net there, -1 several nets / no net."""
    maps = [grid.new() for _ in LAYERS]

    def mark(m, i, j, net):
        k = j * grid.w + i
        v = m[k]
        if v == 0:
            m[k] = net if net > 0 else -1
        elif v != net:
            m[k] = -1

    for it in copper_items(board):
        net = it.GetNetCode()
        for li, ly in enumerate(LAYERS):
            if not it.IsOnLayer(ly):
                continue
            for i, j in poly_cells(grid, item_poly(it, ly, inflate)):
                mark(maps[li], i, j, net)
        if it.GetClass() == "PAD" and it.GetDrillSizeX() > 0:     # holes, incl. NPTH
            r = ToMM(max(it.GetDrillSizeX(), it.GetDrillSizeY())) / 2 + inflate
            if it.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                r += NPTH_CLEAR - CLEAR
            cx, cy = ToMM(it.GetPosition().x), ToMM(it.GetPosition().y)
            ci, cj = grid.cell(cx, cy)
            n = int(r / RES) + 1
            for j in range(cj - n, cj + n + 1):
                for i in range(ci - n, ci + n + 1):
                    if 0 <= i < grid.w and 0 <= j < grid.h and \
                            (i * RES + grid.x0 - cx) ** 2 + (j * RES + grid.y0 - cy) ** 2 <= r * r:
                        for m in maps:
                            mark(m, i, j, net if it.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH else -1)
    # board edge
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            ps = pcbnew.SHAPE_POLY_SET()
            d.TransformShapeToPolygon(ps, pcbnew.Edge_Cuts, MM(EDGE + inflate - RES), MM(0.005),
                                      pcbnew.ERROR_OUTSIDE)
            for i, j in poly_cells(grid, ps):
                for m in maps:
                    m[j * grid.w + i] = -1
    return maps


def find_spot(board, grid, raw, fp, prefer, win, step=0.25):
    """Move fp to the free position nearest `prefer` inside window win."""
    others = [o for o in board.GetFootprints() if o.m_Uuid.AsString() != fp.m_Uuid.AsString()]
    cands = []
    x0, x1, y0, y1 = win
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    for a in range(nx):
        for b in range(ny):
            x, y = x0 + a * step, y0 + b * step
            cands.append(((x - prefer[0]) ** 2 + (y - prefer[1]) ** 2, x, y))
    cands.sort()
    for _, x, y in cands:
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() \
            else fp.GetBoundingBox(False)
        if any(bb.Intersects(courtyard_bbox(o)) for o in others):
            continue
        ok = True
        for p in fp.Pads():
            for li, ly in enumerate(LAYERS):
                for i, j in poly_cells(grid, item_poly(p, ly, CLEAR)):
                    v = raw[li][j * grid.w + i]
                    if v not in (0, p.GetNetCode()):
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            return x, y
    raise SystemExit("no free spot for " + fp.GetReference())


def courtyard_bbox(fp):
    for side in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        c = fp.GetCourtyard(side)
        if c.OutlineCount():
            return c.BBox()
    bb = fp.GetBoundingBox(False)
    return pcbnew.BOX2I(bb.GetPosition(), bb.GetSize())


def islands(board, net):
    """Union-find over the copper of one net: {item uuid: island id}."""
    items = [it for it in copper_items(board) if it.GetNetCode() == net]
    ids = [it.m_Uuid.AsString() for it in items]
    parent = {u: u for u in ids}

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    def join(a, b):
        parent[find(a)] = find(b)

    def seg_dist(p, a, b):
        dx, dy = b.x - a.x, b.y - a.y
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0.0, min(1.0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L2))
        return math.hypot(a.x + t * dx - p.x, a.y + t * dy - p.y)

    for x, ux in zip(items, ids):
        cx = x.GetClass()
        if cx == "PCB_TRACK":
            ends = (x.GetStart(), x.GetEnd())
            for y, uy in zip(items, ids):
                if uy == ux:
                    continue
                cy = y.GetClass()
                for e in ends:
                    if cy == "PAD" and y.IsOnLayer(x.GetLayer()) and y.HitTest(e):
                        join(ux, uy)
                    elif cy == "PCB_VIA" and y.HitTest(e):
                        join(ux, uy)
                    elif cy == "PCB_TRACK" and y.GetLayer() == x.GetLayer() and \
                            seg_dist(e, y.GetStart(), y.GetEnd()) <= y.GetWidth() / 2:
                        join(ux, uy)
        elif cx == "PCB_VIA":
            for y, uy in zip(items, ids):
                if y.GetClass() == "PAD" and y.HitTest(x.GetPosition()):
                    join(ux, uy)
    return {u: find(u) for u in ids}


def hole_map(board, grid):
    """Cells where a via drill would come too close to an existing hole."""
    m = grid.new()
    holes = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSizeX() > 0:
                holes.append((p.GetPosition(), max(p.GetDrillSizeX(), p.GetDrillSizeY())))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            holes.append((t.GetPosition(), t.GetDrillValue()))
    for pos, d in holes:
        r = ToMM(d) / 2 + VIA_DRILL / 2 + HOLE_HOLE
        cx, cy = ToMM(pos.x), ToMM(pos.y)
        ci, cj = grid.cell(cx, cy)
        n = int(r / RES) + 1
        for j in range(max(0, cj - n), min(grid.h, cj + n + 1)):
            for i in range(max(0, ci - n), min(grid.w, ci + n + 1)):
                if (i * RES + grid.x0 - cx) ** 2 + (j * RES + grid.y0 - cy) ** 2 <= r * r:
                    m[j * grid.w + i] = 1
    return m


def goal_cells(board, grid, net, start_uuid):
    isl = islands(board, net)
    mine = isl[start_uuid]
    goals = [set() for _ in LAYERS]
    for it in copper_items(board):
        if it.GetNetCode() != net or isl[it.m_Uuid.AsString()] == mine:
            continue
        for li, ly in enumerate(LAYERS):
            if it.IsOnLayer(ly):
                for c in poly_cells(grid, item_poly(it, ly, -0.05)):
                    goals[li].add(c)
    return goals


def route(board, grid, pad, width):
    net = pad.GetNetCode()
    half = width / 2
    tmaps = build_maps(board, grid, CLEAR + half)
    vmap = build_maps(board, grid, CLEAR + VIA_D / 2)
    hmap = hole_map(board, grid)
    goals = goal_cells(board, grid, net, pad.m_Uuid.AsString())
    allg = [(i, j, li) for li in range(2) for (i, j) in goals[li]]
    if not allg:
        return None                     # everything of this net already joined
    sx, sy = ToMM(pad.GetPosition().x), ToMM(pad.GetPosition().y)
    si, sj = grid.cell(sx, sy)
    gi, gj, _ = min(allg, key=lambda g: (g[0] - si) ** 2 + (g[1] - sj) ** 2)

    def free(li, i, j, m=None):
        v = (m or tmaps[li])[j * grid.w + i]
        return v == 0 or v == net

    def via_ok(i, j):
        k = j * grid.w + i
        return not hmap[k] and all(vmap[li][k] in (0, net) for li in range(2))

    for margin in (80, 200, 2000):
        lo_i, hi_i = max(1, min(si, gi) - margin), min(grid.w - 2, max(si, gi) + margin)
        lo_j, hi_j = max(1, min(sj, gj) - margin), min(grid.h - 2, max(sj, gj) + margin)

        def h(i, j):
            dx, dy = abs(i - gi), abs(j - gj)
            return (max(dx, dy) - min(dx, dy)) + 1.4142 * min(dx, dy)

        start = [(si, sj, li, -1) for li in range(2)]
        dist = {}
        prev = {}
        pq = []
        for s in start:
            dist[s] = 0
            heapq.heappush(pq, (h(si, sj), 0, s))
        end = None
        while pq:
            f, g, st = heapq.heappop(pq)
            if dist.get(st, 1e18) < g:
                continue
            i, j, li, d = st
            if (i, j) in goals[li] and (i, j) != (si, sj):
                end = st
                break
            nbrs = []
            for nd, (dx, dy) in enumerate(DIRS):
                ni, nj = i + dx, j + dy
                if not (lo_i <= ni <= hi_i and lo_j <= nj <= hi_j):
                    continue
                if not free(li, ni, nj) and (ni, nj) not in goals[li]:
                    continue
                c = 1.4142 if dx and dy else 1.0
                if d >= 0 and nd != d:
                    c += TURN_COST if (nd - d) % 8 in (1, 7) else TURN_COST * 3
                nbrs.append(((ni, nj, li, nd), c))
            if via_ok(i, j) and (i, j) != (si, sj):
                nbrs.append(((i, j, 1 - li, -1), VIA_COST))
            for ns, c in nbrs:
                ng = g + c
                if ng < dist.get(ns, 1e18):
                    dist[ns] = ng
                    prev[ns] = st
                    heapq.heappush(pq, (ng + h(ns[0], ns[1]), ng, ns))
        if end:
            break
    else:
        raise SystemExit("could not route %s" % pad.GetNetname())

    path = [end]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    path.reverse()
    return emit(board, grid, pad, path, net, width)


def emit(board, grid, pad, path, net, width):
    netinfo = board.FindNet(pad.GetNetname())
    pts = []          # (x, y, layer) corners
    for k, (i, j, li, d) in enumerate(path):
        x, y = grid.xy(i, j)
        if k == 0:
            x, y = ToMM(pad.GetPosition().x), ToMM(pad.GetPosition().y)
        pts.append((x, y, li, d))
    added = 0
    seg_start = pts[0]
    for k in range(1, len(pts)):
        a, b = pts[k - 1], pts[k]
        last = k == len(pts) - 1
        if b[2] != a[2]:                          # layer change -> via
            if (seg_start[0], seg_start[1]) != (a[0], a[1]):
                added += add_track(board, seg_start, a, a[2], width, netinfo)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
            v.SetWidth(MM(VIA_D))
            v.SetDrill(MM(VIA_DRILL))
            v.SetNet(netinfo)
            board.Add(v)
            seg_start = b
            continue
        nxt_dir = pts[k + 1][3] if not last else None
        if last or nxt_dir != b[3] or pts[k + 1][2] != b[2]:
            if (seg_start[0], seg_start[1]) != (b[0], b[1]):
                added += add_track(board, seg_start, b, b[2], width, netinfo)
            seg_start = b
    return added, sum(1 for k in range(1, len(pts)) if pts[k][2] != pts[k - 1][2])


def add_track(board, a, b, li, width, netinfo):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(MM(round(a[0], 4)), MM(round(a[1], 4))))
    t.SetEnd(pcbnew.VECTOR2I(MM(round(b[0], 4)), MM(round(b[1], 4))))
    t.SetWidth(MM(width))
    t.SetLayer(LAYERS[li])
    t.SetNet(netinfo)
    board.Add(t)
    return 1


def main(path, jobs):
    board = pcbnew.LoadBoard(path)
    grid = Grid(board)
    for job in jobs:
        spec, _, w = job.partition(":")
        rf, num = spec.split(".")
        width = float(w or 0.3)
        fp = board.FindFootprintByReference(rf)
        pad = next(p for p in fp.Pads() if p.GetNumber() == num)
        for _ in range(4):
            res = route(board, grid, pad, width)
            if res is None:
                break
            print("routed %-6s %-10s %d segments, %d vias" % (spec, pad.GetNetname(), *res))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
