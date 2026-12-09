from pathlib import Path

from glyphsLib import GSFont

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
SOURCES = ROOT / "sources"
OLD_NAME = "DM Sans"
NEW_NAME = "Dau Sans"


def process(font: GSFont):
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
