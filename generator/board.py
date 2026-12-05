"""Pinscape Pico Lite v3 - board definition (placement, footprints, netlist).

Coordinates in mm, KiCad convention: origin top-left, x to the right, y down.
Most pads sit on a 0.635 mm (25 mil) routing grid; G() converts grid units to mm.
"""
import math, os

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT_DIR, exist_ok=True)

G_MM = 0.635
def G(n):
    return round(n * G_MM, 4)

BOARD_W = 80.0
BOARD_H = 63.5

# Design rules
TRACK_W = 0.38
CLEARANCE = 0.20
VIA_DRILL = 0.4
VIA_DIA = 0.8
EDGE_CLEAR = 0.5


class Pad:
    def __init__(self, ref, num, x, y, dia, drill, net, shape="circle", name=""):
        self.ref, self.num, self.x, self.y = ref, str(num), x, y
        self.dia, self.drill, self.net, self.shape, self.name = dia, drill, net, shape, name

    @property
    def r(self):
        return self.dia / 2


class Comp:
    def __init__(self, ref, value, footprint, x, y, rot=0, desc="", outline=None):
        self.ref, self.value, self.footprint, self.desc = ref, value, footprint, desc
        self.x, self.y, self.rot = x, y, rot
        self.pads = []
        self.outline = outline or []   # list of (x1,y1,x2,y2) rectangles in board coords (silk)
        self.holes = []                # NPTH holes belonging to the footprint: (x,y,dia)
        self.labels = []               # silk labels: (text, x, y, size, rot)
        self.fab = {}                  # BOM fields

    def pad(self, num, x, y, dia, drill, net, shape="circle", name=""):
        p = Pad(self.ref, num, x, y, dia, drill, net, shape, name)
        self.pads.append(p)
        return p


comps = []
mount_holes = []   # board mounting holes (x,y,dia)

# ---------------------------------------------------------------- Raspberry Pi Pico
# Pico lies with its USB connector at the LEFT board edge, component side up.
# Pin 1 (GP0) is bottom-left; pins 1..20 run left->right on the bottom row,
# pins 40..21 run left->right on the top row.
PICO_TOP_GY, PICO_BOT_GY = 40, 68
PICO_PIN1_GX = 4
pico_pins = {
    1: "GP0", 2: "GP1", 3: "GND", 4: "GP2", 5: "GP3", 6: "GP4", 7: "GP5", 8: "GND",
    9: "GP6", 10: "GP7", 11: "GP8", 12: "GP9", 13: "GND", 14: "GP10", 15: "GP11",
    16: "GP12", 17: "GP13", 18: "GND", 19: "GP14", 20: "GP15",
    21: "GP16", 22: "GP17", 23: "GND", 24: "GP18", 25: "GP19", 26: "GP20", 27: "GP21",
    28: "GND", 29: "GP22", 30: "RUN", 31: "GP26", 32: "GP27", 33: "AGND", 34: "GP28",
    35: "ADC_VREF", 36: "3V3", 37: "3V3_EN", 38: "GND", 39: "VSYS", 40: "VBUS",
}
# Net for each Pico pin
pico_net = {}
for n, nm in pico_pins.items():
    if nm in ("GND", "AGND"):
        pico_net[n] = "GND"
    elif nm == "3V3":
        pico_net[n] = "+3V3"
    elif nm == "GP26":
        pico_net[n] = "SDA"
    elif nm == "GP27":
        pico_net[n] = "SCL"
    elif nm == "GP28":
        pico_net[n] = "ACCEL_INT"
    elif nm == "GP22":
        pico_net[n] = "ADC_RDY"
    elif nm == "RUN":
        pico_net[n] = "RUN"
    elif nm.startswith("GP"):
        pico_net[n] = nm      # button GPIO nets are named after the GPIO
    else:
        pico_net[n] = None    # not connected

def pico_xy(n):
    if n <= 20:
        return G(PICO_PIN1_GX + (n - 1) * 4), G(PICO_BOT_GY)
    return G(PICO_PIN1_GX + (40 - n) * 4), G(PICO_TOP_GY)

pico = Comp("U1", "Raspberry Pi Pico (H)", "Pico_Socketed", 0, 0,
            desc="Raspberry Pi Pico / Pico H in 2x 20-pin 2.54mm sockets")
for n in range(1, 41):
    x, y = pico_xy(n)
    pico.pad(n, x, y, 1.6, 1.0, pico_net[n], "rect" if n == 1 else "circle", pico_pins[n])
px0 = G(PICO_PIN1_GX) - 1.37
py0 = G(PICO_TOP_GY) - 1.61
pico.outline = [(px0, py0, px0 + 51.0, py0 + 21.0)]
pico.usb = (px0 - 1.3, py0 + 10.5)
comps.append(pico)

# ---------------------------------------------------------------- Adafruit MMA8451 (#2019)
# Header row (1x8): VIN GND 3Vo I2 I1 SCL SDA A  (left to right, board face up)
MMA_ROW_GY = 26
MMA_VIN_GX = 14
mma_names = ["VIN", "GND", "3Vo", "I2", "I1", "SCL", "SDA", "A"]
mma_nets = ["+3V3", "GND", None, None, "ACCEL_INT", "SCL", "SDA", None]
mx_left = G(MMA_VIN_GX) - 1.27
mtop = G(MMA_ROW_GY) - 15.24
mma = Comp("A1", "Adafruit MMA8451 #2019", "Adafruit_MMA8451_Module", mx_left, mtop,
           desc="Adafruit MMA8451 triple-axis accelerometer breakout (#2019), on 1x8 header")
for i, (nm, net) in enumerate(zip(mma_names, mma_nets)):
    mma.pad(i + 1, G(MMA_VIN_GX + 4 * i), G(MMA_ROW_GY), 1.6, 1.0, net,
            "rect" if i == 0 else "circle", nm)
mma.outline = [(mx_left, mtop, mx_left + 20.32, mtop + 17.78)]
mma.holes = [(mx_left + 2.54, mtop + 2.54, 2.7), (mx_left + 17.78, mtop + 2.54, 2.7)]
comps.append(mma)

# ---------------------------------------------------------------- Adafruit ADS1115 STEMMA QT (#1085)
# Bottom row: VIN GND SCL SDA ADDR ALRT ; top row: A+ A3 A2 A1 A0 A-
ADS_DROW_GY = 26
ADS_AROW_GY = 6
ADS_VDD_GX = 55
ax_left = G(ADS_VDD_GX) - 6.35
atop = G(ADS_DROW_GY) - 15.24
ads = Comp("A2", "Adafruit ADS1115 #1085 (STEMMA QT)", "Adafruit_ADS1115_STEMMA_Module",
           ax_left, atop, desc="Adafruit ADS1115 16-bit ADC breakout, STEMMA QT version (#1085), on 2x 1x6 headers")
d_names = ["VIN", "GND", "SCL", "SDA", "ADDR", "ALRT"]
d_nets = ["+3V3", "GND", "SCL", "SDA", "GND", "ADC_RDY"]
a_names = ["A+", "A3", "A2", "A1", "A0", "A-"]
a_nets = ["AVDD", "AREF", None, None, "PLUNGER", "AGND"]
for i in range(6):
    ads.pad(i + 1, G(ADS_VDD_GX + 4 * i), G(ADS_DROW_GY), 1.6, 1.0, d_nets[i],
            "rect" if i == 0 else "circle", d_names[i])
for i in range(6):
    ads.pad(i + 7, G(ADS_VDD_GX + 4 * i), G(ADS_AROW_GY), 1.6, 1.0, a_nets[i],
            "rect" if i == 0 else "circle", a_names[i])
ads.outline = [(ax_left, atop, ax_left + 25.4, atop + 17.78)]
ads.holes = [(ax_left + 2.54, atop + 2.54, 2.7), (ax_left + 22.86, atop + 2.54, 2.7),
             (ax_left + 2.54, atop + 15.24, 2.7), (ax_left + 22.86, atop + 15.24, 2.7)]
comps.append(ads)

# ---------------------------------------------------------------- Plunger reference divider + filter caps
def axial_res(ref, value, gx, gy1, gy2, net1, net2):
    c = Comp(ref, value, "R_Axial_P10.16mm_Vertical", G(gx), G(gy1))
    c.pad(1, G(gx), G(gy1), 1.6, 0.8, net1)
    c.pad(2, G(gx), G(gy2), 1.6, 0.8, net2)
    y1, y2 = G(gy1), G(gy2)
    c.outline = [(G(gx) - 1.3, y1 + 1.9, G(gx) + 1.3, y2 - 1.9)]
    comps.append(c)
    return c

def disc_cap(ref, value, gx, gy1, gy2, net1, net2):
    c = Comp(ref, value, "C_Disc_P5.08mm_Vertical", G(gx), G(gy1))
    c.pad(1, G(gx), G(gy1), 1.6, 0.8, net1)
    c.pad(2, G(gx), G(gy2), 1.6, 0.8, net2)
    c.outline = [(G(gx) - 1.4, G(gy1) - 1.4, G(gx) + 1.4, G(gy2) + 1.4)]
    comps.append(c)
    return c

R1 = axial_res("R1", "10k", 88, 4, 20, "AVDD", "AREF")
R2 = axial_res("R2", "10k", 93, 4, 20, "AREF", "AGND")
C1 = disc_cap("C1", "100nF", 98, 4, 12, "AREF", "AGND")
C2 = disc_cap("C2", "100nF", 103, 4, 12, "PLUNGER", "AGND")

# ---------------------------------------------------------------- Reset button (RUN -> GND)
sw = Comp("SW1", "Reset", "SW_PUSH_6mm_THT", G(88), G(30))
sx, sy = G(88), G(30)
# 6x6 mm tactile switch, pins 6.5 x 4.5 mm. Diagonal pins are always on opposite sides of the contact.
sw.pad(1, sx, sy, 1.8, 1.0, "RUN")
sw.pad(2, sx + 6.5, sy, 1.8, 1.0, None)
sw.pad(3, sx, sy + 4.5, 1.8, 1.0, None)
sw.pad(4, sx + 6.5, sy + 4.5, 1.8, 1.0, "GND")
sw.outline = [(sx + 0.25, sy - 0.75, sx + 6.25, sy + 5.25)]
comps.append(sw)

# ---------------------------------------------------------------- Connectors (Molex KK 254, 2.54 mm, friction lock)
def kk_header(ref, title, pins, gx, gy, vertical=False, ramp_side=+1):
    """pins: list of (label, net). Horizontal row by default (pin 1 left).
    vertical=True: column, pin 1 at top. ramp_side: which side the body/ramp extends to."""
    n = len(pins)
    c = Comp(ref, f"Molex KK-254 {n}-pin", f"Molex_KK-254_1x{n:02d}", G(gx), G(gy),
             desc=f"{title}")
    c.title = title
    for i, (lab, net) in enumerate(pins):
        if vertical:
            x, y = G(gx), G(gy + 4 * i)
        else:
            x, y = G(gx + 4 * i), G(gy)
        c.pad(i + 1, x, y, 1.8, 1.2, net, "rect" if i == 0 else "circle", lab)
    L = (n - 1) * 2.54
    if vertical:
        x0 = G(gx)
        c.outline = [(x0 - 2.95 if ramp_side < 0 else x0 - 2.95, G(gy) - 1.27,
                      x0 + 2.95, G(gy) + L + 1.27)]
    else:
        y0 = G(gy)
        c.outline = [(G(gx) - 1.27, y0 - 2.95, G(gx) + L + 1.27, y0 + 2.95)]
    c.vertical = vertical
    c.pinlabels = [p[0] for p in pins]
    comps.append(c)
    return c

BOT_GY = 90
# Uniform connector spacing: 7 grid (4.445 mm) pin-to-pin across every gap -> 1.905 mm between header bodies
GAP = 7
J1 = kk_header("J1", "LEFT", [("FLIP", "GP0"), ("FLIP2", "GP1"), ("MAGNA", "GP2"), ("GND", "GND")], 14, BOT_GY)
J2 = kk_header("J2", "RIGHT", [("FLIP", "GP3"), ("FLIP2", "GP4"), ("MAGNA", "GP5"), ("GND", "GND")], 14 + 12 + GAP, BOT_GY)
J3 = kk_header("J3", "FRONT", [("START", "GP6"), ("BUYIN", "GP7"), ("EXIT", "GP8"), ("LAUNCH", "GP9"), ("GND", "GND")], 14 + 2 * (12 + GAP), BOT_GY)
J4 = kk_header("J4", "CTRL PANEL", [("CANCEL", "GP10"), ("PREV", "GP11"), ("NEXT", "GP12"), ("ENTER", "GP13"), ("GND", "GND")], 14 + 2 * (12 + GAP) + 16 + GAP, BOT_GY)
J5 = kk_header("J5", "VOLUME", [("VOL+", "GP14"), ("VOL-", "GP15"), ("GND", "GND")], 14 + 2 * (12 + GAP) + 2 * (16 + GAP), BOT_GY)

RIGHT_GX = 117
J8 = kk_header("J8", "PLUNGER", [("+3V3", "AVDD"), ("WIPER", "PLUNGER"), ("GND", "AGND")], RIGHT_GX, 14, vertical=True)
J7 = kk_header("J7", "SPARE", [("SPARE1", "GP16"), ("SPARE2", "GP17"), ("GND", "GND")], RIGHT_GX, 14 + 8 + 12 + 2 * GAP, vertical=True)
J6 = kk_header("J6", "COIN DOOR", [("DOOR", "GP18"), ("LEFT", "GP19"), ("MIDDLE", "GP20"), ("RIGHT", "GP21"), ("GND", "GND")], RIGHT_GX, 14 + 16 + 12 + 3 * GAP, vertical=True)
J9 = kk_header("J9", "I2C", [("GND", "GND"), ("3V3", "+3V3"), ("SDA", "SDA"), ("SCL", "SCL")], RIGHT_GX, 14 + 8 + GAP, vertical=True)

# ---------------------------------------------------------------- Mounting holes (M3)
for (x, y) in [(4, 4), (BOARD_W - 4, 4), (4, BOARD_H - 4), (BOARD_W - 4, BOARD_H - 4)]:
    mount_holes.append((x, y, 3.2))


def all_pads():
    for c in comps:
        for p in c.pads:
            yield p

def nets():
    s = {}
    for p in all_pads():
        if p.net:
            s.setdefault(p.net, []).append(p)
    return s

def npth_holes():
    h = list(mount_holes)
    for c in comps:
        h += c.holes
    return h

def keepouts():
    """copper keep-out circles around screw holes: (x, y, radius)"""
    k = [(x, y, 3.2) for (x, y, d) in mount_holes]          # M3 screw head / washer ~6.4 mm
    for c in comps:
        k += [(x, y, 2.6) for (x, y, d) in c.holes]           # M2.5 nylon screw / standoff ~5.2 mm
    return k


if __name__ == "__main__":
    ns = nets()
    for k in sorted(ns):
        print(f"{k:10s}", " ".join(f"{p.ref}.{p.num}({p.name})" for p in ns[k]))
    print(len(ns), "nets")
