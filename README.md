# Dau Sans

Vietnamese localization of [DM Sans](https://github.com/googlefonts/dm-fonts), supporting all **134/134** Vietnamese characters across Roman and Italic styles with `opsz` (9pt–40pt) and `wght` (100–1000) variable axes.

## Quick Start

Primary CDN:

```html
<link rel="stylesheet" href="https://cdn.haova.me/haova/dau-sans/v1.0.0/fonts/dau-sans.css" />
```

jsDelivr:

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/haova/dau-sans@v1.0.0/fonts/dau-sans.css" />
```

```css
body {
  font-family: "Dau Sans", sans-serif;
}
```

## Overview

- `VERSION` — Release version synced into font metadata.
- `upstream/` — Original DM Sans sources and reference variable fonts.
- `sources/` — Processed Dau Sans `.glyphs` sources.
- `fonts/` — Built variable, static (`ttf/`, `otf/`), and webfont (`.woff2`) outputs.
- `scripts/` — Processing, preview, build, and verification pipeline (`00-format.sh` through `99-all.sh`).

## Build

```bash
python -m venv venv
venv/bin/pip install -r requirements.txt
./scripts/99-all.sh
```

## License

Licensed under the **SIL Open Font License 1.1** ([`OFL.txt`](OFL.txt)).
