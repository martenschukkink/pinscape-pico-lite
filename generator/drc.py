import os
"""Independent design-rule + connectivity check on exact geometry."""
import math, json, sys, itertools
import board as B

def pt_seg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)

def seg_seg(a, b):
    (ax, ay, bx, by), (cx, cy, dx, dy) = a, b
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1 = orient(ax, ay, bx, by, cx, cy); o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay); o4 = orient(cx, cy, dx, dy, bx, by)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return 0.0
    return min(pt_seg(ax, ay, cx, cy, dx, dy), pt_seg(bx, by, cx, cy, dx, dy),
               pt_seg(cx, cy, ax, ay, bx, by), pt_seg(dx, dy, ax, ay, bx, by))

def rect_pt(cx, cy, h, px, py):
    dx = max(abs(px - cx) - h, 0); dy = max(abs(py - cy) - h, 0)
    return math.hypot(dx, dy)

def rect_seg(cx, cy, h, s):
    # distance from axis-aligned square (half side h) to segment: sample-free exact via checks
    ax, ay, bx, by = s
    # if segment intersects square -> 0
    edges = [(cx - h, cy - h, cx + h, cy - h), (cx + h, cy - h, cx + h, cy + h),
             (cx + h, cy + h, cx - h, cy + h), (cx - h, cy + h, cx - h, cy - h)]
    if abs(ax - cx) <= h and abs(ay - cy) <= h:
        return 0.0
    return min([seg_seg(s, e) for e in edges])

class Item:
    def __init__(self, kind, net, layers, geom, r, tag):
        self.kind, self.net, self.layers, self.geom, self.r, self.tag = kind, net, layers, geom, r, tag

def items_from(tracks, vias):
    items = []
    for p in B.all_pads():
        items.append(Item("rect" if p.shape == "rect" else "circle", p.net, ("F", "B"), (p.x, p.y), p.dia / 2, f"{p.ref}.{p.num}"))
    for i, (x1, y1, x2, y2, w, L, net) in enumerate(tracks):
        items.append(Item("seg", net, (L,), (x1, y1, x2, y2), w / 2, f"trk{i}[{net}]"))
    for i, (x, y, net) in enumerate(vias):
        items.append(Item("circle", net, ("F", "B"), (x, y), B.VIA_DIA / 2, f"via{i}[{net}]"))
    return items

def dist(a, b):
    """copper edge to copper edge distance"""
    ka, kb = a.kind, b.kind
    if ka == "seg" and kb == "seg":
        return seg_seg(a.geom, b.geom) - a.r - b.r
    if ka == "seg":
        a, b = b, a; ka, kb = kb, ka
    if kb == "seg":
        if ka == "circle":
            return pt_seg(a.geom[0], a.geom[1], *b.geom) - a.r - b.r
        return rect_seg(a.geom[0], a.geom[1], a.r, b.geom) - b.r
    # pad/via vs pad/via
    if ka == "circle" and kb == "circle":
        return math.hypot(a.geom[0] - b.geom[0], a.geom[1] - b.geom[1]) - a.r - b.r
    if ka == "rect" and kb == "circle":
        return rect_pt(a.geom[0], a.geom[1], a.r, b.geom[0], b.geom[1]) - b.r
    if kb == "rect" and ka == "circle":
        return rect_pt(b.geom[0], b.geom[1], b.r, a.geom[0], a.geom[1]) - a.r
    # rect vs rect (conservative: treat second as circle of half-diagonal)
    return rect_pt(a.geom[0], a.geom[1], a.r, b.geom[0], b.geom[1]) - b.r * 1.4143

def bb(it):
    if it.kind == "seg":
        x1, y1, x2, y2 = it.geom
        return (min(x1, x2) - it.r, min(y1, y2) - it.r, max(x1, x2) + it.r, max(y1, y2) + it.r)
    r = it.r * 1.42
    return (it.geom[0] - r, it.geom[1] - r, it.geom[0] + r, it.geom[1] + r)

def check(tracks, vias, clr_min=B.CLEARANCE, verbose=True):
    items = items_from(tracks, vias)
    errors, warnings = [], []
    bbs = [bb(i) for i in items]
    parent = list(range(len(items)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    min_clear = 99; worst = None
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if not set(a.layers) & set(b.layers):
                continue
            A, Bb = bbs[i], bbs[j]
            if A[0] > Bb[2] + 1 or Bb[0] > A[2] + 1 or A[1] > Bb[3] + 1 or Bb[1] > A[3] + 1:
                continue
            d = dist(a, b)
            same = a.net is not None and a.net == b.net
            if same:
                if d <= 1e-6:
                    parent[find(i)] = find(j)
            else:
                if d < min_clear:
                    min_clear, worst = d, (a.tag, b.tag)
                if d < clr_min - 1e-6:
                    errors.append(f"CLEARANCE {d:.3f} mm between {a.tag} ({a.net}) and {b.tag} ({b.net})")
    # holes
    for (hx, hy, hd) in B.npth_holes():
        for it in items:
            if it.kind == "seg":
                d = pt_seg(hx, hy, *it.geom) - it.r - hd / 2
            else:
                d = math.hypot(it.geom[0] - hx, it.geom[1] - hy) - it.r * (1.42 if it.kind == "rect" else 1) - hd / 2
            if d < 0.3:
                errors.append(f"HOLE clearance {d:.3f} mm hole@({hx},{hy}) vs {it.tag}")
    # screw keep-outs
    for (hx, hy, kr) in B.keepouts():
        for it in items:
            if it.kind == "seg":
                dd = pt_seg(hx, hy, *it.geom) - it.r
            else:
                dd = math.hypot(it.geom[0] - hx, it.geom[1] - hy) - it.r * (1.42 if it.kind == "rect" else 1)
            if dd < kr - 1e-6:
                errors.append(f"KEEPOUT violation {kr - dd:.3f} mm @({hx:.2f},{hy:.2f}) by {it.tag}")
    # edge
    for it in items:
        x0, y0, x1, y1 = bb(it)
        e = min(x0, y0, B.BOARD_W - x1, B.BOARD_H - y1)
        if e < B.EDGE_CLEAR - 1e-6:
            errors.append(f"EDGE clearance {e:.3f} for {it.tag}")
    # drill to drill
    drills = [(p.x, p.y, p.drill, f"{p.ref}.{p.num}") for p in B.all_pads()] + \
             [(x, y, B.VIA_DRILL, f"via{i}") for i, (x, y, n) in enumerate(vias)] + \
             [(x, y, d, "npth") for (x, y, d) in B.npth_holes()]
    for a, b in itertools.combinations(drills, 2):
        d = math.hypot(a[0] - b[0], a[1] - b[1]) - a[2] / 2 - b[2] / 2
        if d < 0.5:
            errors.append(f"DRILL spacing {d:.3f} {a[3]} {b[3]}")
    # connectivity
    nets = {}
    for i, it in enumerate(items):
        if it.net:
            nets.setdefault(it.net, set()).add(find(i))
    for n, roots in sorted(nets.items()):
        if len(roots) > 1:
            pads_by_root = {}
            for i, it in enumerate(items):
                if it.net == n and it.kind != "seg" and not it.tag.startswith("via"):
                    pads_by_root.setdefault(find(i), []).append(it.tag)
            errors.append(f"OPEN net {n}: {len(roots)} pieces; pad groups {list(pads_by_root.values())}")
    # unconnected-net items touching nets? (pads with net None)
    for i, it in enumerate(items):
        if it.net is None:
            for j, jt in enumerate(items):
                if i != j and set(it.layers) & set(jt.layers) and jt.net is not None:
                    if dist(it, jt) < clr_min - 1e-6:
                        pass  # already reported above
    # dangling track ends
    segs = [(i, it) for i, it in enumerate(items) if it.kind == "seg"]
    for i, it in segs:
        x1, y1, x2, y2 = it.geom
        for (ex, ey) in ((x1, y1), (x2, y2)):
            touched = False
            for j, jt in enumerate(items):
                if j == i or jt.net != it.net or not set(jt.layers) & set(it.layers):
                    continue
                probe = Item("circle", it.net, it.layers, (ex, ey), 0.01, "")
                if dist(probe, jt) <= 1e-6:
                    touched = True; break
            if not touched:
                warnings.append(f"DANGLING end of {it.tag} at ({ex:.2f},{ey:.2f})")
    if verbose:
        print(f"items: {len(items)}, min clearance between different nets: {min_clear:.3f} mm {worst}")
        for e in errors:
            print("ERROR", e)
        for w in warnings:
            print("WARN ", w)
        print(f"{len(errors)} errors, {len(warnings)} warnings")
    return errors, warnings, min_clear

if __name__ == "__main__":
    d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(B.OUT_DIR, "route.json")))
    check([tuple(t) for t in d["tracks"]], [tuple(v) for v in d["vias"]])
