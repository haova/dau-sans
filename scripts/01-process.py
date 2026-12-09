import math
from pathlib import Path

from glyphsLib import GSAnchor, GSComponent, GSFont, GSGlyph, GSLayer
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


def layer_bounds(layer: GSLayer):
    xs = [n.position.x for p in layer.paths for n in p.nodes]
    ys = [n.position.y for p in layer.paths for n in p.nodes]
    if not xs:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs), max(ys)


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


def dot_scale_for_master(master_name: str):
    if "Thin" in master_name:
        return 0.60
    if "Light" in master_name:
        return 0.91
    return 1.0


def add_dotbelowcomb(font: GSFont):
    if font.glyphs["dotbelowcomb"] is not None:
        return
    src_glyph = font.glyphs["dotaccentcomb"]
    glyph = GSGlyph("dotbelowcomb")
    glyph.unicode = "0323"
    glyph.category = "Mark"
    glyph.subCategory = "Nonspacing"
    font.glyphs.append(glyph)

    for master in font.masters:
        src_layer = src_glyph.layers[master.id]
        dst_layer = ensure_layer(glyph, master.id)
        dst_layer.width = 0

        xmin, ymin, xmax, ymax = layer_bounds(src_layer)
        cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
        scale = dot_scale_for_master(master.name)

        top_anchor = find_anchor(src_layer, "_top")
        tx = top_anchor.position.x if top_anchor else cx
        ty = top_anchor.position.y if top_anchor else ymin - 60

        gap = max(ymin - ty, 50.0)
        scaled_ymax = cy + (ymax - cy) * scale
        dy = -gap - scaled_ymax
        dx = (
            math.tan(math.radians(master.italicAngle)) * dy
            if master.italicAngle
            else 0.0
        )

        for path in src_layer.paths:
            cloned = path.clone()
            for node in cloned.nodes:
                node.position.x = cx + (node.position.x - cx) * scale + dx
                node.position.y = cy + (node.position.y - cy) * scale + dy
            dst_layer.paths.append(cloned)

        anchor_x = tx + dx
        dst_layer.anchors.append(GSAnchor("_bottom", Point(round(anchor_x), 0)))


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


def process(font: GSFont):
    rename_font(font)
    add_dotbelowcomb(font)
    add_dotbelow_composites(font)


def main():
    SOURCES.mkdir(exist_ok=True)
    for src in sorted(UPSTREAM.glob("*.glyphs")):
        font = GSFont(str(src))
        process(font)
        dst = SOURCES / src.name.replace(
            OLD_NAME.replace(" ", ""), NEW_NAME.replace(" ", "")
        )
        font.save(str(dst))
        print(f"{src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
