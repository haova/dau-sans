import argparse
import math
from pathlib import Path

from editor_lib import font_to_json, serve_data
from glyphsLib import GSAnchor, GSComponent, GSFont, GSGlyph, GSLayer, GSNode, GSPath
from glyphsLib.types import Point

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
SOURCES = ROOT / "sources"
OLD_NAME = "DM Sans"
NEW_NAME = "Dau Sans"

DOTBELOW_SPECS = [
    ("Adotbelow", "1EA0", "A"),
    ("adotbelow", "1EA1", "a"),
    ("Abrevedotbelow", "1EB6", "Abreve"),
    ("abrevedotbelow", "1EB7", "abreve"),
    ("Acircumflexdotbelow", "1EAC", "Acircumflex"),
    ("acircumflexdotbelow", "1EAD", "acircumflex"),
    ("Edotbelow", "1EB8", "E"),
    ("edotbelow", "1EB9", "e"),
    ("Ecircumflexdotbelow", "1EC6", "Ecircumflex"),
    ("ecircumflexdotbelow", "1EC7", "ecircumflex"),
    ("Idotbelow", "1ECA", "I"),
    ("idotbelow", "1ECB", "i"),
    ("Odotbelow", "1ECC", "O"),
    ("odotbelow", "1ECD", "o"),
    ("Ocircumflexdotbelow", "1ED8", "Ocircumflex"),
    ("ocircumflexdotbelow", "1ED9", "ocircumflex"),
    ("Udotbelow", "1EE4", "U"),
    ("udotbelow", "1EE5", "u"),
    ("Ydotbelow", "1EF4", "Y"),
    ("ydotbelow", "1EF5", "y"),
]

BASE_FALLBACK = {
    "Abreve": "A",
    "abreve": "a",
    "Acircumflex": "A",
    "acircumflex": "a",
    "Ecircumflex": "E",
    "ecircumflex": "e",
    "Ocircumflex": "O",
    "ocircumflex": "o",
}


def points_bounds(nodes):
    xs = [n.position.x for n in nodes]
    ys = [n.position.y for n in nodes]
    if not xs:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs), max(ys)


def layer_bounds(layer: GSLayer):
    return points_bounds([n for p in layer.paths for n in p.nodes])


def find_anchor(layer: GSLayer, name: str):
    for anchor in layer.anchors:
        if anchor.name == name:
            return anchor
    return None


def ensure_layer(glyph: GSGlyph, master_id: str):
    layer = glyph.layers[master_id]
    if layer is None:
        layer = GSLayer()
        layer.layerId = master_id
        layer.associatedMasterId = master_id
        glyph.layers.append(layer)
    return layer


def add_dotbelowcomb(font: GSFont):
    """Build dotbelowcomb from the dot of `i`, positioned below baseline per master."""
    if font.glyphs["dotbelowcomb"] is not None:
        return
    i_glyph = font.glyphs["i"]
    accent_glyph = font.glyphs["dotaccentcomb"]
    glyph = GSGlyph("dotbelowcomb")
    glyph.unicode = "0323"
    glyph.category = "Mark"
    glyph.subCategory = "Nonspacing"
    font.glyphs.append(glyph)

    for master in font.masters:
        i_layer = i_glyph.layers[master.id]
        accent_layer = accent_glyph.layers[master.id]
        dst_layer = ensure_layer(glyph, master.id)
        dst_layer.width = 0

        # 1. Extract the upper dot contour from `i` and measure its bounds/center.
        dot_path = max(i_layer.paths, key=lambda p: min(n.position.y for n in p.nodes))
        ixmin, iymin, ixmax, iymax = points_bounds(dot_path.nodes)
        icx, icy = (ixmin + ixmax) / 2, (iymin + iymax) / 2
        w = ixmax - ixmin

        # 2. Reuse dotaccentcomb's clearance from `_top` to its bottom edge (min 50u).
        _, d_ymin, _, _ = layer_bounds(accent_layer)
        top_anchor = find_anchor(accent_layer, "_top")
        ty = top_anchor.position.y if top_anchor else d_ymin - 60
        gap = max(d_ymin - ty, 50.0)

        # 3. Compute integer offsets: place dot top at `-gap` and align center on the
        #    master's italic axis passing through `(w / 2, 0)`.
        dy = round(-gap - iymax)
        new_cy = icy + dy
        slant = (
            math.tan(math.radians(master.italicAngle)) if master.italicAngle else 0.0
        )
        dx = round((w / 2 + slant * new_cy) - icx)

        # 4. Clone `i`'s dot and translate by `(dx, dy)` to preserve its exact outline.
        cloned = dot_path.clone()
        for node in cloned.nodes:
            node.position.x += dx
            node.position.y += dy
        dst_layer.paths.append(cloned)

        # 5. Project the translated center back to `y = 0` along the slant for `_bottom`.
        anchor_x = round((icx + dx) - slant * new_cy)
        dst_layer.anchors.append(GSAnchor("_bottom", Point(anchor_x, 0)))


def base_bottom_pos(font: GSFont, base_name: str, master):
    root_name = BASE_FALLBACK.get(base_name, base_name)
    base_layer = font.glyphs[root_name].layers[master.id]

    if root_name == "y":
        _, _, xmax, _ = layer_bounds(base_layer)
        low_xs = [
            n.position.x
            for p in base_layer.paths
            for n in p.nodes
            if n.position.y < -100
        ]
        desc_right = max(low_xs) if low_xs else base_layer.width * 0.4
        return (desc_right + xmax) / 2 + 20, 0.0

    bottom = find_anchor(base_layer, "bottom")
    if bottom is not None:
        return bottom.position.x, bottom.position.y

    top = find_anchor(base_layer, "top")
    if top is not None:
        dx = (
            math.tan(math.radians(master.italicAngle)) * (-top.position.y)
            if master.italicAngle
            else 0.0
        )
        return top.position.x + dx, 0.0

    xmin, _, xmax, _ = layer_bounds(base_layer)
    return (xmin + xmax) / 2, 0.0


def add_dotbelow_composites(font: GSFont):
    mark_glyph = font.glyphs["dotbelowcomb"]
    for name, uni, base_name in DOTBELOW_SPECS:
        if font.glyphs[name] is not None:
            continue
        base_glyph = font.glyphs[base_name]
        glyph = GSGlyph(name)
        glyph.unicode = uni
        glyph.category = "Letter"
        glyph.leftKerningGroup = base_glyph.leftKerningGroup
        glyph.rightKerningGroup = base_glyph.rightKerningGroup
        font.glyphs.append(glyph)

        for master in font.masters:
            base_layer = base_glyph.layers[master.id]
            mark_layer = mark_glyph.layers[master.id]
            dst_layer = ensure_layer(glyph, master.id)
            dst_layer.width = base_layer.width

            dst_layer.components.append(GSComponent(base_name))

            bx, by = base_bottom_pos(font, base_name, master)
            m_anchor = find_anchor(mark_layer, "_bottom")
            mx = m_anchor.position.x if m_anchor else 0.0
            my = m_anchor.position.y if m_anchor else 0.0

            mark_comp = GSComponent(
                "dotbelowcomb", offset=(round(bx - mx), round(by - my))
            )
            dst_layer.components.append(mark_comp)


def rename_font(font: GSFont):
    font.familyName = NEW_NAME
    for instance in font.instances:
        if instance.linkStyle and OLD_NAME in instance.linkStyle:
            instance.linkStyle = instance.linkStyle.replace(OLD_NAME, NEW_NAME)
        for prop in instance.properties:
            if prop.key == "familyNames":
                if prop._value:
                    prop._value = prop._value.replace(OLD_NAME, NEW_NAME)
                for lang, val in prop._localized_values.items():
                    if isinstance(val, str):
                        prop._localized_values[lang] = val.replace(OLD_NAME, NEW_NAME)


def add_hookabovecomb(font: GSFont):
    if font.glyphs["hookabovecomb"] is not None:
        return
    glyph = GSGlyph("hookabovecomb")
    glyph.unicode = "0309"
    glyph.category = "Mark"
    glyph.subCategory = "Nonspacing"
    font.glyphs.append(glyph)

    for master in font.masters:
        dst_layer = ensure_layer(glyph, master.id)
        dst_layer.width = 0

        opsz, wght = master.axes
        t_w = (wght - 20.0) / (171.0 - 20.0)
        p_w = t_w**1.15
        is_small = max(0.0, 1.0 - opsz / 100.0)

        stem_side = 20.0 + 72.0 * p_w
        stem_top = 19.0 + 65.0 * p_w
        neck = 18.0 + 60.0 * p_w

        bowl_w = 165.0 + 90.0 * t_w + 12.0 * is_small
        hook_h = 170.0 + 55.0 * t_w

        x_out_l = 0.0
        x_out_r = bowl_w
        x_in_l = x_out_l + stem_side * 0.96
        x_in_r = x_out_r - stem_side
        x_top_cx = (x_out_l + x_out_r) * 0.5
        x_in_cx = (x_in_l + x_in_r) * 0.5

        x_end = x_top_cx - 18.0 + 4.0 * is_small - 4.0 * t_w
        flat_in = 8.0 + 4.0 * t_w

        y_neck_bot = 555.0 + 30.0 * is_small
        y_neck_top = y_neck_bot + neck
        y_top = y_neck_bot + hook_h
        y_in_top = y_top - stem_top
        y_mid_r = y_neck_bot + hook_h * 0.50
        y_mid_l = y_neck_bot + hook_h * 0.52 - 6.0 * t_w

        nodes_spec = [
            ((x_end, y_neck_bot), "line", False),
            ((x_end + (x_out_r - x_end) * 0.58, y_neck_bot), "offcurve", False),
            ((x_out_r, y_neck_bot + (y_mid_r - y_neck_bot) * 0.30), "offcurve", False),
            ((x_out_r, y_mid_r), "curve", True),
            ((x_out_r, y_mid_r + (y_top - y_mid_r) * 0.61), "offcurve", False),
            ((x_top_cx + (x_out_r - x_top_cx) * 0.59, y_top), "offcurve", False),
            ((x_top_cx, y_top), "curve", True),
            ((x_out_l + (x_top_cx - x_out_l) * 0.49, y_top), "offcurve", False),
            ((x_out_l, y_mid_l + (y_top - y_mid_l) * 0.60), "offcurve", False),
            ((x_out_l, y_mid_l), "curve", False),
            ((x_in_l, y_mid_l), "line", False),
            ((x_in_l, y_mid_l + (y_in_top - y_mid_l) * 0.60), "offcurve", False),
            ((x_in_cx - (x_in_cx - x_in_l) * 0.51, y_in_top), "offcurve", False),
            ((x_in_cx, y_in_top), "curve", True),
            ((x_in_cx + (x_in_r - x_in_cx) * 0.60, y_in_top), "offcurve", False),
            ((x_in_r, y_mid_r + (y_in_top - y_mid_r) * 0.62), "offcurve", False),
            ((x_in_r, y_mid_r), "curve", True),
            ((x_in_r, y_neck_top + (y_mid_r - y_neck_top) * 0.30), "offcurve", False),
            (
                ((x_end + flat_in) + (x_in_r - (x_end + flat_in)) * 0.52, y_neck_top),
                "offcurve",
                False,
            ),
            ((x_end + flat_in, y_neck_top), "curve", True),
            ((x_end, y_neck_top), "line", False),
        ]

        slant = (
            math.tan(math.radians(master.italicAngle)) if master.italicAngle else 0.0
        )
        path = GSPath()
        path.closed = True
        for (x, y), ntype, smooth in nodes_spec:
            path.nodes.append(
                GSNode(
                    (round(x + slant * y), round(y)),
                    type=ntype,
                    smooth=smooth,
                )
            )
        dst_layer.paths.append(path)

        anchor_y = 496.0 + 30.0 * is_small
        dst_layer.anchors.append(
            GSAnchor("_top", Point(round(x_top_cx + slant * anchor_y), round(anchor_y)))
        )


def process(font: GSFont):
    rename_font(font)
    add_dotbelowcomb(font)
    add_dotbelow_composites(font)
    add_hookabovecomb(font)


def main():
    parser = argparse.ArgumentParser(description="Process upstream .glyphs to sources.")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Serve processed glyphs on the web grid preview after processing.",
    )
    parser.add_argument(
        "--italic",
        action="store_true",
        help="With --live, preview the Italic font instead of Roman.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8056,
        help="HTTP server port for --live (default: 8056)",
    )
    args = parser.parse_args()

    SOURCES.mkdir(exist_ok=True)
    processed_fonts = {}
    for src in sorted(UPSTREAM.glob("*.glyphs")):
        font = GSFont(str(src))
        process(font)
        dst = SOURCES / src.name.replace(
            OLD_NAME.replace(" ", ""), NEW_NAME.replace(" ", "")
        )
        font.save(str(dst))
        print(f"{src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")
        processed_fonts[src.name] = font

    if args.live:
        target_name = "DMSans-Italic.glyphs" if args.italic else "DMSans.glyphs"
        live_font = processed_fonts.get(target_name) or next(
            iter(processed_fonts.values())
        )
        serve_data(font_to_json(live_font), port=args.port)


if __name__ == "__main__":
    main()
