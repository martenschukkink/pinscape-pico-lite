"""Regenerate the Pinscape Pico Lite v3 board files and copy them into the repository.

    python3 build.py

Steps: route -> design-rule/connectivity check -> Gerbers + drill -> read-back check of the
Gerbers -> KiCad files -> schematic -> 1:1 print PDF. The build stops if any check fails.
Intermediate files go to generator/out/ (ignored by git); deliverables are copied to
../kicad, ../fabrication and ../docs.

Requires Python 3 with numpy, scipy, matplotlib and Pillow.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import board as B
import router, drc, export_gerber, export_kicad, gerber_check

OUT = B.OUT_DIR
NAME = "PinscapePicoLite_v3"

# 1. route + independent checks
R = router.run(verbose=False)
assert not R.failed, f"routing failed: {R.failed}"
json.dump(dict(tracks=R.tracks, vias=R.vias, failed=R.failed), open(os.path.join(OUT, "route.json"), "w"))
errors, warnings, mc = drc.check([tuple(t) for t in R.tracks], [tuple(v) for v in R.vias], verbose=False)
print(f"DRC: {len(errors)} errors, {len(warnings)} warnings, min clearance {mc:.3f} mm, "
      f"{len(R.tracks)} track segments, {len(R.vias)} vias")
for e in errors + warnings:
    print("  ", e)
assert not errors and not warnings

# 2. Gerbers + drill, then read them back and check connectivity from the pixels
shutil.rmtree(os.path.join(OUT, "gerber"), ignore_errors=True)
export_gerber.export(os.path.join(OUT, "route.json"), os.path.join(OUT, "gerber"), NAME)
assert gerber_check.main(os.path.join(OUT, "gerber")) == 0

# 3. KiCad, schematic, 1:1 print
export_kicad.export(os.path.join(OUT, "route.json"), os.path.join(OUT, "kicad"), NAME)
subprocess.run([sys.executable, os.path.join(HERE, "schematic.py")], check=True, cwd=HERE)

from PIL import Image, ImageDraw, ImageFont
im = Image.open(os.path.join(OUT, "gerber_preview_top.png")).convert("RGB")
page = Image.new("RGB", (210 * 20, 297 * 20), "white")       # A4 at 20 px/mm = 508 dpi
page.paste(im, (20 * 20, 30 * 20))
d = ImageDraw.Draw(page)
fnt = ImageFont.truetype("DejaVuSans-Bold.ttf", 60)
d.text((400, 200), "Pinscape Pico Lite v3 - 1:1 print check (print at 100% / actual size)", fill="black", font=fnt)
y = 30 * 20 + im.size[1] + 60
d.rectangle([400, y, 400 + 100 * 20, y + 20], fill="black")
for k in range(0, 101, 10):
    d.line([400 + k * 20, y - 30, 400 + k * 20, y + 40], fill="black", width=4)
d.text((400, y + 60), "this bar must measure exactly 100 mm", fill="black", font=fnt)
page.save(os.path.join(OUT, f"{NAME}-print-1to1.pdf"), resolution=508.0)

# 4. copy deliverables into the repository
def put(src, dst_dir, dst_name=None):
    os.makedirs(os.path.join(REPO, dst_dir), exist_ok=True)
    shutil.copy(src, os.path.join(REPO, dst_dir, dst_name or os.path.basename(src)))

for f in os.listdir(os.path.join(OUT, "kicad")):
    put(os.path.join(OUT, "kicad", f), "kicad")
put(os.path.join(OUT, f"{NAME}-gerbers.zip"), "fabrication")
put(os.path.join(OUT, f"{NAME}-schematic.pdf"), "docs")
put(os.path.join(OUT, f"{NAME}-schematic.png"), "docs")
put(os.path.join(OUT, f"{NAME}-print-1to1.pdf"), "docs")
put(os.path.join(OUT, "gerber_preview_top.png"), "docs", f"{NAME}-top.png")
put(os.path.join(OUT, "gerber_preview_bottom_mirrored.png"), "docs", f"{NAME}-bottom.png")
print("done: kicad/, fabrication/ and docs/ updated")
