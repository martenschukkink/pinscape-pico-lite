"""Silkscreen content (board coordinates, mm). Lines + texts, shared by Gerber and KiCad export."""
import board as B

LW = 0.15   # silk line width
TITLE = 1.0   # all connector titles
PINLAB = 0.9  # all connector pin labels

def build():
    lines = []   # (x1,y1,x2,y2,w)
    texts = []   # (text, x, y, size, rot_deg, halign, valign)  halign: L/C/R ; valign: C
    def rect(x1, y1, x2, y2, w=LW):
        lines.extend([(x1, y1, x2, y1, w), (x2, y1, x2, y2, w), (x2, y2, x1, y2, w), (x1, y2, x1, y1, w)])
    def T(s, x, y, size=1.0, rot=0, h="C"):
        texts.append((s, x, y, size, rot, h, "C"))

    comp = {c.ref: c for c in B.comps}

    # --- outlines for everything
    for c in B.comps:
        for (x1, y1, x2, y2) in c.outline:
            rect(x1, y1, x2, y2)

    # --- Pico
    u = comp["U1"]
    x1, y1, x2, y2 = u.outline[0]
    T("Raspberry Pi Pico", (x1 + x2) / 2 + 4, (y1 + y2) / 2, 1.3)
    T("<USB", x1 + 3.2, (y1 + y2) / 2, 1.2)
    for p in u.pads:
        nm = p.name
        if nm in ("ADC_VREF", "3V3_EN", "VSYS", "VBUS"):
            nm = {"ADC_VREF": "VREF", "3V3_EN": "EN", "VSYS": "VSYS", "VBUS": "VBUS"}[nm]
        if nm == "AGND":
            nm = "AGND"
        n = int(p.num)
        if n <= 20:
            T(nm, p.x, p.y - 2.6, 0.75, 90, "L")
        else:
            T(nm, p.x, p.y + 2.6, 0.75, 90, "R")
    # pin-1 dot outside outline
    p1 = u.pads[0]
    T("1", p1.x - 0.0, p1.y + 2.0, 0.9)

    # --- Modules
    a1 = comp["A1"]
    x1, y1, x2, y2 = a1.outline[0]
    T("MMA8451", (x1 + x2) / 2, y1 + 7.0, 1.3)
    for p in a1.pads:
        T(p.name, p.x, p.y - 2.0, 0.75, 90, "L")
    a2 = comp["A2"]
    x1, y1, x2, y2 = a2.outline[0]
    T("ADS1115", (x1 + x2) / 2, y1 + 8.4, 1.3)
    for p in a2.pads:
        n = int(p.num)
        if n <= 6:
            T(p.name, p.x, p.y - 2.0, 0.75, 90, "L")
        else:
            T(p.name, p.x, p.y + 2.0, 0.75, 90, "R")

    # --- passives & switch
    for ref in ("R1", "R2"):
        c = comp[ref]
        xa, ya, xb, yb = c.outline[0]
        T(f"{ref} {c.value}", (xa + xb) / 2, (ya + yb) / 2, 0.8, 90)
    for ref in ("C1", "C2"):
        c = comp[ref]
        xa, ya, xb, yb = c.outline[0]
        T("100n", (xa + xb) / 2, (ya + yb) / 2, 0.7, 90)
    s = comp["SW1"]
    xa, ya, xb, yb = s.outline[0]
    rect(xa + 1.6, ya + 1.6, xb - 1.6, yb - 1.6)
    T("RESET", (xa + xb) / 2, yb + 1.4, 1.0)

    # --- connectors
    for ref in ("J1", "J2", "J3", "J4", "J5"):
        c = comp[ref]
        xa, ya, xb, yb = c.outline[0]
        for p, lab in zip(c.pads, c.pinlabels):
            T(lab, p.x, ya - 0.6, PINLAB, 90, "L")
        T(c.title, (xa + xb) / 2, yb + 1.3, TITLE)
    for ref in ("J6", "J7", "J8", "J9"):
        c = comp[ref]
        xa, ya, xb, yb = c.outline[0]
        for p, lab in zip(c.pads, c.pinlabels):
            T(lab, xa - 0.6, p.y, PINLAB, 0, "R")
        T(c.title, xb + 0.95, (ya + yb) / 2, TITLE, 90, "C")   # title right of the connector, rotated


    # --- title block
    T("PINSCAPE PICO", 58.3, 33.6, 0.9)
    T("LITE v3", 58.3, 36.0, 1.5)
    T("rev 3  2026-12", 58.3, 38.3, 0.75)
    return lines, texts

if __name__ == "__main__":
    l, t = build()
    print(len(l), "lines", len(t), "texts")
