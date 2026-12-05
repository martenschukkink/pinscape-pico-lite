"""Write RS-274X Gerbers + Excellon drill files from the board model."""
import json, math, os, zipfile
import numpy as np
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path
import board as B
import silk

H = B.BOARD_H
FP = FontProperties(family="DejaVu Sans", weight="bold")
CAP = 0.729   # DejaVu cap height / em

def text_polys(s, x, y, size, rot, halign):
    """Return list of (polygon_points[N,2] in board coords, is_hole)."""
    em = size / CAP
    tp = TextPath((0, 0), s, size=em, prop=FP)
    polys = tp.to_polygons(closed_only=True)
    if not polys:
        return []
    allv = np.vstack(polys)
    xmin, xmax = allv[:, 0].min(), allv[:, 0].max()
    dx = {"L": -xmin, "C": -(xmin + xmax) / 2, "R": -xmax}[halign]
    dy = -size / 2
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    paths = [Path(p) for p in polys]
    for i, p in enumerate(polys):
        depth = sum(1 for j, q in enumerate(paths) if j != i and q.contains_point(p[0]))
        u = p[:, 0] + dx; v = p[:, 1] + dy
        ur = u * ca - v * sa; vr = u * sa + v * ca
        pts = np.column_stack([x + ur, y - vr])
        out.append((pts, depth % 2 == 1))
    return out


class Gerber:
    def __init__(self, function, polarity="Positive"):
        self.lines = ["%FSLAX46Y46*%", "%MOMM*%", f"%TF.GenerationSoftware,PinscapePicoLite-gen,python,3*%",
                      f"%TF.FileFunction,{function}*%", f"%TF.FilePolarity,{polarity}*%", "%LPD*%"]
        self.aps = {}
        self.body = []
        self.cur_ap = None
        self.pol = "D"

    def ap(self, key):
        if key not in self.aps:
            code = 10 + len(self.aps)
            self.aps[key] = code
        return self.aps[key]

    @staticmethod
    def c(v):
        return int(round(v * 1e6))

    def sel(self, key):
        code = self.ap(key)
        if self.cur_ap != code:
            self.body.append(f"D{code}*")
            self.cur_ap = code

    def polarity(self, p):
        if p != self.pol:
            self.body.append(f"%LP{p}*%")
            self.pol = p

    def flash(self, key, x, y):
        self.sel(key)
        self.body.append(f"X{self.c(x)}Y{self.c(H - y)}D03*")

    def line(self, w, x1, y1, x2, y2):
        self.sel(("C", round(w, 4)))
        self.body.append(f"X{self.c(x1)}Y{self.c(H - y1)}D02*")
        self.body.append(f"X{self.c(x2)}Y{self.c(H - y2)}D01*")

    def region(self, pts):
        self.body.append("G36*")
        x0, y0 = pts[0]
        self.body.append(f"X{self.c(x0)}Y{self.c(H - y0)}D02*")
        for (x, y) in pts[1:]:
            self.body.append(f"X{self.c(x)}Y{self.c(H - y)}D01*")
        self.body.append(f"X{self.c(x0)}Y{self.c(H - y0)}D01*")
        self.body.append("G37*")

    def text(self, s, x, y, size, rot, halign):
        polys = text_polys(s, x, y, size, rot, halign)
        self.polarity("D")
        self.body.append("G01*")
        for pts, hole in polys:
            if not hole:
                self.region(pts)
        holes = [pts for pts, hole in polys if hole]
        if holes:
            self.polarity("C")
            for pts in holes:
                self.region(pts)
            self.polarity("D")

    def save(self, path):
        hdr = list(self.lines)
        for key, code in sorted(self.aps.items(), key=lambda kv: kv[1]):
            if key[0] == "C":
                hdr.append(f"%ADD{code}C,{key[1]:.4f}*%")
            elif key[0] == "R":
                hdr.append(f"%ADD{code}R,{key[1]:.4f}X{key[2]:.4f}*%")
        out = hdr + ["G01*"] + self.body + ["M02*"]
        open(path, "w").write("\n".join(out) + "\n")


def pad_key(p, grow=0.0):
    d = p.dia + grow
    if p.shape == "rect":
        return ("R", round(d, 4), round(d, 4))
    return ("C", round(d, 4))


def export(route_json, outdir, name="PinscapePicoLite_v3"):
    os.makedirs(outdir, exist_ok=True)
    d = json.load(open(route_json))
    tracks, vias = d["tracks"], d["vias"]
    pads = list(B.all_pads())
    files = {}

    # copper
    for L, fn, func in (("F", "F_Cu.gtl", "Copper,L1,Top"), ("B", "B_Cu.gbl", "Copper,L2,Bot")):
        g = Gerber(func)
        for p in pads:
            g.flash(pad_key(p), p.x, p.y)
        for (x, y, net) in vias:
            g.flash(("C", B.VIA_DIA), x, y)
        for (x1, y1, x2, y2, w, lay, net) in tracks:
            if lay == L:
                g.line(w, x1, y1, x2, y2)
        files[fn] = g
    # mask (pads opened +0.05 mm per side; vias tented)
    for fn, func in (("F_Mask.gts", "Soldermask,Top"), ("B_Mask.gbs", "Soldermask,Bot")):
        g = Gerber(func, "Negative")
        for p in pads:
            g.flash(pad_key(p, 0.1), p.x, p.y)
        for (x, y, dia) in B.npth_holes():
            g.flash(("C", round(dia + 0.2, 4)), x, y)
        files[fn] = g
    # silk top
    lines, texts = silk.build()
    g = Gerber("Legend,Top")
    for (x1, y1, x2, y2, w) in lines:
        g.line(w, x1, y1, x2, y2)
    for (s, x, y, size, rot, ha, va) in texts:
        g.text(s, x, y, size, rot, ha)
    # clip silk away from pads and holes
    g.polarity("C")
    for p in pads:
        g.flash(pad_key(p, 0.3), p.x, p.y)
    for (x, y, dia) in B.npth_holes():
        g.flash(("C", round(dia + 0.4, 4)), x, y)
    g.polarity("D")
    files["F_Silkscreen.gto"] = g
    # bottom silk: small note only
    gb = Gerber("Legend,Bot")
    pass  # no bottom silkscreen
    # outline
    g = Gerber("Profile,NP")
    W = B.BOARD_W
    for (x1, y1, x2, y2) in ((0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)):
        g.line(0.1, x1, y1, x2, y2)
    files["Edge_Cuts.gm1"] = g

    paths = []
    for fn, g in files.items():
        pth = os.path.join(outdir, f"{name}-{fn}")
        g.save(pth); paths.append(pth)

    # drills
    def excellon(path, holes, plated):
        tools = sorted({round(h[2], 3) for h in holes})
        L = ["M48", "; DRILL file PinscapePicoLite-gen", "; FORMAT={-:-/ absolute / metric / decimal}",
             f"; #@! TF.FileFunction,{'Plated,1,2,PTH' if plated else 'NonPlated,1,2,NPTH'}", "FMAT,2", "METRIC"]
        for i, t in enumerate(tools):
            L.append(f"T{i+1}C{t:.3f}")
        L += ["%", "G90", "G05"]
        for i, t in enumerate(tools):
            L.append(f"T{i+1}")
            for (x, y, dd) in holes:
                if round(dd, 3) == t:
                    L.append(f"X{x:.3f}Y{H - y:.3f}")
        L += ["T0", "M30"]
        open(path, "w").write("\n".join(L) + "\n")
    pth_holes = [(p.x, p.y, p.drill) for p in pads] + [(x, y, B.VIA_DRILL) for (x, y, n) in vias]
    npth = [(x, y, dd) for (x, y, dd) in B.npth_holes()]
    p1 = os.path.join(outdir, f"{name}-PTH.drl"); excellon(p1, pth_holes, True)
    p2 = os.path.join(outdir, f"{name}-NPTH.drl"); excellon(p2, npth, False)
    paths += [p1, p2]
    zp = os.path.join(os.path.dirname(outdir), f"{name}-gerbers.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for pth in paths:
            z.write(pth, os.path.basename(pth))
    return paths, zp

if __name__ == "__main__":
    paths, zp = export(os.path.join(B.OUT_DIR, "route.json"), os.path.join(B.OUT_DIR, "gerber"))
    for p in paths:
        print(os.path.getsize(p), p)
    print(zp)
