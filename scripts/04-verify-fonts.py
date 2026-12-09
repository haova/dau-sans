import argparse
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REF = Path("/tmp/dm-fonts/Sans/fonts/variable")
PAIRS = [
    ("DMSans[opsz,wght].ttf", "DauSans[opsz,wght].ttf"),
    ("DMSans-Italic[opsz,wght].ttf", "DauSans-Italic[opsz,wght].ttf"),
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
    has_opsz = any("opsz" in v.axes for v in tuples)
    has_wght = any("wght" in v.axes for v in tuples)
    return has_opsz and has_wght


def verify_pair(ref_path: Path, built_path: Path):
    errors = []
    if not ref_path.exists():
        return [f"Missing reference font: {ref_path}"], None, None
    if not built_path.exists():
        return [f"Missing built font: {built_path}"], None, None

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

    return errors, vn_missing, vn_static


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", type=Path, default=DEFAULT_REF)
    args = parser.parse_args()

    built_dir = ROOT / "fonts" / "variable"
    all_errors = []
    for ref_name, built_name in PAIRS:
        built_path = built_dir / built_name
        errs, vn_missing, vn_static = verify_pair(args.ref / ref_name, built_path)
        if errs:
            all_errors.extend(f"[{built_name}] {e}" for e in errs)
        else:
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

    if all_errors:
        for e in all_errors[:20]:
            print(f"ERROR: {e}", file=sys.stderr)
        if len(all_errors) > 20:
            print(f"... and {len(all_errors) - 20} more", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
