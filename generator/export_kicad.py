"""Write a KiCad 7+ board (.kicad_pcb) and project (.kicad_pro) from the board model."""
import json, uuid, os
import board as B
import silk
from router import POWER_NETS, POWER_W

_UUID_NS = uuid.UUID("6f1c2b0e-5a0d-4a53-9c1e-70b1c0a7e301")
_uuid_counter = [0]
def u():
    _uuid_counter[0] += 1
    return str(uuid.uuid5(_UUID_NS, f"pplite3-{_uuid_counter[0]}"))

def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'

def f(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"

LAYERS = """  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1")
    (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user)
    (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )"""

def export(route_json, outdir, name="PinscapePicoLite_v3"):
    _uuid_counter[0] = 0
    os.makedirs(outdir, exist_ok=True)
    d = json.load(open(route_json))
    nets = sorted(B.nets())
    netnum = {n: i + 1 for i, n in enumerate(nets)}
    L = []
    L.append('(kicad_pcb (version 20221018) (generator pcbnew)')
    L.append('  (general (thickness 1.6))')
    L.append('  (paper "A4")')
    L.append('  (title_block (title "Pinscape Pico Lite v3") (date "2026-12-05") (rev "3.0") (company "Marten Schukkink") (comment 1 "Generated board - open in KiCad, refill nothing, run DRC before ordering"))')
    L.append(LAYERS)
    L.append('  (setup (pad_to_mask_clearance 0.05) (allow_soldermask_bridges_in_footprints no))')
    L.append('  (net 0 "")')
    for n in nets:
        L.append(f'  (net {netnum[n]} {q(n)})')

    def footprint(c, extra_pads=()):
        ox, oy = c.pads[0].x, c.pads[0].y
        out = [f'  (footprint {q("PinscapePicoLite:" + c.footprint)} (layer "F.Cu") (tstamp {u()}) (at {f(ox)} {f(oy)})',
               f'    (descr {q(c.desc or c.value)})',
               '    (attr through_hole)']
        x1, y1, x2, y2 = c.outline[0] if c.outline else (ox - 2, oy - 2, ox + 2, oy + 2)
        out.append(f'    (fp_text reference {q(c.ref)} (at {f(x1 - ox + 1.5)} {f(y1 - oy - 0.8)}) (layer "F.Fab") (tstamp {u()})'
                   ' (effects (font (size 1 1) (thickness 0.15))))')
        out.append(f'    (fp_text value {q(c.value)} (at {f((x1 + x2) / 2 - ox)} {f(y2 - oy + 1.0)}) (layer "F.Fab") (tstamp {u()})'
                   ' (effects (font (size 0.8 0.8) (thickness 0.12))))')
        for (a, b, c_, e) in c.outline:
            out.append(f'    (fp_rect (start {f(a - ox)} {f(b - oy)}) (end {f(c_ - ox)} {f(e - oy)})'
                       f' (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {u()}))')
            out.append(f'    (fp_rect (start {f(a - ox - 0.25)} {f(b - oy - 0.25)}) (end {f(c_ - ox + 0.25)} {f(e - oy + 0.25)})'
                       f' (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {u()}))')
        for p in c.pads:
            shape = "rect" if p.shape == "rect" else "circle"
            net = f' (net {netnum[p.net]} {q(p.net)})' if p.net else ''
            pin = f' (pinfunction {q(p.name)})' if p.name else ''
            out.append(f'    (pad {q(p.num)} thru_hole {shape} (at {f(p.x - ox)} {f(p.y - oy)}) (size {f(p.dia)} {f(p.dia)})'
                       f' (drill {f(p.drill)}) (layers "*.Cu" "*.Mask"){net}{pin} (tstamp {u()}))')
        for (hx, hy, hd) in c.holes:
            out.append(f'    (pad "" np_thru_hole circle (at {f(hx - ox)} {f(hy - oy)}) (size {f(hd)} {f(hd)}) (drill {f(hd)})'
                       f' (layers "*.Cu" "*.Mask") (tstamp {u()}))')
        out.append('  )')
        return out

    for c in B.comps:
        L += footprint(c)
    for i, (x, y, dia) in enumerate(B.mount_holes):
        L += [f'  (footprint "MountingHole:MountingHole_3.2mm_M3" (layer "F.Cu") (tstamp {u()}) (at {f(x)} {f(y)})',
              '    (descr "Mounting hole M3")', '    (attr exclude_from_pos_files exclude_from_bom)',
              f'    (fp_text reference "H{i+1}" (at 0 -4) (layer "F.Fab") (tstamp {u()}) (effects (font (size 1 1) (thickness 0.15))))',
              f'    (fp_text value "M3" (at 0 4) (layer "F.Fab") (tstamp {u()}) (effects (font (size 1 1) (thickness 0.15))))',
              f'    (fp_circle (center 0 0) (end 3.2 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {u()}))',
              f'    (pad "" np_thru_hole circle (at 0 0) (size {f(dia)} {f(dia)}) (drill {f(dia)}) (layers "*.Cu" "*.Mask") (tstamp {u()}))',
              '  )']
    # board outline
    L.append(f'  (gr_rect (start 0 0) (end {f(B.BOARD_W)} {f(B.BOARD_H)}) (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts") (tstamp {u()}))')
    # silkscreen
    lines, texts = silk.build()
    for (x1, y1, x2, y2, w) in lines:
        L.append(f'  (gr_line (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) (stroke (width {f(w)}) (type default)) (layer "F.SilkS") (tstamp {u()}))')
    for (s, x, y, size, rot, ha, va) in texts:
        th = 0.15 if size >= 0.9 else 0.12
        just = {"L": " (justify left)", "R": " (justify right)", "C": ""}[ha]
        ang = f" {f(rot)}" if rot else ""
        L.append(f'  (gr_text {q(s)} (at {f(x)} {f(y)}{ang}) (layer "F.SilkS") (tstamp {u()})'
                 f' (effects (font (size {f(size)} {f(size)}) (thickness {th})){just}))')
    # tracks / vias
    for (x1, y1, x2, y2, w, lay, net) in d["tracks"]:
        L.append(f'  (segment (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) (width {f(w)}) (layer "{lay}.Cu") (net {netnum[net]}) (tstamp {u()}))')
    for (x, y, net) in d["vias"]:
        L.append(f'  (via (at {f(x)} {f(y)}) (size {f(B.VIA_DIA)}) (drill {f(B.VIA_DRILL)}) (layers "F.Cu" "B.Cu") (net {netnum[net]}) (tstamp {u()}))')
    L.append(')')
    pcb = os.path.join(outdir, f"{name}.kicad_pcb")
    open(pcb, "w").write("\n".join(L) + "\n")

    def netclass(name_, w):
        return {"name": name_, "clearance": B.CLEARANCE, "track_width": w, "via_diameter": B.VIA_DIA,
                "via_drill": B.VIA_DRILL, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                "line_style": 0, "wire_width": 6, "bus_width": 12,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
    pro = {
        "board": {"design_settings": {"defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2,
                                                    "silk_line_width": 0.15, "silk_text_size_h": 1.0,
                                                    "silk_text_size_v": 1.0, "silk_text_thickness": 0.15},
                                       "rules": {"min_clearance": 0.15, "min_track_width": 0.2, "min_via_diameter": 0.6,
                                                 "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.4,
                                                 "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25,
                                                 "min_silk_clearance": 0.0, "min_text_height": 0.7,
                                                 "min_text_thickness": 0.1}}},
        "meta": {"filename": f"{name}.kicad_pro", "version": 1},
        "net_settings": {"classes": [netclass("Default", B.TRACK_W), netclass("Power", POWER_W)],
                         "meta": {"version": 3},
                         "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in sorted(POWER_NETS)]},
        "pcbnew": {"last_paths": {}}
    }
    proj = os.path.join(outdir, f"{name}.kicad_pro")
    json.dump(pro, open(proj, "w"), indent=2)
    return pcb, proj

if __name__ == "__main__":
    print(export(os.path.join(B.OUT_DIR, "route.json"), os.path.join(B.OUT_DIR, "kicad")))
