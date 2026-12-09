import argparse
from pathlib import Path

from editor_lib import load_font_json, serve_data

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FONT = ROOT / "upstream" / "DMSans.glyphs"


def main():
    parser = argparse.ArgumentParser(
        description="Simple glyph grid preview server from a .glyphs file."
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=DEFAULT_FONT,
        help="Path to .glyphs file (default: upstream/DMSans.glyphs)",
    )
    parser.add_argument(
        "--port", type=int, default=8056, help="HTTP server port (default: 8056)"
    )
    args = parser.parse_args()

    print(f"Loading {args.font} ...")
    data = load_font_json(args.font.resolve())
    serve_data(data, port=args.port)


if __name__ == "__main__":
    main()
