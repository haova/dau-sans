import argparse
import re
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REF = ROOT / "upstream"
PAIRS = [
    ("DMSans[opsz,wght].ttf", "DauSans[opsz,wght].ttf", "ROMAN"),
    ("DMSans-Italic[opsz,wght].ttf", "DauSans-Italic[opsz,wght].ttf", "ITALIC"),
]
VN_CHARS = (
    "ÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝàáâãèéêìíòóôõùúý"
    "ĂăĐđĨĩŨũƠơƯư"
    "ẠạẢảẤấẦầẨẩẪẫẬậẮắẰằẲẳẴẵẶặ"
    "ẸẹẺẻẼẽẾếỀềỂểỄễỆệ"
    "ỈỉỊị"
    "ỌọỎỏỐốỒồỔổỖỗỘộỚớỜờỞởỠỡỢợ"
    "ỤụỦủỨứỪừỬửỮữỰự"
    "ỲỳỴỵỶỷỸỹ"
)


def glyph_box(glyph):
    return (
        glyph.numberOfContours,
        getattr(glyph, "xMin", None),
        getattr(glyph, "yMin", None),
        getattr(glyph, "xMax", None),
        getattr(glyph, "yMax", None),
    )


def has_axes(gvar, glyph_name):
    tuples = gvar.variations.get(glyph_name, [])
    return any("opsz" in v.axes for v in tuples) and any(
        "wght" in v.axes for v in tuples
    )


def format_unicode_range(codepoints):
    cps = sorted(codepoints)
    if not cps:
        return ""
    ranges = []
    start = end = cps[0]
    for cp in cps[1:]:
        if cp == end + 1:
            end = cp
        else:
            ranges.append(f"U+{start:X}" if start == end else f"U+{start:X}-{end:X}")
            start = end = cp
    ranges.append(f"U+{start:X}" if start == end else f"U+{start:X}-{end:X}")
    return ", ".join(ranges)


def update_preview_ranges(ranges_by_tag: dict):
    preview_path = ROOT / "scripts" / "50-preview.html"
    if not preview_path.exists():
        return
    html = preview_path.read_text(encoding="utf-8")
    for tag, urange in ranges_by_tag.items():
        pattern = rf"(/\* AUTOGEN:{tag}:START \*/).*?(/\* AUTOGEN:{tag}:END \*/)"
        html = re.sub(pattern, rf"\g<1>{urange}\g<2>", html, flags=re.S)
    preview_path.write_text(html, encoding="utf-8")


def write_dau_sans_css(ranges_by_tag: dict):
    css_path = ROOT / "fonts" / "dau-sans.css"
    faces = [
        ("ROMAN", "normal", "webfonts/DauSans[opsz,wght].woff2"),
        ("ITALIC", "italic", "webfonts/DauSans-Italic[opsz,wght].woff2"),
    ]
    blocks = []
    for tag, style, url in faces:
        urange = ranges_by_tag.get(tag, "")
        range_line = f"  unicode-range: {urange};\n" if urange else ""
        blocks.append(
            f"@font-face {{\n"
            f'  font-family: "Dau Sans";\n'
            f'  src: url("{url}") format("woff2");\n'
            f"  font-weight: 100 1000;\n"
            f"  font-style: {style};\n"
            f"  font-display: swap;\n"
            f"{range_line}"
            f"}}"
        )
    css_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def verify_pair(ref_path: Path, built_path: Path):
    errors = []
    if not ref_path.exists():
        return [f"Missing reference font: {ref_path}"], None, None, None
    if not built_path.exists():
        return [f"Missing built font: {built_path}"], None, None, None

    ref = TTFont(str(ref_path))
    built = TTFont(str(built_path))

    checks = [
        ("head.unitsPerEm", ref["head"].unitsPerEm, built["head"].unitsPerEm),
        (
            "OS/2 typo metrics",
            (
                ref["OS/2"].sTypoAscender,
                ref["OS/2"].sTypoDescender,
                ref["OS/2"].sTypoLineGap,
            ),
            (
                built["OS/2"].sTypoAscender,
                built["OS/2"].sTypoDescender,
                built["OS/2"].sTypoLineGap,
            ),
        ),
        (
            "OS/2 win metrics",
            (ref["OS/2"].usWinAscent, ref["OS/2"].usWinDescent),
            (built["OS/2"].usWinAscent, built["OS/2"].usWinDescent),
        ),
        (
            "hhea metrics",
            (ref["hhea"].ascent, ref["hhea"].descent, ref["hhea"].lineGap),
            (built["hhea"].ascent, built["hhea"].descent, built["hhea"].lineGap),
        ),
        (
            "fvar axes",
            [
                (a.axisTag, a.minValue, a.defaultValue, a.maxValue)
                for a in ref["fvar"].axes
            ],
            [
                (a.axisTag, a.minValue, a.defaultValue, a.maxValue)
                for a in built["fvar"].axes
            ],
        ),
    ]
    for label, expected, actual in checks:
        if expected != actual:
            errors.append(f"{label} mismatch: {actual} != {expected}")

    ref_cmap = ref.getBestCmap()
    built_cmap = built.getBestCmap()
    missing = sorted(set(ref_cmap) - set(built_cmap))
    if missing:
        errors.append(f"Missing {len(missing)} codepoints: {missing[:10]}")

    for cp in sorted(set(ref_cmap) & set(built_cmap)):
        rn, bn = ref_cmap[cp], built_cmap[cp]
        if ref["hmtx"][rn] != built["hmtx"][bn]:
            errors.append(f"hmtx mismatch U+{cp:04X} ({rn})")
        if glyph_box(ref["glyf"][rn]) != glyph_box(built["glyf"][bn]):
            errors.append(f"glyf mismatch U+{cp:04X} ({rn})")

    gvar = built["gvar"]
    vn_missing = []
    vn_static = []
    for ch in VN_CHARS:
        cp = ord(ch)
        if cp not in built_cmap:
            vn_missing.append(ch)
        elif not has_axes(gvar, built_cmap[cp]):
            vn_static.append(ch)

    return errors, vn_missing, vn_static, built_cmap


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", type=Path, default=DEFAULT_REF)
    args = parser.parse_args()

    built_dir = ROOT / "fonts" / "variable"
    all_errors = []
    ranges_by_tag = {}
    for ref_name, built_name, tag in PAIRS:
        built_path = built_dir / built_name
        errs, vn_missing, vn_static, built_cmap = verify_pair(
            args.ref / ref_name, built_path
        )
        if errs:
            all_errors.extend(f"[{built_name}] {e}" for e in errs)
        else:
            ranges_by_tag[tag] = format_unicode_range(built_cmap.keys())
            total = len(VN_CHARS)
            covered = total - len(vn_missing)
            varied = covered - len(vn_static)
            pct = covered * 100 / total
            print(
                f"OK: {built_path.relative_to(ROOT)} | VN: {covered}/{total} ({pct:.1f}%) | opsz+wght: {varied}/{covered}"
            )
            if vn_missing:
                print(f"    Missing: {''.join(vn_missing)}")
            if vn_static:
                print(f"    No opsz/wght in gvar: {''.join(vn_static)}")

    if ranges_by_tag:
        update_preview_ranges(ranges_by_tag)
        write_dau_sans_css(ranges_by_tag)

    if all_errors:
        for e in all_errors[:20]:
            print(f"ERROR: {e}", file=sys.stderr)
        if len(all_errors) > 20:
            print(f"... and {len(all_errors) - 20} more", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
