import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from glyphsLib import GSFont, GSLayer


def apply_affine(x: float, y: float, mat: tuple[float, ...]) -> tuple[float, float]:
    """Apply a 6-element affine transform (a, b, c, d, tx, ty) to (x, y)."""
    a, b, c, d, tx, ty = mat
    return a * x + c * y + tx, b * x + d * y + ty


def compose_affine(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, ...]:
    """Compose two 6-element affine transforms: m1(m2(p))."""
    a1, b1, c1, d1, tx1, ty1 = m1
    a2, b2, c2, d2, tx2, ty2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * tx2 + c1 * ty2 + tx1,
        b1 * tx2 + d1 * ty2 + ty1,
    )


def extract_layer_data(
    font: GSFont,
    layer: GSLayer,
    master_id: str,
    mat=(1, 0, 0, 1, 0, 0),
    depth: int = 0,
) -> list[dict]:
    """Extract paths (including components) as serializable node lists."""
    paths = []
    for path in layer.paths:
        nodes = [
            [
                round(px, 2),
                round(py, 2),
                n.type,
                bool(n.smooth),
            ]
            for n in path.nodes
            for px, py in [apply_affine(n.position.x, n.position.y, mat)]
        ]
        paths.append({"closed": bool(path.closed), "nodes": nodes})

    if depth < 5:
        for comp in layer.components:
            comp_glyph = font.glyphs[comp.componentName]
            if comp_glyph is None:
                continue
            comp_layer = comp_glyph.layers[master_id]
            if comp_layer is None:
                continue
            sub_mat = compose_affine(mat, tuple(comp.transform))
            paths.extend(
                extract_layer_data(font, comp_layer, master_id, sub_mat, depth + 1)
            )
    return paths


def font_to_json(font: GSFont) -> dict:
    """Convert a GSFont instance into a JSON-serializable dict for the grid preview."""
    axes = [{"tag": ax.axisTag, "name": ax.name} for ax in font.axes]
    raw_mappings = font.customParameters["Axis Mappings"] or {}
    axis_mappings = {}
    for ax in font.axes:
        tag = ax.axisTag
        if tag in raw_mappings:
            axis_mappings[tag] = sorted(
                [{"u": float(k), "d": float(v)} for k, v in raw_mappings[tag].items()],
                key=lambda item: item["u"],
            )

    masters = [
        {
            "id": m.id,
            "name": m.name,
            "axes": [float(a) for a in m.axes],
            "ascender": float(m.ascender),
            "descender": float(m.descender),
            "xHeight": float(m.xHeight),
            "capHeight": float(m.capHeight),
        }
        for m in font.masters
    ]

    glyphs = []
    for g in font.glyphs:
        layers_data = {}
        for m in font.masters:
            layer = g.layers[m.id]
            if layer is None:
                continue
            layers_data[m.id] = {
                "width": float(layer.width),
                "paths": extract_layer_data(font, layer, m.id),
                "anchors": [
                    {
                        "name": a.name,
                        "x": float(a.position.x),
                        "y": float(a.position.y),
                    }
                    for a in layer.anchors
                ],
            }
        glyphs.append(
            {
                "name": g.name,
                "unicode": g.unicode or "",
                "layers": layers_data,
            }
        )

    return {
        "familyName": font.familyName,
        "upm": float(font.upm),
        "axes": axes,
        "axisMappings": axis_mappings,
        "masters": masters,
        "glyphs": glyphs,
    }


def load_font_json(font_path: Path) -> dict:
    """Load all masters and glyphs from a .glyphs file into a JSON-serializable dict."""
    return font_to_json(GSFont(str(font_path)))


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Glyph Grid Preview</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: system-ui, -apple-system, sans-serif;
    background: #111;
    color: #eee;
  }
  header {
    position: sticky;
    top: 0;
    z-index: 200;
    background: #1a1a1a;
    border-bottom: 1px solid #333;
    padding: 12px 20px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 16px;
  }
  .control {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 13px;
    min-width: 240px;
  }
  .control-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .control-val {
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    color: #fff;
  }
  input[type="range"] {
    width: 100%;
    accent-color: #4da3ff;
    cursor: pointer;
  }
  .ticks {
    display: flex;
    justify-content: space-between;
    font-size: 10px;
    color: #777;
    user-select: none;
  }
  .tick {
    cursor: pointer;
    padding: 1px 3px;
    border-radius: 3px;
  }
  .tick:hover {
    color: #fff;
    background: #2a2a2a;
  }
  .tick.master {
    color: #4da3ff;
    font-weight: 700;
  }
  .search-box {
    background: #222;
    color: #eee;
    border: 1px solid #444;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    width: 210px;
    outline: none;
  }
  .search-box:focus {
    border-color: #4da3ff;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
    gap: 10px;
    padding: 16px 20px;
  }
  .card {
    background: #181818;
    border: 1px solid #2a2a2a;
    border-radius: 8px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    align-items: center;
    cursor: pointer;
    transition: border-color 0.15s;
  }
  .card:hover {
    border-color: #4da3ff;
  }
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.82);
    display: none;
    align-items: flex-end;
    justify-content: center;
    z-index: 100;
    padding: 12px;
    padding-top: 96px;
  }
  .modal-backdrop.open {
    display: flex;
  }
  .modal {
    background: #181818;
    border: 1px solid #333;
    border-radius: 12px;
    width: 96vw;
    height: 100%;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .modal-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    border-bottom: 1px solid #2a2a2a;
    font-size: 14px;
  }
  .modal-close {
    background: #2a2a2a;
    color: #eee;
    border: none;
    border-radius: 6px;
    padding: 4px 10px;
    cursor: pointer;
    font-size: 13px;
  }
  .modal-body {
    flex: 1;
    min-height: 0;
    padding: 12px;
    display: flex;
    justify-content: center;
    align-items: center;
    background: #121212;
    position: relative;
  }
  .cursor-coord {
    position: absolute;
    pointer-events: none;
    display: none;
    padding: 3px 7px;
    border-radius: 5px;
    background: rgba(24, 24, 27, 0.9);
    border: 1px solid #3f3f46;
    color: #e5e7eb;
    font-family: monospace;
    font-size: 12px;
    white-space: nowrap;
    z-index: 2;
  }
  .modal-body svg {
    width: 100%;
    height: 100%;
    display: block;
  }
  .card svg {
    width: 100%;
    height: 90px;
    display: block;
  }
  .glyph-name {
    margin-top: 6px;
    font-size: 11px;
    color: #ccc;
    text-align: center;
    word-break: break-all;
  }
  .glyph-uni {
    font-size: 10px;
    color: #777;
  }
</style>
</head>
<body>
<header>
  <div class="control">
    <div class="control-head">
      <label for="opszRange">opsz</label>
      <span class="control-val" id="opszVal">24pt</span>
    </div>
    <input type="range" id="opszRange" min="9" max="40" step="1" value="24" />
    <div class="ticks" id="opszTicks"></div>
  </div>
  <div class="control" style="min-width: 320px;">
    <div class="control-head">
      <label for="wghtRange">weight</label>
      <span class="control-val" id="wghtVal">400</span>
    </div>
    <input type="range" id="wghtRange" min="100" max="1000" step="10" value="400" />
    <div class="ticks" id="wghtTicks"></div>
  </div>
  <input type="search" id="searchInput" class="search-box" placeholder="Search name, U+hex, char..." />
</header>
<main class="grid" id="grid"></main>
<div class="modal-backdrop" id="modalBackdrop">
  <div class="modal">
    <div class="modal-head">
      <span id="modalTitle"></span>
      <button class="modal-close" id="modalClose">Close (Esc)</button>
    </div>
    <div class="modal-body" id="modalBody"></div>
  </div>
</div>

<script>
let fontData = null;
let currentDetailGlyph = null;

function buildPathD(paths) {
  let d = "";
  for (const p of paths) {
    const nodes = p.nodes;
    if (!nodes || nodes.length === 0) continue;
    const n = nodes.length;
    if (p.closed) {
      let startIdx = nodes.findIndex(pt => pt[2] !== "offcurve");
      if (startIdx === -1) continue;
      const ordered = nodes.slice(startIdx).concat(nodes.slice(0, startIdx));
      d += `M ${ordered[0][0]} ${ordered[0][1]} `;
      let i = 1;
      while (i < ordered.length) {
        const cur = ordered[i];
        if (cur[2] === "offcurve") {
          const c1 = cur;
          const c2 = ordered[(i + 1) % ordered.length];
          const end = ordered[(i + 2) % ordered.length];
          d += `C ${c1[0]} ${c1[1]}, ${c2[0]} ${c2[1]}, ${end[0]} ${end[1]} `;
          i += 3;
        } else {
          d += `L ${cur[0]} ${cur[1]} `;
          i += 1;
        }
      }
      d += "Z ";
    } else {
      d += `M ${nodes[0][0]} ${nodes[0][1]} `;
      let i = 1;
      while (i < n) {
        if (nodes[i][2] === "offcurve" && i + 2 < n) {
          d += `C ${nodes[i][0]} ${nodes[i][1]}, ${nodes[i+1][0]} ${nodes[i+1][1]}, ${nodes[i+2][0]} ${nodes[i+2][1]} `;
          i += 3;
        } else {
          d += `L ${nodes[i][0]} ${nodes[i][1]} `;
          i += 1;
        }
      }
    }
  }
  return d;
}

const OPSZ_TICK_VALUES = [9, 14, 18, 24, 36, 40];
const WGHT_TICK_VALUES = [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000];
let opszStops = [];
let wghtStops = [];

function mapUserToDesign(val, stops) {
  if (!stops || stops.length === 0) return val;
  if (val <= stops[0].u) return stops[0].d;
  if (val >= stops[stops.length - 1].u) return stops[stops.length - 1].d;
  for (let i = 0; i < stops.length - 1; i++) {
    const a = stops[i], b = stops[i + 1];
    if (val >= a.u && val <= b.u) {
      const t = (val - a.u) / (b.u - a.u);
      return a.d + t * (b.d - a.d);
    }
  }
  return stops[0].d;
}

function getBilinearBracket(dOpsz, dWght) {
  const opszVals = [...new Set(fontData.masters.map(m => m.axes[0]))].sort((a, b) => a - b);
  const wghtVals = [...new Set(fontData.masters.map(m => m.axes[1]))].sort((a, b) => a - b);

  let o0 = opszVals[0], o1 = opszVals[opszVals.length - 1];
  for (let i = 0; i < opszVals.length - 1; i++) {
    if (dOpsz >= opszVals[i] && dOpsz <= opszVals[i + 1]) {
      o0 = opszVals[i]; o1 = opszVals[i + 1]; break;
    }
  }
  let w0 = wghtVals[0], w1 = wghtVals[wghtVals.length - 1];
  for (let i = 0; i < wghtVals.length - 1; i++) {
    if (dWght >= wghtVals[i] && dWght <= wghtVals[i + 1]) {
      w0 = wghtVals[i]; w1 = wghtVals[i + 1]; break;
    }
  }

  const tx = o1 === o0 ? 0 : (dOpsz - o0) / (o1 - o0);
  const ty = w1 === w0 ? 0 : (dWght - w0) / (w1 - w0);

  const findM = (o, w) => fontData.masters.find(m => m.axes[0] === o && m.axes[1] === w);
  return {
    m00: findM(o0, w0),
    m10: findM(o1, w0),
    m01: findM(o0, w1),
    m11: findM(o1, w1),
    tx,
    ty,
  };
}

function interpolateLayer(g, b) {
  const l00 = g.layers[b.m00.id];
  const l10 = g.layers[b.m10.id];
  const l01 = g.layers[b.m01.id];
  const l11 = g.layers[b.m11.id];
  if (!l00 || !l10 || !l01 || !l11) return l00 || l10 || l01 || l11;

  const { tx, ty } = b;
  const k00 = (1 - tx) * (1 - ty);
  const k10 = tx * (1 - ty);
  const k01 = (1 - tx) * ty;
  const k11 = tx * ty;

  const width = l00.width * k00 + l10.width * k10 + l01.width * k01 + l11.width * k11;
  const pCount = l00.paths.length;
  if (l10.paths.length !== pCount || l01.paths.length !== pCount || l11.paths.length !== pCount) {
    return l00;
  }

  const paths = [];
  for (let pi = 0; pi < pCount; pi++) {
    const p00 = l00.paths[pi], p10 = l10.paths[pi], p01 = l01.paths[pi], p11 = l11.paths[pi];
    const nCount = p00.nodes.length;
    if (p10.nodes.length !== nCount || p01.nodes.length !== nCount || p11.nodes.length !== nCount) {
      return l00;
    }
    const nodes = new Array(nCount);
    for (let ni = 0; ni < nCount; ni++) {
      const n00 = p00.nodes[ni], n10 = p10.nodes[ni], n01 = p01.nodes[ni], n11 = p11.nodes[ni];
      nodes[ni] = [
        n00[0] * k00 + n10[0] * k10 + n01[0] * k01 + n11[0] * k11,
        n00[1] * k00 + n10[1] * k10 + n01[1] * k01 + n11[1] * k11,
        n00[2],
        n00[3],
      ];
    }
    paths.push({ closed: p00.closed, nodes });
  }

  const anchors = [];
  for (const a00 of (l00.anchors || [])) {
    const a10 = (l10.anchors || []).find(a => a.name === a00.name);
    const a01 = (l01.anchors || []).find(a => a.name === a00.name);
    const a11 = (l11.anchors || []).find(a => a.name === a00.name);
    if (a10 && a01 && a11) {
      anchors.push({
        name: a00.name,
        x: a00.x * k00 + a10.x * k10 + a01.x * k01 + a11.x * k11,
        y: a00.y * k00 + a10.y * k10 + a01.y * k01 + a11.y * k11,
      });
    } else {
      anchors.push(a00);
    }
  }
  return { width, paths, anchors };
}

function renderGrid() {
  if (!fontData) return;
  const opszU = parseFloat(document.getElementById("opszRange").value);
  const wghtU = parseFloat(document.getElementById("wghtRange").value);

  document.getElementById("opszVal").textContent = `${opszU}pt`;
  document.getElementById("wghtVal").textContent = `${wghtU}`;

  const dOpsz = mapUserToDesign(opszU, opszStops);
  const dWght = mapUserToDesign(wghtU, wghtStops);
  const bracket = getBilinearBracket(dOpsz, dWght);

  const rawQuery = document.getElementById("searchInput").value.trim();
  const q = rawQuery.toLowerCase();
  const qCode = rawQuery.length === 1 ? rawQuery.codePointAt(0) : null;
  const filteredGlyphs = q
    ? fontData.glyphs.filter(g => {
        if (g.name.toLowerCase().includes(q)) return true;
        if (g.unicode) {
          const u = g.unicode.toLowerCase();
          if (u.includes(q) || `u+${u}`.includes(q)) return true;
          if (qCode !== null && parseInt(g.unicode, 16) === qCode) return true;
        }
        return false;
      })
    : fontData.glyphs;

  const upm = fontData.upm || 1000;
  const mRef = bracket.m00;
  const desc = mRef.descender || -250;
  const asc = mRef.ascender || 750;
  const height = asc - desc;
  const pad = upm * 0.15;

  const grid = document.getElementById("grid");
  const frag = document.createDocumentFragment();

  for (const g of filteredGlyphs) {
    const layer = interpolateLayer(g, bracket);
    const card = document.createElement("div");
    card.className = "card";

    const w = layer ? Math.max(layer.width, upm * 0.4) : upm * 0.6;
    const vbX = -pad;
    const vbY = -(asc + pad);
    const vbW = w + pad * 2;
    const vbH = height + pad * 2;

    const d = layer ? buildPathD(layer.paths) : "";
    card.innerHTML = `
      <svg viewBox="${vbX} ${vbY} ${vbW} ${vbH}">
        <g transform="scale(1, -1)">
          <path d="${d}" fill="#f0f0f0" />
        </g>
      </svg>
      <div class="glyph-name">${g.name}</div>
      ${g.unicode ? `<div class="glyph-uni">U+${g.unicode}</div>` : ""}
    `;
    card.addEventListener("click", () => openDetail(g));
    frag.appendChild(card);
  }

  grid.innerHTML = "";
  grid.appendChild(frag);
  if (currentDetailGlyph) {
    openDetail(currentDetailGlyph);
  }
}

function openDetail(g) {
  currentDetailGlyph = g;
  const opszU = parseFloat(document.getElementById("opszRange").value);
  const wghtU = parseFloat(document.getElementById("wghtRange").value);
  const dOpsz = mapUserToDesign(opszU, opszStops);
  const dWght = mapUserToDesign(wghtU, wghtStops);
  const bracket = getBilinearBracket(dOpsz, dWght);
  const layer = interpolateLayer(g, bracket);
  const mRef = bracket.m00;
  const upm = fontData.upm || 1000;
  const desc = mRef.descender || -250;
  const asc = mRef.ascender || 750;
  const xh = mRef.xHeight || 500;
  const ch = mRef.capHeight || 700;
  const w = layer ? layer.width : upm * 0.6;
  const pad = upm * 0.2;

  const vbX = -pad;
  const vbY = -(asc + pad);
  const vbW = Math.max(w, upm * 0.4) + pad * 2;
  const vbH = (asc - desc) + pad * 2;
  const d = layer ? buildPathD(layer.paths) : "";

  let overlay = "";
  if (layer && layer.paths) {
    for (const p of layer.paths) {
      const nodes = p.nodes;
      const n = nodes.length;
      for (let i = 0; i < n; i++) {
        const [x, y, type, smooth] = nodes[i];
        if (type === "offcurve") {
          const prev = nodes[(i - 1 + n) % n];
          const next = nodes[(i + 1) % n];
          if (prev && prev[2] !== "offcurve") {
            overlay += `<line x1="${prev[0]}" y1="${prev[1]}" x2="${x}" y2="${y}" stroke="#f59e0b" stroke-width="2" opacity="0.7" />`;
          }
          if (next && next[2] !== "offcurve") {
            overlay += `<line x1="${next[0]}" y1="${next[1]}" x2="${x}" y2="${y}" stroke="#f59e0b" stroke-width="2" opacity="0.7" />`;
          }
          overlay += `<circle cx="${x}" cy="${y}" r="4.5" fill="#f59e0b" />`;
        } else if (smooth) {
          overlay += `<circle cx="${x}" cy="${y}" r="6" fill="#22c55e" stroke="#111" stroke-width="1.5" />`;
        } else {
          overlay += `<rect x="${x - 5.5}" y="${y - 5.5}" width="11" height="11" fill="#38bdf8" stroke="#111" stroke-width="1.5" />`;
        }
        const rx = Math.round(x);
        const ry = Math.round(y);
        const labelColor = type === "offcurve" ? "#fbbf24" : "#e5e7eb";
        overlay += `<text x="8" y="-6" transform="translate(${x}, ${y}) scale(1, -1)" font-size="12" font-family="monospace" fill="${labelColor}">${i} (${rx},${ry})</text>`;
      }
    }
  }
  if (layer && layer.anchors) {
    for (const a of layer.anchors) {
      const rx = Math.round(a.x);
      const ry = Math.round(a.y);
      overlay += `<polygon points="${a.x},${a.y - 7} ${a.x + 7},${a.y} ${a.x},${a.y + 7} ${a.x - 7},${a.y}" fill="#f43f5e" stroke="#111" stroke-width="1.5" />`;
      overlay += `<text x="10" y="-6" transform="translate(${a.x}, ${a.y}) scale(1, -1)" font-size="12" font-weight="600" font-family="monospace" fill="#fda4af">${a.name} (${rx},${ry})</text>`;
    }
  }

  document.getElementById("modalTitle").textContent =
    `${g.name}${g.unicode ? ` (U+${g.unicode})` : ""} — width: ${Math.round(w)} | opsz=${opszU} wght=${wghtU}`;

  const modalBody = document.getElementById("modalBody");
  modalBody.innerHTML = `
    <svg viewBox="${vbX} ${vbY} ${vbW} ${vbH}">
      <g id="glyphSpace" transform="scale(1, -1)">
        <line x1="${vbX}" y1="0" x2="${vbX + vbW}" y2="0" stroke="#444" stroke-width="2" />
        <line x1="${vbX}" y1="${xh}" x2="${vbX + vbW}" y2="${xh}" stroke="#2f2f2f" stroke-width="1.5" stroke-dasharray="6 6" />
        <line x1="${vbX}" y1="${ch}" x2="${vbX + vbW}" y2="${ch}" stroke="#2f2f2f" stroke-width="1.5" stroke-dasharray="6 6" />
        <line x1="${vbX}" y1="${asc}" x2="${vbX + vbW}" y2="${asc}" stroke="#2f2f2f" stroke-width="1.5" />
        <line x1="${vbX}" y1="${desc}" x2="${vbX + vbW}" y2="${desc}" stroke="#2f2f2f" stroke-width="1.5" />
        <line x1="0" y1="${desc}" x2="0" y2="${asc}" stroke="#333" stroke-width="1.5" />
        <line x1="${w}" y1="${desc}" x2="${w}" y2="${asc}" stroke="#333" stroke-width="1.5" />
        <path d="${d}" fill="rgba(255,255,255,0.12)" stroke="#e5e5e5" stroke-width="2.5" />
        ${overlay}
      </g>
    </svg>
    <div id="cursorCoord" class="cursor-coord"></div>
  `;

  const svgEl = modalBody.querySelector("svg");
  const glyphSpace = modalBody.querySelector("#glyphSpace");
  const coordEl = modalBody.querySelector("#cursorCoord");
  svgEl.addEventListener("mousemove", (e) => {
    const ctm = glyphSpace.getScreenCTM();
    if (!ctm) return;
    const pt = svgEl.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const glyphPt = pt.matrixTransform(ctm.inverse());
    const bodyRect = modalBody.getBoundingClientRect();
    coordEl.textContent = `${Math.round(glyphPt.x)}, ${Math.round(glyphPt.y)}`;
    coordEl.style.left = `${e.clientX - bodyRect.left + 10}px`;
    coordEl.style.top = `${e.clientY - bodyRect.top + 18}px`;
    coordEl.style.display = "block";
  });
  svgEl.addEventListener("mouseleave", () => {
    coordEl.style.display = "none";
  });
  document.getElementById("modalBackdrop").classList.add("open");
}

function closeDetail() {
  currentDetailGlyph = null;
  document.getElementById("modalBackdrop").classList.remove("open");
}

function buildTicks(containerId, rangeId, tickValues, stops, masterDesignSet) {
  const container = document.getElementById(containerId);
  const range = document.getElementById(rangeId);
  for (const u of tickValues) {
    const d = mapUserToDesign(u, stops);
    const isMaster = masterDesignSet.has(Math.round(d * 100) / 100);
    const span = document.createElement("span");
    span.className = "tick" + (isMaster ? " master" : "");
    span.textContent = u;
    span.title = isMaster ? "Master" : "Interpolated";
    span.addEventListener("click", () => {
      range.value = u;
      renderGrid();
    });
    container.appendChild(span);
  }
}

async function init() {
  const res = await fetch("/data");
  fontData = await res.json();

  const masterOpszSet = new Set(fontData.masters.map(m => Math.round(m.axes[0] * 100) / 100));
  const masterWghtSet = new Set(fontData.masters.map(m => Math.round(m.axes[1] * 100) / 100));

  opszStops = (fontData.axisMappings && fontData.axisMappings.opsz) ||
    [...masterOpszSet].sort((a, b) => a - b).map(v => ({ u: v, d: v }));
  wghtStops = (fontData.axisMappings && fontData.axisMappings.wght) ||
    [...masterWghtSet].sort((a, b) => a - b).map(v => ({ u: v, d: v }));

  buildTicks("opszTicks", "opszRange", OPSZ_TICK_VALUES, opszStops, masterOpszSet);
  buildTicks("wghtTicks", "wghtRange", WGHT_TICK_VALUES, wghtStops, masterWghtSet);

  document.getElementById("opszRange").addEventListener("input", renderGrid);
  document.getElementById("wghtRange").addEventListener("input", renderGrid);
  document.getElementById("searchInput").addEventListener("input", renderGrid);
  document.getElementById("modalClose").addEventListener("click", closeDetail);
  document.getElementById("modalBackdrop").addEventListener("click", (e) => {
    if (e.target.id === "modalBackdrop") closeDetail();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDetail();
  });

  renderGrid();
}

init();
</script>
</body>
</html>
"""


def make_handler(payload_bytes: bytes):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/data"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload_bytes)
                return

            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    return Handler


def serve_data(data: dict, port: int = 8056):
    """Serve pre-converted font JSON on the glyph grid preview HTTP server."""
    payload_bytes = json.dumps(data).encode("utf-8")
    print(
        f"Loaded {len(data['glyphs'])} glyphs, {len(data['masters'])} masters "
        f"({len(payload_bytes) / 1024:.1f} KB JSON)"
    )

    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(payload_bytes))
    print(f"Editor preview: http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
