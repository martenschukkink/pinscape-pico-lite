import os
"""Render the board model to PNG (top view, both layers or one layer)."""
from PIL import Image, ImageDraw, ImageFont
import board as B

S = 12  # px per mm
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def render(path, tracks=(), vias=(), layers=("F", "B"), title=None, labels=True):
    W, H = int(B.BOARD_W * S) + 40, int(B.BOARD_H * S) + 40
    im = Image.new("RGB", (W, H), (30, 30, 30))
    d = ImageDraw.Draw(im, "RGBA")
    o = 20
    T = lambda x, y: (o + x * S, o + y * S)
    d.rectangle([T(0, 0), T(B.BOARD_W, B.BOARD_H)], fill=(20, 80, 40), outline=(230, 230, 0))
    col = {"F": (200, 60, 60, 220), "B": (60, 110, 230, 200)}
    for L in ("B", "F"):
        if L not in layers:
            continue
        for (x1, y1, x2, y2, w, lay, net) in tracks:
            if lay == L:
                d.line([T(x1, y1), T(x2, y2)], fill=col[L], width=max(1, int(w * S)))
                r = w * S / 2
                for (x, y) in ((x1, y1), (x2, y2)):
                    cx, cy = T(x, y)
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col[L])
    try:
        fnt = ImageFont.truetype(FONT, 11)
        fbig = ImageFont.truetype(FONT, 15)
    except Exception:
        fnt = fbig = None
    for c in B.comps:
        for (x1, y1, x2, y2) in c.outline:
            d.rectangle([T(x1, y1), T(x2, y2)], outline=(240, 240, 240))
        for (x, y, dia) in c.holes:
            cx, cy = T(x, y); r = dia / 2 * S
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0), outline=(200, 200, 200))
        if labels:
            x1, y1, _, _ = c.outline[0] if c.outline else (c.x, c.y, 0, 0)
            d.text(T(x1 + 0.3, y1 + 0.2), c.ref, fill=(255, 255, 0), font=fnt)
    for p in B.all_pads():
        cx, cy = T(p.x, p.y); r = p.dia / 2 * S
        fill = (212, 175, 55)
        if p.shape == "rect":
            d.rectangle([cx - r, cy - r, cx + r, cy + r], fill=fill)
        else:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)
        rd = p.drill / 2 * S
        d.ellipse([cx - rd, cy - rd, cx + rd, cy + rd], fill=(20, 20, 20))
    for (x, y, dia) in B.mount_holes:
        cx, cy = T(x, y); r = dia / 2 * S
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 0, 0), outline=(200, 200, 200))
    for (x, y) in vias:
        cx, cy = T(x, y); r = B.VIA_DIA / 2 * S; rd = B.VIA_DRILL / 2 * S
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 220, 220))
        d.ellipse([cx - rd, cy - rd, cx + rd, cy + rd], fill=(20, 20, 20))
    if title:
        d.text((o, 2), title, fill=(255, 255, 255), font=fbig)
    im.save(path)

if __name__ == "__main__":
    render(os.path.join(B.OUT_DIR, "placement.png"), title="placement")
