"""Report how much of each net class is on which layer, and vias per net."""
import json, math, collections, sys, os
import router
d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(router.B.OUT_DIR, "route.json")))
L = collections.defaultdict(lambda: {"F": 0.0, "B": 0.0})
for (x1, y1, x2, y2, w, lay, net) in d["tracks"]:
    L[net][lay] += math.hypot(x2 - x1, y2 - y1)
vias = collections.Counter(v[2] for v in d["vias"])
def tot(nets):
    f = sum(L[n]["F"] for n in nets); b = sum(L[n]["B"] for n in nets); return f, b
f, b = tot(router.BUTTON_NETS); print(f"button GPIO tracks: back {b:.0f} mm, front {f:.0f} mm ({100*b/(f+b):.0f}% on back)")
f, b = tot({"GND"}); print(f"GND tracks:         front {f:.0f} mm, back {b:.0f} mm ({100*f/(f+b):.0f}% on front)")
for n in sorted(L):
    if n in router.BUTTON_NETS and (L[n]["F"] > 0 or vias[n]):
        print(f"  {n}: front {L[n]['F']:.1f} mm, vias {vias[n]}")
print("vias per net:", dict(vias))
