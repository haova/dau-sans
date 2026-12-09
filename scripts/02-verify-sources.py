import sys
from pathlib import Path

from glyphsLib import GSFont

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
SOURCES = ROOT / "sources"
OLD_NAME = "DM Sans"
NEW_NAME = "Dau Sans"


def snapshot_layer(layer):
    anchors = [(a.name, (a.position.x, a.position.y)) for a in layer.anchors]
    paths = [
        (p.closed, [(n.position.x, n.position.y, n.type) for n in p.nodes])
        for p in layer.paths
    ]
    components = [(c.componentName, tuple(c.transform)) for c in layer.components]
    return layer.width, anchors, paths, components


def verify_pair(src_path: Path, dst_path: Path):
    errors = []
    if not dst_path.exists():
        return [f"Missing output file: {dst_path.relative_to(ROOT)}"]

    orig = GSFont(str(src_path))
    curr = GSFont(str(dst_path))

    if curr.familyName != NEW_NAME:
        errors.append(f"familyName is {curr.familyName!r}, expected {NEW_NAME!r}")

    if [(a.name, a.axisTag) for a in orig.axes] != [
        (a.name, a.axisTag) for a in curr.axes
    ]:
        errors.append("Axes mismatch")

    orig_masters = [(m.id, m.name) for m in orig.masters]
    curr_masters = [(m.id, m.name) for m in curr.masters]
    if orig_masters != curr_masters:
        errors.append("Masters mismatch")

    master_ids = [m.id for m in orig.masters]
    for g in orig.glyphs:
        cg = curr.glyphs[g.name]
        if cg is None:
            errors.append(f"Missing glyph: {g.name}")
            continue
        for mid in master_ids:
            ol = g.layers[mid]
            cl = cg.layers[mid]
            if snapshot_layer(ol) != snapshot_layer(cl):
                errors.append(f"Layer mismatch: {g.name} ({mid})")

    if orig.kerning != curr.kerning:
        errors.append("Kerning mismatch")

    return errors


def main():
    all_errors = []
    for src in sorted(UPSTREAM.glob("*.glyphs")):
        dst = SOURCES / src.name.replace(
            OLD_NAME.replace(" ", ""), NEW_NAME.replace(" ", "")
        )
        errs = verify_pair(src, dst)
        if errs:
            all_errors.extend(f"[{dst.name}] {e}" for e in errs)
        else:
            print(f"OK: {dst.relative_to(ROOT)}")

    if all_errors:
        for e in all_errors[:20]:
            print(f"ERROR: {e}", file=sys.stderr)
        if len(all_errors) > 20:
            print(f"... and {len(all_errors) - 20} more", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
