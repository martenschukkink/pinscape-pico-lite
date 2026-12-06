"""Read back the generated Gerber/Excellon files, rasterize them, render a preview and
verify copper connectivity from the pixels against the intended netlist."""
import re, os, sys, glob, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import board as B

PXMM = 20
W, H = B.BOARD_W, B.BOARD_H
SW, SH = int(W * PXMM) + 1, int(H * PXMM) + 1

def to_px(x, y):   # gerber coords (y up) -> pixel
    return x * PXMM, (H - y) * PXMM

def raster_gerber(path):
    txt = open(path).read()
    im = Image.new("L", (SW, SH), 0)
    d = ImageDraw.Draw(im)
    aps = {}
    for code, shape, params in re.findall(r"%ADD(\d+)([CR]),([^*]+)\*%", txt):
        aps[int(code)] = (shape, [float(v) for v in params.split("X")])
    m = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", txt)
    dec = int(m.group(2)); scale = 10 ** dec
    cur = None; x = y = 0.0; pol = 255; region = None
    for cmd in re.findall(r"%[^%]*%|[^%*]+\*", txt.replace("\n", "")):
        cmd = cmd.strip()
        if cmd.startswith("%LP"):
            pol = 255 if cmd[3] == "D" else 0; continue
        if cmd.startswith("%"):
            continue
        cmd = cmd.rstrip("*")
        if cmd == "G36":
            region = []; continue
        if cmd == "G37":
            if region and len(region) > 2:
                d.polygon([to_px(*p) for p in region], fill=pol)
            region = None; continue
        mD = re.fullmatch(r"D(\d+)", cmd)
        if mD and int(mD.group(1)) >= 10:
            cur = int(mD.group(1)); continue
        mm = re.fullmatch(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])", cmd)
        if not mm:
            continue
        nx = int(mm.group(1)) / scale if mm.group(1) else x
        ny = int(mm.group(2)) / scale if mm.group(2) else y
        op = mm.group(3)
        if region is not None:
            if op == "2":
                if region and len(region) > 2:
                    d.polygon([to_px(*p) for p in region], fill=pol)
                region = [(nx, ny)]
            else:
                region.append((nx, ny))
            x, y = nx, ny; continue
        shape, prm = aps[cur]
        if op == "3":
            px, py = to_px(nx, ny)
            if shape == "C":
                r = prm[0] / 2 * PXMM
                d.ellipse([px - r, py - r, px + r, py + r], fill=pol)
            else:
                hw, hh = prm[0] / 2 * PXMM, prm[1] / 2 * PXMM
                d.rectangle([px - hw, py - hh, px + hw, py + hh], fill=pol)
        elif op == "1":
            w = prm[0] * PXMM
            p1, p2 = to_px(x, y), to_px(nx, ny)
            d.line([p1, p2], fill=pol, width=max(1, int(round(w))))
            r = w / 2
            for (px, py) in (p1, p2):
                d.ellipse([px - r, py - r, px + r, py + r], fill=pol)
        x, y = nx, ny
    return np.array(im) > 127

def read_drill(path):
    txt = open(path).read().splitlines()
    tools = {}; cur = None; holes = []
    for ln in txt:
        m = re.fullmatch(r"T(\d+)C([\d.]+)", ln)
        if m:
            tools[int(m.group(1))] = float(m.group(2)); continue
        m = re.fullmatch(r"T(\d+)", ln)
        if m:
            cur = int(m.group(1)); continue
        m = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", ln)
        if m and cur:
            holes.append((float(m.group(1)), float(m.group(2)), tools[cur]))
    return holes

def main(gdir):
    f = lambda pat: glob.glob(os.path.join(gdir, pat))[0]
    Fcu = raster_gerber(f("*F_Cu.gtl")); Bcu = raster_gerber(f("*B_Cu.gbl"))
    Fm = raster_gerber(f("*F_Mask.gts")); Sk = raster_gerber(f("*F_Silkscreen.gto"))
    Ed = raster_gerber(f("*Edge_Cuts.gm1"))
    pth = read_drill(f("*-PTH.drl")); npth = read_drill(f("*-NPTH.drl"))
    print("PTH holes:", len(pth), " NPTH holes:", len(npth))

    # --- render preview
    img = np.zeros((SH, SW, 3), np.uint8)
    img[:] = (14, 90, 50)
    img[Bcu] = (30, 70, 140)
    img[Fcu] = (60, 150, 80)
    img[Fm & Fcu] = (205, 170, 60)
    img[Sk] = (245, 245, 245)
    img[Ed] = (255, 255, 0)
    pim = Image.fromarray(img); d = ImageDraw.Draw(pim)
    for (x, y, dia) in pth + npth:
        px, py = to_px(x, y); r = dia / 2 * PXMM
        d.ellipse([px - r, py - r, px + r, py + r], fill=(10, 10, 10))
    pim.save(os.path.join(os.path.dirname(gdir), "gerber_preview_top.png"))
    img2 = np.zeros((SH, SW, 3), np.uint8); img2[:] = (14, 90, 50)
    img2[Bcu] = (205, 170, 60); img2[Ed] = (255, 255, 0)
    pb = Image.fromarray(img2[:, ::-1]); db = ImageDraw.Draw(pb)
    for (x, y, dia) in pth + npth:
        px, py = to_px(x, y); r = dia / 2 * PXMM; px = SW - 1 - px
        db.ellipse([px - r, py - r, px + r, py + r], fill=(10, 10, 10))
    pb.save(os.path.join(os.path.dirname(gdir), "gerber_preview_bottom_mirrored.png"))

    # --- connectivity from pixels: label copper islands per layer, join through plated holes
    lf, nf = ndimage.label(Fcu); lb, nb = ndimage.label(Bcu)
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def union(a, b):
        parent[find(a)] = find(b)
    for (x, y, dia) in pth:
        px, py = to_px(x, y)
        # sample the annulus just outside the drill
        rr = dia / 2 * PXMM + 3
        idsF = set(); idsB = set()
        for k in range(16):
            a = 2 * math.pi * k / 16
            sx, sy = int(round(px + rr * math.cos(a))), int(round(py + rr * math.sin(a)))
            if lf[sy, sx]: idsF.add(("F", lf[sy, sx]))
            if lb[sy, sx]: idsB.add(("B", lb[sy, sx]))
        ids = list(idsF | idsB)
        if not ids:
            print("WARNING: plated hole without copper at", x, y)
        for a_ in ids[1:]:
            union(ids[0], a_)
    # map each pad to its island
    pad_island = {}
    for p in B.all_pads():
        px, py = to_px(p.x, H - p.y)
        rr = p.drill / 2 * PXMM + 3
        sx, sy = int(round(px + rr)), int(round(py))
        lab = lf[sy, sx]
        pad_island[p] = find(("F", lab)) if lab else None
    # compare
    errors = 0
    nets = B.nets()
    island_nets = {}
    for p, isl in pad_island.items():
        if isl is None:
            print("pad without copper:", p.ref, p.num); errors += 1; continue
        island_nets.setdefault(isl, set()).add(p.net if p.net else f"NC:{p.ref}.{p.num}")
    for isl, ns in island_nets.items():
        real = {n for n in ns if not n.startswith("NC:")}
        if len(real) > 1 or (real and len(ns) > len(real)):
            print("SHORT between", sorted(ns)); errors += 1
    for n, pads in nets.items():
        isls = {pad_island[p] for p in pads}
        if len(isls) != 1:
            print("OPEN in net", n, [(p.ref, p.num) for p in pads]); errors += 1
    print(f"Gerber connectivity check: {len(nets)} nets, {errors} problems")
    return errors

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(B.OUT_DIR, "gerber")))
