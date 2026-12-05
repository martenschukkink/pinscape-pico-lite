import os
"""Small 2-layer grid router (A*) with clearance checking on a half-grid distance field."""
import heapq, math, json, sys
import numpy as np
import board as B

G = B.G_MM
NX = int(round(B.BOARD_W / G)) + 1
NY = int(round(B.BOARD_H / G)) + 1
HX, HY = 2 * NX - 1, 2 * NY - 1
hx = np.arange(HX) * G / 2
hy = np.arange(HY) * G / 2
PX, PY = np.meshgrid(hx, hy, indexing="ij")   # half-grid point coords [i,j]

CLR = B.CLEARANCE
REQ_VIA = CLR + B.VIA_DIA / 2
POWER_NETS = {"GND", "+3V3", "AGND", "AVDD"}
POWER_W = 0.5
def net_width(net):
    return POWER_W if net in POWER_NETS else B.TRACK_W
SOFT = 0.30      # extra clearance we'd like to have
# Layer preference: button GPIO tracks on the back, ground on the front.
BUTTON_NETS = {f"GP{i}" for i in range(22)}
def preferred_layer(net):
    if net in BUTTON_NETS:
        return "B"
    if net == "GND":
        return "F"
    return None
WRONG_LAYER_COST = 3.0
SOFT_COST = 0.8
LAYERS = ("F", "B")

# ------------------------------------------------------------------ shapes
# shape: dict(kind, net, layers, geometry..., extent)
def pad_shape(p):
    return dict(kind="rect" if p.shape == "rect" else "circle", net=p.net, layers=("F", "B"),
                x=p.x, y=p.y, r=p.dia / 2, ref=f"{p.ref}.{p.num}")

def seg_shape(x1, y1, x2, y2, w, layer, net):
    return dict(kind="seg", net=net, layers=(layer,), x1=x1, y1=y1, x2=x2, y2=y2, r=w / 2)

def via_shape(x, y, net):
    return dict(kind="circle", net=net, layers=("F", "B"), x=x, y=y, r=B.VIA_DIA / 2, ref="via")

def hole_shape(x, y, dia):
    # NPTH: keep copper 0.3 mm away from the hole edge (treated as extent r+0.1 with CLR 0.2)
    return dict(kind="circle", net="__HOLE__", layers=("F", "B"), x=x, y=y, r=dia / 2 + 0.1, ref="hole")

def shape_dist(s, X, Y):
    """Distance from points to the copper edge of shape s (negative inside)."""
    if s["kind"] == "circle":
        return np.hypot(X - s["x"], Y - s["y"]) - s["r"]
    if s["kind"] == "rect":
        dx = np.abs(X - s["x"]) - s["r"]; dy = np.abs(Y - s["y"]) - s["r"]
        out = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))
        inside = np.minimum(np.maximum(dx, dy), 0)
        return out + inside
    if s["kind"] == "seg":
        ax, ay, bx, by = s["x1"], s["y1"], s["x2"], s["y2"]
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy
        if L2 == 0:
            t = 0
        else:
            t = np.clip(((X - ax) * vx + (Y - ay) * vy) / L2, 0, 1)
        return np.hypot(X - (ax + t * vx), Y - (ay + t * vy)) - s["r"]
    raise ValueError

def bbox(s, m):
    if s["kind"] == "seg":
        return (min(s["x1"], s["x2"]) - s["r"] - m, min(s["y1"], s["y2"]) - s["r"] - m,
                max(s["x1"], s["x2"]) + s["r"] + m, max(s["y1"], s["y2"]) + s["r"] + m)
    r = s["r"] * 1.42
    return (s["x"] - r - m, s["y"] - r - m, s["x"] + r + m, s["y"] + r + m)


class Router:
    def __init__(self):
        self.shapes = [pad_shape(p) for p in B.all_pads()]
        self.shapes += [hole_shape(x, y, d) for (x, y, d) in B.npth_holes()]
        self.shapes += [dict(kind="circle", net="__KEEPOUT__", layers=("F", "B"), x=x, y=y, r=kr - CLR, ref="keepout")
                        for (x, y, kr) in B.keepouts()]
        self.tracks = []   # (x1,y1,x2,y2,w,layer,net)
        self.vias = []     # (x,y,net)
        # edge distance field
        self.edge = np.minimum(np.minimum(PX, B.BOARD_W - PX), np.minimum(PY, B.BOARD_H - PY))
        self.failed = []

    def field(self, net):
        """Clearance field per layer: distance to nearest other-net copper (half-grid)."""
        F = {L: np.full((HX, HY), 99.0) for L in LAYERS}
        M = 1.5
        for s in self.shapes:
            if s["net"] == net and s["net"] is not None:
                continue
            x0, y0, x1, y1 = bbox(s, M)
            i0 = max(0, int(x0 / (G / 2))); i1 = min(HX, int(x1 / (G / 2)) + 2)
            j0 = max(0, int(y0 / (G / 2))); j1 = min(HY, int(y1 / (G / 2)) + 2)
            if i0 >= i1 or j0 >= j1:
                continue
            d = shape_dist(s, PX[i0:i1, j0:j1], PY[i0:i1, j0:j1])
            for L in s["layers"]:
                F[L][i0:i1, j0:j1] = np.minimum(F[L][i0:i1, j0:j1], d)
        edge_ok = self.edge >= (B.EDGE_CLEAR + POWER_W / 2)
        for L in LAYERS:
            F[L] = np.where(edge_ok, F[L], -1.0)
        return F

    # ---------------------------------------------------------------
    def route_net(self, net, pads, verbose=False):
        F = self.field(net)
        W = net_width(net)
        REQ_TRACK = CLR + W / 2
        HWn = W / 2
        okT = {L: F[L] >= REQ_TRACK - 1e-6 for L in LAYERS}
        self.soft = {L: F[L] < REQ_TRACK + SOFT for L in LAYERS}
        okV = (F["F"] >= REQ_VIA - 1e-6) & (F["B"] >= REQ_VIA - 1e-6) & (self.edge >= B.EDGE_CLEAR + B.VIA_DIA / 2)

        def pad_cells(p):
            cells = []
            gx0, gy0 = int(round(p.x / G)), int(round(p.y / G))
            for gx in range(gx0 - 2, gx0 + 3):
                for gy in range(gy0 - 2, gy0 + 3):
                    x, y = gx * G, gy * G
                    if p.shape == "rect":
                        inside = abs(x - p.x) <= p.r - 0.05 and abs(y - p.y) <= p.r - 0.05
                    else:
                        inside = math.hypot(x - p.x, y - p.y) <= p.r - 0.05
                    if inside:
                        cells.append((gx, gy))
            return cells

        comp_cells = []   # list of sets of (L,gx,gy) for each pad component
        for p in pads:
            cs = set()
            for (gx, gy) in pad_cells(p):
                for L in LAYERS:
                    cs.add((L, gx, gy))
            if not cs:
                raise RuntimeError(f"pad {p.ref}.{p.num} has no grid cell")
            comp_cells.append(cs)

        tree = set(comp_cells[0])
        remaining = list(range(1, len(pads)))
        new_tracks, new_vias = [], []
        while remaining:
            # pick nearest remaining pad to tree
            tx = sorted((c[1], c[2]) for c in tree)
            best = None
            for k in remaining:
                p = pads[k]
                dmin = min(math.hypot(gx * G - p.x, gy * G - p.y) for gx, gy in tx)
                if best is None or dmin < best[0]:
                    best = (dmin, k)
            k = best[1]
            target = comp_cells[k]
            self.pref = preferred_layer(net)
            path = self.astar(tree, target, okT, okV)
            if path is None:
                self.failed.append((net, f"{pads[k].ref}.{pads[k].num}"))
                if verbose:
                    print("  FAILED", net, pads[k].ref, pads[k].num)
                remaining.remove(k)
                continue
            segs, vias = self.path_to_segments(path)
            for (x1, y1, x2, y2, L) in segs:
                new_tracks.append((x1, y1, x2, y2, W, L, net))
            for (x, y) in vias:
                new_vias.append((x, y, net))
            for st in path:
                tree.add(st)
            for (x, y) in vias:
                gx, gy = int(round(x / G)), int(round(y / G))
                tree.add(("F", gx, gy)); tree.add(("B", gx, gy))
            tree |= target
            remaining.remove(k)
        for t in new_tracks:
            self.tracks.append(t)
            self.shapes.append(seg_shape(*t[:4], t[4], t[5], t[6]))
        for v in new_vias:
            self.vias.append(v)
            self.shapes.append(via_shape(v[0], v[1], v[2]))

    def astar(self, sources, targets, okT, okV):
        tgt = set(targets)
        tpts = sorted((c[1], c[2]) for c in tgt)
        def h(gx, gy):
            best = 1e9
            for tx, ty in tpts:
                dx, dy = abs(gx - tx), abs(gy - ty)
                v = max(dx, dy) + 0.414 * min(dx, dy)
                if v < best:
                    best = v
            return best
        DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
        openq = []
        gbest = {}
        parent = {}
        cnt = 0
        for (L, gx, gy) in sorted(sources):
            if not (0 <= gx < NX and 0 <= gy < NY):
                continue
            st = (L, gx, gy, -1)
            gbest[st] = 0.0
            heapq.heappush(openq, (h(gx, gy), cnt, 0.0, st)); cnt += 1
        VIA_COST = 7.0
        while openq:
            f, _, g, st = heapq.heappop(openq)
            if gbest.get(st, 1e18) < g - 1e-9:
                continue
            L, gx, gy, d = st
            if (L, gx, gy) in tgt and d != -1:
                # reconstruct
                path = [(L, gx, gy)]
                cur = st
                while cur in parent:
                    cur = parent[cur]
                    path.append((cur[0], cur[1], cur[2]))
                path.reverse()
                return path
            # moves
            for di, (dx, dy) in enumerate(DIRS):
                nx_, ny_ = gx + dx, gy + dy
                if not (0 <= nx_ < NX and 0 <= ny_ < NY):
                    continue
                ok = okT[L]
                if not (ok[2 * gx, 2 * gy] or (L, gx, gy) in sources):
                    pass
                if not ok[2 * nx_, 2 * ny_] and (L, nx_, ny_) not in tgt:
                    continue
                if not ok[2 * gx + dx, 2 * gy + dy] and not ((L, gx, gy) in sources or (L, nx_, ny_) in tgt):
                    continue
                step = 1.414 if dx and dy else 1.0
                turn = 0.0
                if d >= 0 and d != di:
                    diff = min((d - di) % 8, (di - d) % 8)
                    turn = 0.35 * diff + (5.0 if diff >= 3 else 0)
                ng = g + step + turn
                if self.soft[L][2 * nx_, 2 * ny_]:
                    ng += SOFT_COST * step
                if self.pref and L != self.pref:
                    ng += WRONG_LAYER_COST * step
                ns = (L, nx_, ny_, di)
                if ng < gbest.get(ns, 1e18) - 1e-9:
                    gbest[ns] = ng; parent[ns] = st
                    heapq.heappush(openq, (ng + h(nx_, ny_), cnt, ng, ns)); cnt += 1
            # via
            if okV[2 * gx, 2 * gy] and d != -1:
                L2 = "B" if L == "F" else "F"
                ns = (L2, gx, gy, -2)
                ng = g + VIA_COST
                if ng < gbest.get(ns, 1e18) - 1e-9:
                    gbest[ns] = ng; parent[ns] = st
                    heapq.heappush(openq, (ng + h(gx, gy), cnt, ng, ns)); cnt += 1
        return None

    def path_to_segments(self, path):
        segs, vias = [], []
        i = 0
        # split by layer
        runs = []
        cur = [path[0]]
        for st in path[1:]:
            if st[0] != cur[-1][0]:
                runs.append(cur)
                vias.append((round(st[1] * G, 4), round(st[2] * G, 4)))
                cur = [st]
            else:
                cur.append(st)
        runs.append(cur)
        for run in runs:
            L = run[0][0]
            pts = [(s[1], s[2]) for s in run]
            # dedupe consecutive
            q = [pts[0]]
            for p in pts[1:]:
                if p != q[-1]:
                    q.append(p)
            if len(q) < 2:
                continue
            # merge collinear
            out = [q[0]]
            for k in range(1, len(q) - 1):
                a, b, c = out[-1], q[k], q[k + 1]
                d1 = (b[0] - a[0], b[1] - a[1]); d2 = (c[0] - b[0], c[1] - b[1])
                if d1[0] * d2[1] - d1[1] * d2[0] == 0 and d1[0] * d2[0] + d1[1] * d2[1] > 0:
                    continue
                out.append(b)
            out.append(q[-1])
            for a, b in zip(out, out[1:]):
                segs.append((round(a[0] * G, 4), round(a[1] * G, 4), round(b[0] * G, 4), round(b[1] * G, 4), L))
        return segs, vias


ORDER = [
    # short direct button runs first
    "GP0", "GP1", "GP2", "GP3", "GP4", "GP5", "GP6", "GP7", "GP8", "GP9",
    "GP10", "GP11", "GP12", "GP13", "GP14", "GP15",
    "GP21", "GP20", "GP19", "GP18", "GP17", "GP16",
    "SCL", "SDA", "ACCEL_INT", "ADC_RDY", "+3V3",
    "AREF", "AVDD", "PLUNGER", "AGND",
    "RUN", "GND",
]

def run(order=ORDER, verbose=True):
    R = Router()
    nets = B.nets()
    assert set(order) == set(nets), set(nets) ^ set(order)
    for n in order:
        pads = nets[n]
        if verbose:
            print("routing", n, len(pads), "pads", flush=True)
        R.route_net(n, pads, verbose)
    return R

if __name__ == "__main__":
    R = run()
    print("failed:", R.failed)
    json.dump(dict(tracks=R.tracks, vias=R.vias, failed=R.failed),
              open(os.path.join(B.OUT_DIR, "route.json"), "w"), indent=0)
    import render
    render.render(os.path.join(B.OUT_DIR, "routed.png"), R.tracks, [(v[0], v[1]) for v in R.vias], title="routed (red=top, blue=bottom)")
