import os
"""Draw a label-style schematic sheet (PDF + PNG) from the board netlist."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import board as B

NETCOL = {"GND": "#333333", "+3V3": "#c0392b", "AGND": "#555555", "AVDD": "#c0392b",
          "SDA": "#1f6fb2", "SCL": "#1f6fb2", "AREF": "#8e44ad", "PLUNGER": "#8e44ad"}

def col(n):
    if n is None:
        return "#999999"
    if n.startswith("GP"):
        return "#1e8449"
    return NETCOL.get(n, "#d35400")

fig = plt.figure(figsize=(16.5, 11.7))   # A3 landscape
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 420); ax.set_ylim(297, 0); ax.axis("off")
F = dict(family="DejaVu Sans")

def box(x, y, w, h, title, sub=""):
    ax.add_patch(Rectangle((x, y), w, h, fill=False, lw=1.4))
    ax.text(x + w / 2, y - 3, title, ha="center", va="bottom", fontsize=10, weight="bold", **F)
    if sub:
        ax.text(x + w / 2, y + h + 2, sub, ha="center", va="top", fontsize=7, style="italic", **F)

def pin(x, y, side, num, name, net, stub=10):
    sx = x - stub if side == "L" else x + stub
    ax.plot([x, sx], [y, y], color="k", lw=0.8)
    ax.text(x + (1.5 if side == "L" else -1.5), y, f"{name}", ha="left" if side == "L" else "right",
            va="center", fontsize=6.5, **F)
    ax.text((x + sx) / 2, y - 0.6, str(num), ha="center", va="bottom", fontsize=5, color="#777", **F)
    lab = net if net else "n.c."
    ax.text(sx + (-1 if side == "L" else 1), y, lab, ha="right" if side == "L" else "left", va="center",
            fontsize=7, color=col(net), weight="bold" if net else "normal",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=col(net), lw=0.6) if net else None, **F)

comp = {c.ref: c for c in B.comps}

# --- Pico
u = comp["U1"]
x0, y0, w, h = 190, 40, 46, 20 * 6 + 4
box(x0, y0, w, h, "U1  Raspberry Pi Pico / Pico H", "socketed, 2x 20-pin 2.54 mm")
for p in u.pads:
    n = int(p.num)
    if n <= 20:
        pin(x0, y0 + 5 + (n - 1) * 6, "L", n, p.name, p.net)
    else:
        pin(x0 + w, y0 + 5 + (40 - n) * 6, "R", n, p.name, p.net)

# --- MMA8451
a1 = comp["A1"]
x0, y0 = 318, 40
box(x0, y0, 34, 8 * 6 + 4, "A1  Adafruit MMA8451 (#2019)", "I2C 0x1D (A open)  -  I1 = data-ready interrupt")
for i, p in enumerate(a1.pads):
    pin(x0, y0 + 5 + i * 6, "L", p.num, p.name, p.net)

# --- ADS1115
a2 = comp["A2"]
x0, y0 = 318, 125
box(x0, y0, 34, 6 * 6 + 4, "A2  Adafruit ADS1115 STEMMA QT (#1085)", "I2C 0x48 (ADDR=GND)  -  A+/A- = filtered supply out")
for i, p in enumerate(a2.pads[:6]):
    pin(x0, y0 + 5 + i * 6, "L", p.num, p.name, p.net)
for i, p in enumerate(a2.pads[6:]):
    pin(x0 + 34, y0 + 5 + i * 6, "R", p.num, p.name, p.net)

# --- plunger network drawing
x0, y0 = 325, 200
ax.text(x0 + 30, y0 - 4, "Plunger reference divider + filtering", ha="center", fontsize=10, weight="bold", **F)
def res(x, y1, y2, lab):
    ax.plot([x, x], [y1, y1 + 4], "k", lw=0.9); ax.plot([x, x], [y2 - 4, y2], "k", lw=0.9)
    ax.add_patch(Rectangle((x - 2, y1 + 4), 4, y2 - y1 - 8, fill=False, lw=0.9))
    ax.text(x + 3, (y1 + y2) / 2, lab, va="center", fontsize=7, **F)
def cap(x, y1, y2, lab):
    ym = (y1 + y2) / 2
    ax.plot([x, x], [y1, ym - 1], "k", lw=0.9); ax.plot([x, x], [ym + 1, y2], "k", lw=0.9)
    ax.plot([x - 3, x + 3], [ym - 1, ym - 1], "k", lw=1.4); ax.plot([x - 3, x + 3], [ym + 1, ym + 1], "k", lw=1.4)
    ax.text(x + 4, ym, lab, va="center", fontsize=7, **F)
def lab(x, y, n, ha="center", va="bottom"):
    ax.text(x, y, n, ha=ha, va=va, fontsize=7, color=col(n), weight="bold", **F)
ax.plot([x0, x0 + 60], [y0 + 6, y0 + 6], "k", lw=0.9); lab(x0 + 30, y0 + 5, "AVDD (A+)")
res(x0 + 10, y0 + 6, y0 + 30, "R1 10k")
ax.plot([x0 + 10, x0 + 30], [y0 + 30, y0 + 30], "k", lw=0.9); lab(x0 + 20, y0 + 29, "AREF (A3)")
res(x0 + 10, y0 + 30, y0 + 54, "R2 10k")
cap(x0 + 30, y0 + 30, y0 + 54, "C1 100n")
cap(x0 + 50, y0 + 30, y0 + 54, "C2 100n"); lab(x0 + 50, y0 + 29, "PLUNGER (A0)")
ax.plot([x0, x0 + 60], [y0 + 54, y0 + 54], "k", lw=0.9); lab(x0 + 30, y0 + 58, "AGND (A-)", va="top")
ax.text(x0 + 30, y0 + 66, "AIN3 = AVDD/2 = 1.65 V reference;  plunger read as AIN0 - AIN3 (+/-1.65 V)\n"
        "ADS1115 range +/-2.048 V  ->  config: channel \"AIN0/AIN3\", voltageRange 2.048",
        ha="center", va="top", fontsize=6.5, **F)

# --- connectors
def conn(c, x0, y0, side="L"):
    n = len(c.pads)
    box(x0, y0, 22, n * 6 + 2, f"{c.ref}  {c.title}", c.value)
    for i, p in enumerate(c.pads):
        pin(x0 if side == "L" else x0 + 22, y0 + 4 + i * 6, side, p.num, p.name, p.net)
y = 20
for ref in ("J1", "J2", "J3", "J4", "J5"):
    c = comp[ref]
    conn(c, 40, y, "R")
    y += len(c.pads) * 6 + 16
y = 20
for ref in ("J6", "J7", "J8", "J9"):
    c = comp[ref]
    conn(c, 95, y, "R")
    y += len(c.pads) * 6 + 16
s = comp["SW1"]
box(95, y + 4, 22, 14, "SW1  RESET", "6x6 mm tactile, diagonal pins used")
pin(95, y + 8, "L", 1, "", "RUN"); pin(95 + 22, y + 14, "R", 4, "", "GND")

ax.text(10, 288, "Pinscape Pico Lite v3  -  schematic (net-label style). Nets with the same name are connected. "
        "Buttons are active-low: switch between the GPxx pin and GND; Pinscape enables the internal pull-ups.",
        fontsize=8, **F)
ax.text(410, 288, "2026-12-05", ha="right", fontsize=8, **F)
fig.savefig(os.path.join(B.OUT_DIR, "PinscapePicoLite_v3-schematic.pdf"))
fig.savefig(os.path.join(B.OUT_DIR, "PinscapePicoLite_v3-schematic.png"), dpi=110)
print("ok")
