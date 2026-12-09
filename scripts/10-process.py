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
VERSION_FILE = ROOT / "VERSION"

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
    ("Ohorndotbelow", "1EE2", "Ohorn"),
    ("ohorndotbelow", "1EE3", "ohorn"),
    ("Uhorndotbelow", "1EF0", "Uhorn"),
    ("uhorndotbelow", "1EF1", "uhorn"),
]

HOOKABOVE_SPECS = [
    ("Ahookabove", "1EA2", "A", "hookabovecomb"),
    ("ahookabove", "1EA3", "a", "hookabovecomb"),
    ("Abrevehookabove", "1EB2", "Abreve", "hookabovecomb"),
    ("abrevehookabove", "1EB3", "abreve", "hookabovecomb"),
    ("Acircumflexhookabove", "1EA8", "Acircumflex", "hookabovecomb"),
    ("acircumflexhookabove", "1EA9", "acircumflex", "hookabovecomb"),
    ("Ehookabove", "1EBA", "E", "hookabovecomb"),
    ("ehookabove", "1EBB", "e", "hookabovecomb"),
    ("Ecircumflexhookabove", "1EC2", "Ecircumflex", "hookabovecomb"),
    ("ecircumflexhookabove", "1EC3", "ecircumflex", "hookabovecomb"),
    ("Ihookabove", "1EC8", "I", "hookabovecomb"),
    ("ihookabove", "1EC9", "idotless", "hookabovecomb"),
    ("Ohookabove", "1ECE", "O", "hookabovecomb"),
    ("ohookabove", "1ECF", "o", "hookabovecomb"),
    ("Ocircumflexhookabove", "1ED4", "Ocircumflex", "hookabovecomb"),
    ("ocircumflexhookabove", "1ED5", "ocircumflex", "hookabovecomb"),
    ("Uhookabove", "1EE6", "U", "hookabovecomb"),
    ("uhookabove", "1EE7", "u", "hookabovecomb"),
    ("Yhookabove", "1EF6", "Y", "hookabovecomb"),
    ("yhookabove", "1EF7", "y", "hookabovecomb"),
]

CIRCUMFLEX_STACKED_SPECS = [
    ("Acircumflexacute", "1EA4", "Acircumflex", "acutecomb"),
    ("acircumflexacute", "1EA5", "acircumflex", "acutecomb"),
    ("Acircumflexgrave", "1EA6", "Acircumflex", "gravecomb"),
    ("acircumflexgrave", "1EA7", "acircumflex", "gravecomb"),
    ("Acircumflextilde", "1EAA", "Acircumflex", "tildecomb"),
    ("acircumflextilde", "1EAB", "acircumflex", "tildecomb"),
    ("Ecircumflexacute", "1EBE", "Ecircumflex", "acutecomb"),
    ("ecircumflexacute", "1EBF", "ecircumflex", "acutecomb"),
    ("Ecircumflexgrave", "1EC0", "Ecircumflex", "gravecomb"),
    ("ecircumflexgrave", "1EC1", "ecircumflex", "gravecomb"),
    ("Ecircumflextilde", "1EC4", "Ecircumflex", "tildecomb"),
    ("ecircumflextilde", "1EC5", "ecircumflex", "tildecomb"),
    ("Ocircumflexacute", "1ED0", "Ocircumflex", "acutecomb"),
    ("ocircumflexacute", "1ED1", "ocircumflex", "acutecomb"),
    ("Ocircumflexgrave", "1ED2", "Ocircumflex", "gravecomb"),
    ("ocircumflexgrave", "1ED3", "ocircumflex", "gravecomb"),
    ("Ocircumflextilde", "1ED6", "Ocircumflex", "tildecomb"),
    ("ocircumflextilde", "1ED7", "ocircumflex", "tildecomb"),
]

BREVE_STACKED_SPECS = [
    ("Abreveacute", "1EAE", "Abreve", "acutecomb"),
    ("abreveacute", "1EAF", "abreve", "acutecomb"),
    ("Abrevegrave", "1EB0", "Abreve", "gravecomb"),
    ("abrevegrave", "1EB1", "abreve", "gravecomb"),
    ("Abrevetilde", "1EB4", "Abreve", "tildecomb"),
    ("abrevetilde", "1EB5", "abreve", "tildecomb"),
]

HORN_SPECS = [
    ("Ohorn", "01A0", "O"),
    ("ohorn", "01A1", "o"),
    ("Uhorn", "01AF", "U"),
    ("uhorn", "01B0", "u"),
]

HORN_TOP_SPECS = [
    ("Ohornacute", "1EDA", "Ohorn", "acutecomb"),
    ("ohornacute", "1EDB", "ohorn", "acutecomb"),
    ("Ohorngrave", "1EDC", "Ohorn", "gravecomb"),
    ("ohorngrave", "1EDD", "ohorn", "gravecomb"),
    ("Ohornhookabove", "1EDE", "Ohorn", "hookabovecomb"),
    ("ohornhookabove", "1EDF", "ohorn", "hookabovecomb"),
    ("Ohorntilde", "1EE0", "Ohorn", "tildecomb"),
    ("ohorntilde", "1EE1", "ohorn", "tildecomb"),
    ("Uhornacute", "1EE8", "Uhorn", "acutecomb"),
    ("uhornacute", "1EE9", "uhorn", "acutecomb"),
    ("Uhorngrave", "1EEA", "Uhorn", "gravecomb"),
    ("uhorngrave", "1EEB", "uhorn", "gravecomb"),
    ("Uhornhookabove", "1EEC", "Uhorn", "hookabovecomb"),
    ("uhornhookabove", "1EED", "uhorn", "hookabovecomb"),
    ("Uhorntilde", "1EEE", "Uhorn", "tildecomb"),
    ("uhorntilde", "1EEF", "uhorn", "tildecomb"),
]

TOP_MARK_SPECS = (
    HOOKABOVE_SPECS + CIRCUMFLEX_STACKED_SPECS + BREVE_STACKED_SPECS + HORN_TOP_SPECS
)

# (underlying_mark_group, tone_mark_name) -> (x_ratio_on_mark_width, vertical_gap)
STACKED_MARK_RULES = {
    ("circumflex", "tildecomb"): (0.50, 44.0),
    ("circumflex", "acutecomb"): (1.25, -25.0),
    ("circumflex", "gravecomb"): (0.75, -25.0),
    ("circumflex", "hookabovecomb"): (1.00, -25.0),
    ("breve", "tildecomb"): (0.50, 44.0),
    ("breve", "acutecomb"): (0.75, 0.0),
    ("breve", "gravecomb"): (0.25, 0.0),
    ("breve", "hookabovecomb"): (0.50, 0.0),
}

BASE_FALLBACK = {
    "Abreve": "A",
    "abreve": "a",
    "Acircumflex": "A",
    "acircumflex": "a",
    "Ecircumflex": "E",
    "ecircumflex": "e",
    "Ocircumflex": "O",
    "ocircumflex": "o",
    "Ohorn": "O",
    "ohorn": "o",
    "Uhorn": "U",
    "uhorn": "u",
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


def component_bounds(font: GSFont, comp: GSComponent, master_id: str, ox=0.0, oy=0.0):
    """Return transformed bounding box (xmin, ymin, xmax, ymax) of a component."""
    layer = font.glyphs[comp.componentName].layers[master_id]
    cx, cy = ox + comp.position.x, oy + comp.position.y
    if layer.paths:
        xmin, ymin, xmax, ymax = layer_bounds(layer)
        return xmin + cx, ymin + cy, xmax + cx, ymax + cy
    if layer.components:
        boxes = [
            component_bounds(font, sub, master_id, cx, cy) for sub in layer.components
        ]
        return (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
    return cx, cy, cx, cy


def base_top_pos(
    font: GSFont, base_name: str, master, mark_name: str = "hookabovecomb"
):
    """Return (x, y) attachment point for top-stacked marks on `base_name`."""
    base_layer = font.glyphs[base_name].layers[master.id]
    top = find_anchor(base_layer, "top")
    if top is not None:
        return top.position.x, top.position.y

    # Stacked bases (e.g. Acircumflex, abreve) carry their mark as the last component.
    # For horn bases (Ohorn, uhorn), tone marks still attach to the base letter's `top`.
    if len(base_layer.components) >= 2:
        mark_comp = base_layer.components[-1]
        comp_name = mark_comp.componentName
        if comp_name == "horncomb" and base_name in BASE_FALLBACK:
            fb_layer = font.glyphs[BASE_FALLBACK[base_name]].layers[master.id]
            fb_top = find_anchor(fb_layer, "top")
            if fb_top is not None:
                return fb_top.position.x, fb_top.position.y

        xmin, ymin, xmax, ymax = component_bounds(font, mark_comp, master.id)
        mcy = (ymin + ymax) / 2

        mark_group = (
            "circumflex"
            if comp_name.startswith("circumflexcomb")
            else "breve"
            if comp_name.startswith("brevecomb")
            else None
        )
        x_ratio, gap = STACKED_MARK_RULES.get((mark_group, mark_name), (0.50, 44.0))

        tone_layer = font.glyphs[mark_name].layers[master.id]
        _, tone_ymin, _, _ = layer_bounds(tone_layer)
        tone_anchor = find_anchor(tone_layer, "_top")
        my = tone_anchor.position.y if tone_anchor else 526.0

        # Position the tone mark relative to the underlying mark along the italic axis.
        ty_attach = my + (ymax + gap - tone_ymin)
        tx_base = xmin + (xmax - xmin) * x_ratio
        slant = (
            math.tan(math.radians(master.italicAngle)) if master.italicAngle else 0.0
        )
        return tx_base + slant * (ty_attach - mcy), ty_attach

    xmin, _, xmax, ymax = layer_bounds(base_layer)
    return (xmin + xmax) / 2, ymax


def _add_mark_composites(font: GSFont, specs, mark_anchor_name: str, base_pos_fn):
    """Create composite glyphs by attaching each spec's mark to its base."""
    for spec in specs:
        name, uni, base_name, mark_name = spec
        if font.glyphs[name] is not None:
            continue
        base_glyph = font.glyphs[base_name]
        mark_glyph = font.glyphs[mark_name]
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

            bx, by = base_pos_fn(font, base_name, master, mark_name)
            m_anchor = find_anchor(mark_layer, mark_anchor_name)
            mx = m_anchor.position.x if m_anchor else 0.0
            my = m_anchor.position.y if m_anchor else 0.0

            mark_comp = GSComponent(mark_name, offset=(round(bx - mx), round(by - my)))
            dst_layer.components.append(mark_comp)


def add_dotbelow_composites(font: GSFont):
    specs = [(name, uni, base, "dotbelowcomb") for name, uni, base in DOTBELOW_SPECS]
    _add_mark_composites(
        font, specs, "_bottom", lambda f, b, m, _mark: base_bottom_pos(f, b, m)
    )


def add_top_mark_composites(font: GSFont):
    _add_mark_composites(font, TOP_MARK_SPECS, "_top", base_top_pos)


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


def _trim_cubic_start_by_slope(n0, n1, n2, n3, ref_node, slope_dx_dy: float):
    """Trim cubic Bezier (n0..n3) via De Casteljau so (ref_node -> n0) matches slope.

    Updates n0, n1, n2 in place so the remaining curve to n3 is unchanged.
    """
    p0 = (n0.position.x, n0.position.y)
    p1 = (n1.position.x, n1.position.y)
    p2 = (n2.position.x, n2.position.y)
    p3 = (n3.position.x, n3.position.y)
    rx, ry = ref_node.position.x, ref_node.position.y

    lo, hi = 0.0, 1.0
    for _ in range(40):
        t = (lo + hi) / 2
        u = 1.0 - t
        bx = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        by = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        if bx < rx + slope_dx_dy * (ry - by):
            lo = t
        else:
            hi = t

    u = 1.0 - t
    q01 = (u * p0[0] + t * p1[0], u * p0[1] + t * p1[1])
    q12 = (u * p1[0] + t * p2[0], u * p1[1] + t * p2[1])
    q23 = (u * p2[0] + t * p3[0], u * p2[1] + t * p3[1])
    r01 = (u * q01[0] + t * q12[0], u * q01[1] + t * q12[1])
    r12 = (u * q12[0] + t * q23[0], u * q12[1] + t * q23[1])
    s0 = (u * r01[0] + t * r12[0], u * r01[1] + t * r12[1])

    n0.position.x, n0.position.y = round(s0[0]), round(s0[1])
    n1.position.x, n1.position.y = round(r12[0]), round(r12[1])
    n2.position.x, n2.position.y = round(q23[0]), round(q23[1])


def add_hookabovecomb(font: GSFont):
    """Build hookabovecomb by rotating ogonekcomb 180 degrees per master."""
    if font.glyphs["hookabovecomb"] is not None:
        return
    ogonek_glyph = font.glyphs["ogonekcomb"]
    accent_glyph = font.glyphs["dotaccentcomb"]
    glyph = GSGlyph("hookabovecomb")
    glyph.unicode = "0309"
    glyph.category = "Mark"
    glyph.subCategory = "Nonspacing"
    font.glyphs.append(glyph)

    for master in font.masters:
        ogonek_layer = ogonek_glyph.layers[master.id]
        accent_layer = accent_glyph.layers[master.id]
        dst_layer = ensure_layer(glyph, master.id)
        dst_layer.width = 0

        # 1. Clone ogonekcomb paths, rotate 180 degrees, remove tail nodes 13 & 14,
        #    and align nodes 2, 3, 12, 13 onto the single line passing through 2 -> 13.
        rot_paths = []
        for path in ogonek_layer.paths:
            cloned = path.clone()
            for node in cloned.nodes:
                node.position.x = -node.position.x
                node.position.y = -node.position.y
            cloned.nodes[12].smooth = False
            cloned.nodes[15].smooth = False
            del cloned.nodes[14]
            del cloned.nodes[13]
            n2, n12, n13 = cloned.nodes[2], cloned.nodes[12], cloned.nodes[13]
            line_slope = (n13.position.x - n2.position.x) / (
                n2.position.y - n13.position.y
            )
            _trim_cubic_start_by_slope(
                cloned.nodes[3],
                cloned.nodes[4],
                cloned.nodes[5],
                cloned.nodes[6],
                n2,
                line_slope,
            )
            n12.position.x = round(
                n2.position.x + line_slope * (n2.position.y - n12.position.y)
            )
            rot_paths.append(cloned)

        # 2. Measure bounds of the rotated contour.
        rxmin, rymin, rxmax, rymax = points_bounds(
            [n for p in rot_paths for n in p.nodes]
        )
        rcx, rcy = (rxmin + rxmax) / 2, (rymin + rymax) / 2
        w = rxmax - rxmin

        # 3. Anchor vertical reference `ty` from dotaccentcomb's `_top` anchor.
        top_anchor = find_anchor(accent_layer, "_top")
        ty = top_anchor.position.y if top_anchor else 526.0

        # 4. Place the lowest point at `ty + 59` and align center on the italic axis.
        dy = round((ty + 59.0) - rymin)
        new_cy = rcy + dy
        slant = (
            math.tan(math.radians(master.italicAngle)) if master.italicAngle else 0.0
        )
        dx = round((w / 2 + slant * new_cy) - rcx)

        # 5. Translate by `(dx, dy)` and project center down to `ty` for `_top`.
        for cloned in rot_paths:
            for node in cloned.nodes:
                node.position.x += dx
                node.position.y += dy
            dst_layer.paths.append(cloned)

        anchor_x = round((rcx + dx) - slant * (new_cy - ty))
        dst_layer.anchors.append(GSAnchor("_top", Point(anchor_x, round(ty))))


def add_horncomb(font: GSFont):
    """Build horncomb by rotating ogonekcomb 180 degrees per master."""
    if font.glyphs["horncomb"] is not None:
        return
    ogonek_glyph = font.glyphs["ogonekcomb"]
    accent_glyph = font.glyphs["dotaccentcomb"]
    glyph = GSGlyph("horncomb")
    glyph.unicode = "031B"
    glyph.category = "Mark"
    glyph.subCategory = "Nonspacing"
    font.glyphs.append(glyph)

    for master in font.masters:
        ogonek_layer = ogonek_glyph.layers[master.id]
        accent_layer = accent_glyph.layers[master.id]
        dst_layer = ensure_layer(glyph, master.id)
        dst_layer.width = 0

        rot_paths = []
        stem_node = None
        for path in ogonek_layer.paths:
            cloned = path.clone()
            for node in cloned.nodes:
                node.position.x = -node.position.x
                node.position.y = -node.position.y
            if len(cloned.nodes) > 13:
                stem_node = cloned.nodes[13]
            if len(cloned.nodes) > 21:
                cloned.nodes[6].type = "line"
                cloned.nodes[6].smooth = False
                cloned.nodes[21].smooth = False
                for _ in range(6):
                    del cloned.nodes[0]
            rot_paths.append(cloned)

        rxmin, rymin, _, _ = points_bounds([n for p in rot_paths for n in p.nodes])
        top_anchor = find_anchor(accent_layer, "_top")
        ty = top_anchor.position.y if top_anchor else 526.0
        dx = round(-rxmin)
        dy = round(ty - rymin)

        for cloned in rot_paths:
            for node in cloned.nodes:
                node.position.x += dx
                node.position.y += dy
            dst_layer.paths.append(cloned)

        if stem_node is not None:
            hx = round(stem_node.position.x)
            hy = round(stem_node.position.y)
        else:
            hx, hy = 0, round(ty)
        dst_layer.anchors.append(GSAnchor("_horn", Point(hx, hy)))


def add_horn_composites(font: GSFont):
    """Create Ohorn, ohorn, Uhorn, uhorn by attaching horncomb to top-right."""
    horn_glyph = font.glyphs["horncomb"]
    for name, uni, base_name in HORN_SPECS:
        if font.glyphs[name] is not None:
            continue
        base_glyph = font.glyphs[base_name]
        glyph = GSGlyph(name)
        glyph.unicode = uni
        glyph.category = "Letter"
        glyph.leftKerningGroup = base_glyph.leftKerningGroup
        font.glyphs.append(glyph)

        is_o = base_name in ("O", "o")
        for master in font.masters:
            base_layer = base_glyph.layers[master.id]
            horn_layer = horn_glyph.layers[master.id]
            dst_layer = ensure_layer(glyph, master.id)

            bxmin, bymin, bxmax, bymax = layer_bounds(base_layer)
            hxmin, hymin, hxmax, hymax = layer_bounds(horn_layer)
            horn_anch = find_anchor(horn_layer, "_horn")
            hx = horn_anch.position.x if horn_anch else hxmin
            hy = horn_anch.position.y if horn_anch else hymin

            # Attach horn stem to O/o (x=mid(node2,node5), y=node5) or U/u (node4 / node7).
            nodes = base_layer.paths[0].nodes
            if is_o:
                n2, n5 = nodes[2].position, nodes[5].position
                attach_x = (n2.x + n5.x) / 2
                attach_y = n5.y - (45.0 if base_name == "O" else 35.0)
            else:
                u_node = nodes[4 if base_name == "U" else 7].position
                attach_x, attach_y = u_node.x, u_node.y
            ox = round(attach_x - hx)
            oy = round(attach_y - hy)

            dst_layer.components.append(GSComponent(base_name))
            dst_layer.components.append(GSComponent("horncomb", offset=(ox, oy)))

            base_rsb = base_layer.width - bxmax
            new_xmax = max(bxmax, hxmax + ox)
            dst_layer.width = round(new_xmax + base_rsb)


def set_version(font: GSFont):
    """Sync font versionMajor/versionMinor from the root VERSION file."""
    if not VERSION_FILE.exists():
        return
    raw = VERSION_FILE.read_text(encoding="utf-8").strip().lstrip("v")
    parts = [int(p) for p in raw.split(".") if p.isdigit()]
    if not parts:
        return
    major = parts[0]
    minor = parts[1] if len(parts) > 1 else 0
    patch = parts[2] if len(parts) > 2 else 0
    font.versionMajor = major
    font.versionMinor = minor * 100 + patch


def process(font: GSFont):
    rename_font(font)
    set_version(font)
    add_dotbelowcomb(font)
    add_horncomb(font)
    add_horn_composites(font)
    add_dotbelow_composites(font)
    add_hookabovecomb(font)
    add_top_mark_composites(font)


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
