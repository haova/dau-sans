import argparse
import importlib.util
import json
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from glyphsLib import GSAnchor, GSFont, GSGlyph, GSLayer, GSNode, GSPath
from glyphsLib.types import Point

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCRIPT = Path(__file__).resolve()
DEFAULT_FONT = ROOT / "upstream" / "DMSans.glyphs"

GLYPH_NAME = "hookabovecomb"
GLYPH_UNICODE = "0309"
GLYPH_CATEGORY = "Mark"


def draw_layer(font: GSFont, layer: GSLayer, master) -> None:
    """Draw parametric hookabovecomb (U+0309) balanced across (opsz, wght)."""
    opsz, wght = master.axes  # opsz: 0..200 (9pt..40pt), wght: 20..171
    t_w = (wght - 20.0) / (171.0 - 20.0)
    p_w = t_w**1.15
    is_small = max(0.0, 1.0 - opsz / 100.0)  # 1.0 at 9pt, 0.0 at >= 24pt

    # Diacritic stroke thicknesses (lighter on Thin/Light, strong on ExtraBlack)
    stem_side = 20.0 + 72.0 * p_w
    stem_top = 19.0 + 65.0 * p_w
    neck = 18.0 + 60.0 * p_w

    # Compact diacritic width & height (aligned with brevecomb / acutecomb)
    bowl_w = 165.0 + 90.0 * t_w + 12.0 * is_small
    hook_h = 170.0 + 55.0 * t_w
    layer.width = 0

    x_out_l = 0.0
    x_out_r = bowl_w
    x_in_l = x_out_l + stem_side * 0.96
    x_in_r = x_out_r - stem_side
    x_top_cx = (x_out_l + x_out_r) * 0.5
    x_in_cx = (x_in_l + x_in_r) * 0.5

    # Vertical cut x-coordinate at the lower hook terminal
    x_end = x_top_cx - 18.0 + 4.0 * is_small - 4.0 * t_w
    flat_in = 8.0 + 4.0 * t_w

    # Vertical placement matching DMSans combining marks (585 at 9pt, 555 at >=24pt)
    y_neck_bot = 555.0 + 30.0 * is_small
    y_neck_top = y_neck_bot + neck
    y_top = y_neck_bot + hook_h
    y_in_top = y_top - stem_top
    y_mid_r = y_neck_bot + hook_h * 0.50
    y_mid_l = y_neck_bot + hook_h * 0.52 - 6.0 * t_w

    nodes_spec = [
        # [0] Outer bottom terminal (vertical cut aligned with [20])
        ((x_end, y_neck_bot), "line", False),
        # [1] Outer bottom-right handle
        (
            (x_end + (x_out_r - x_end) * 0.58, y_neck_bot),
            "offcurve",
            False,
        ),
        # [2] Outer right-bottom handle
        ((x_out_r, y_neck_bot + (y_mid_r - y_neck_bot) * 0.30), "offcurve", False),
        # [3] Outer right extremum
        ((x_out_r, y_mid_r), "curve", True),
        # [4] Outer right-top handle
        ((x_out_r, y_mid_r + (y_top - y_mid_r) * 0.61), "offcurve", False),
        # [5] Outer top-right handle
        ((x_top_cx + (x_out_r - x_top_cx) * 0.59, y_top), "offcurve", False),
        # [6] Outer top extremum
        ((x_top_cx, y_top), "curve", True),
        # [7] Outer top-left handle
        ((x_out_l + (x_top_cx - x_out_l) * 0.49, y_top), "offcurve", False),
        # [8] Outer left-top handle
        ((x_out_l, y_mid_l + (y_top - y_mid_l) * 0.60), "offcurve", False),
        # [9] Outer left terminal (end of outer bowl)
        ((x_out_l, y_mid_l), "curve", False),
        # [10] Inner left terminal (start of inner bowl)
        ((x_in_l, y_mid_l), "line", False),
        # [11] Inner left-top handle (matches 0.60 ratio of [8])
        ((x_in_l, y_mid_l + (y_in_top - y_mid_l) * 0.60), "offcurve", False),
        # [12] Inner top-left handle (matches 0.51 ratio of [7])
        ((x_in_cx - (x_in_cx - x_in_l) * 0.51, y_in_top), "offcurve", False),
        # [13] Inner top extremum
        ((x_in_cx, y_in_top), "curve", True),
        # [14] Inner top-right handle
        ((x_in_cx + (x_in_r - x_in_cx) * 0.60, y_in_top), "offcurve", False),
        # [15] Inner right-top handle
        ((x_in_r, y_mid_r + (y_in_top - y_mid_r) * 0.62), "offcurve", False),
        # [16] Inner right extremum
        ((x_in_r, y_mid_r), "curve", True),
        # [17] Inner right-bottom handle (matches 0.30 ratio of [2])
        ((x_in_r, y_neck_top + (y_mid_r - y_neck_top) * 0.30), "offcurve", False),
        # [18] Inner bottom-right handle
        (
            ((x_end + flat_in) + (x_in_r - (x_end + flat_in)) * 0.52, y_neck_top),
            "offcurve",
            False,
        ),
        # [19] Inner bottom horizontal tangent point
        ((x_end + flat_in, y_neck_top), "curve", True),
        # [20] Inner bottom terminal (vertical close back to [0])
        ((x_end, y_neck_top), "line", False),
    ]

    path = GSPath()
    path.closed = True
    for (x, y), ntype, smooth in nodes_spec:
        path.nodes.append(GSNode((round(x), round(y)), type=ntype, smooth=smooth))

    anchor_y = 496.0 + 30.0 * is_small
    layer.paths = [path]
    layer.components = []
    layer.anchors = [GSAnchor("_top", Point(round(x_top_cx), round(anchor_y)))]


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
                *apply_affine(n.position.x, n.position.y, mat),
                n.type,
                bool(n.smooth),
            ]
            for n in path.nodes
        ]
        paths.append(
            {"closed": bool(path.closed), "nodes": nodes, "is_comp": depth > 0}
        )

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


def ensure_target_glyph(font: GSFont, glyph_name: str) -> GSGlyph:
    """Create target glyph and master layers if missing."""
    glyph = font.glyphs[glyph_name]
    if glyph is None:
        glyph = GSGlyph(glyph_name)
        glyph.unicode = GLYPH_UNICODE
        glyph.category = GLYPH_CATEGORY
        font.glyphs.append(glyph)
    for master in font.masters:
        if glyph.layers[master.id] is None:
            layer = GSLayer()
            layer.layerId = master.id
            layer.associatedMasterId = master.id
            glyph.layers.append(layer)
    return glyph


def run_preview(
    script_path: Path, font_path: Path, glyph_name: str | None, func_name: str
) -> dict:
    """Load font, execute drawing function, and export master geometry for animation."""
    t0 = time.perf_counter()
    try:
        spec = importlib.util.spec_from_file_location("live_draw_mod", script_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot load module from {script_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        font = GSFont(str(font_path))
        target_name = glyph_name or getattr(mod, "GLYPH_NAME", "question")

        if func_name == "draw_layer" and hasattr(mod, "draw_layer"):
            glyph = ensure_target_glyph(font, target_name)
            for master in font.masters:
                mod.draw_layer(font, glyph.layers[master.id], master)
        else:
            fn = getattr(mod, func_name, None)
            if fn is None:
                raise AttributeError(
                    f"Function '{func_name}' not found in {script_path.name}"
                )
            ret = fn(font)
            if glyph_name is None and isinstance(ret, str):
                target_name = ret

        glyph = font.glyphs[target_name]
        if glyph is None:
            return {
                "ok": False,
                "error": f"Glyph '{target_name}' does not exist.",
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        masters_data = []
        for m in font.masters:
            layer = glyph.layers[m.id]
            if layer is None:
                continue
            masters_data.append(
                {
                    "name": m.name,
                    "opsz": float(m.axes[0]) if len(m.axes) > 0 else 0.0,
                    "wght": float(m.axes[1]) if len(m.axes) > 1 else 0.0,
                    "width": float(layer.width),
                    "ascender": float(m.ascender),
                    "descender": float(m.descender),
                    "capHeight": float(m.capHeight),
                    "xHeight": float(m.xHeight),
                    "paths": extract_layer_data(font, layer, m.id),
                    "anchors": [
                        [a.name, float(a.position.x), float(a.position.y)]
                        for a in layer.anchors
                    ],
                }
            )

        return {
            "ok": True,
            "glyph": glyph.name,
            "unicode": glyph.unicode or "-",
            "category": glyph.category or "-",
            "masters": masters_data,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
    except Exception:  # noqa: BLE001 - surface user script errors in preview UI
        return {
            "ok": False,
            "error": traceback.format_exc(),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Live Glyph Animator</title>
  <style>
    :root {
      --bg: #111317;
      --card: #191c22;
      --border: #2a2f3a;
      --fg: #e6e8ec;
      --muted: #8b93a1;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 16px 20px;
      font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--fg);
      display: flex;
      flex-direction: column;
      gap: 12px;
      height: 100vh;
    }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 14px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
    }
    .row { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; font-size: 13px; }
    .badge {
      padding: 2px 8px;
      border-radius: 999px;
      background: #232834;
      color: #8ab4f8;
      font-family: ui-monospace, monospace;
      font-size: 12px;
    }
    .badge.warn { background: #3b2a14; color: #fbbf24; }
    select, button {
      background: #232834;
      color: var(--fg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 4px 10px;
      font-size: 13px;
      cursor: pointer;
    }
    input[type="range"] { width: 160px; accent-color: #60a5fa; }
    label { display: flex; gap: 6px; align-items: center; cursor: pointer; }
    .mono { font-family: ui-monospace, monospace; font-size: 12px; color: var(--muted); min-width: 72px; }
    .stage {
      flex: 1;
      min-height: 0;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    svg { width: 100%; height: 100%; max-height: 100%; background: #14161b; border-radius: 6px; }
    .width-box { fill: rgba(255, 255, 255, 0.02); stroke: #2b313c; stroke-width: 1.5; stroke-dasharray: 6 6; }
    .guide { stroke: #28303d; stroke-width: 1.5; }
    .guide.baseline { stroke: #475569; stroke-width: 2; }
    .glyph-path { fill: #e6e8ec; fill-rule: nonzero; }
    body.outline-only .glyph-path { fill: rgba(230, 232, 236, 0.08); stroke: #e6e8ec; stroke-width: 2.5; }
    body.hide-guides .guides { display: none; }
    body.hide-nodes .nodes-layer { display: none; }
    body.hide-labels .node-lbl { display: none; }
    body.hide-anchors .anchors-layer { display: none; }
    .handle-line { stroke: #64748b; stroke-width: 1.2; }
    .node-off { fill: #f59e0b; }
    .node-line { fill: #38bdf8; }
    .node-curve { fill: #3b82f6; }
    .node-curve.smooth { fill: #22c55e; }
    .node-lbl {
      fill: #cbd5e1;
      font-size: 13px;
      font-family: ui-monospace, monospace;
      paint-order: stroke;
      stroke: #14161b;
      stroke-width: 3.5px;
      stroke-linejoin: round;
      pointer-events: none;
    }
    .node-lbl.off { fill: #fbbf24; font-size: 11px; }
    .anchor-pt { fill: #c084fc; }
    .anchor-lbl { fill: #c084fc; font-size: 24px; font-family: ui-monospace, monospace; }
    .error-box {
      padding: 12px 14px;
      background: #2b1416;
      border: 1px solid #7f1d1d;
      border-radius: 8px;
      color: #fca5a5;
      font-family: ui-monospace, monospace;
      font-size: 12px;
      white-space: pre-wrap;
    }
  </style>
</head>
<body>
  <div class="toolbar">
    <div class="row">
      <strong>Glyph Preview</strong>
      <span id="meta" class="badge">Loading...</span>
      <span id="compat" class="badge warn" style="display:none">Incompatible masters (snapping)</span>
      <span id="timing" class="mono"></span>
    </div>
    <div class="row">
      <button id="btn-play">Pause</button>
      <select id="anim-mode">
        <option value="wght">Animate: Weight (wght)</option>
        <option value="opsz">Animate: Optical Size (opsz)</option>
        <option value="both" selected>Animate: Both (wght + opsz)</option>
        <option value="manual">Manual</option>
      </select>
      <label>opsz <input type="range" id="sl-opsz" min="0" max="200" step="1" value="100"><span id="val-opsz" class="mono">100</span></label>
      <label>wght <input type="range" id="sl-wght" min="20" max="171" step="1" value="84"><span id="val-wght" class="mono">84</span></label>
    </div>
    <div class="row">
      <label><input type="checkbox" id="chk-outline"> Outline</label>
      <label><input type="checkbox" id="chk-nodes" checked> Nodes</label>
      <label><input type="checkbox" id="chk-labels" checked> Labels</label>
      <label><input type="checkbox" id="chk-guides" checked> Guides</label>
      <label><input type="checkbox" id="chk-anchors" checked> Anchors</label>
    </div>
  </div>
  <div id="error" class="error-box" style="display:none"></div>
  <div class="stage">
    <svg id="canvas" viewBox="-160 -860 920 1180" xmlns="http://www.w3.org/2000/svg"></svg>
  </div>

  <script>
    const bindToggle = (id, cls, invert = false) => {
      const el = document.getElementById(id);
      const sync = () => document.body.classList.toggle(cls, invert ? !el.checked : el.checked);
      el.addEventListener("change", sync);
      sync();
    };
    bindToggle("chk-outline", "outline-only");
    bindToggle("chk-nodes", "hide-nodes", true);
    bindToggle("chk-labels", "hide-labels", true);
    bindToggle("chk-guides", "hide-guides", true);
    bindToggle("chk-anchors", "hide-anchors", true);

    const slOpsz = document.getElementById("sl-opsz");
    const slWght = document.getElementById("sl-wght");
    const valOpsz = document.getElementById("val-opsz");
    const valWght = document.getElementById("val-wght");
    const animMode = document.getElementById("anim-mode");
    const btnPlay = document.getElementById("btn-play");

    let playing = true;
    btnPlay.addEventListener("click", () => {
      playing = !playing;
      btnPlay.textContent = playing ? "Pause" : "Play";
    });
    for (const sl of [slOpsz, slWght]) {
      sl.addEventListener("input", () => {
        animMode.value = "manual";
        playing = false;
        btnPlay.textContent = "Play";
      });
    }
    animMode.addEventListener("change", () => {
      if (animMode.value !== "manual" && !playing) {
        playing = true;
        btnPlay.textContent = "Pause";
      }
    });

    let currentVersion = -1;
    let masters = [];
    let compatible = true;

    function isCompatible(ms) {
      if (ms.length < 2) return true;
      const ref = ms[0];
      for (let i = 1; i < ms.length; i++) {
        if (ms[i].paths.length !== ref.paths.length) return false;
        for (let p = 0; p < ref.paths.length; p++) {
          const a = ref.paths[p].nodes;
          const b = ms[i].paths[p].nodes;
          if (a.length !== b.length) return false;
          for (let n = 0; n < a.length; n++) {
            if (a[n][2] !== b[n][2]) return false;
          }
        }
      }
      return true;
    }

    function lerp(a, b, t) { return a + (b - a) * t; }

    function bracket(vals, x) {
      if (x <= vals[0]) return [vals[0], vals[0], 0];
      if (x >= vals[vals.length - 1]) return [vals[vals.length - 1], vals[vals.length - 1], 0];
      for (let i = 0; i < vals.length - 1; i++) {
        if (x >= vals[i] && x <= vals[i + 1]) {
          const span = vals[i + 1] - vals[i];
          return [vals[i], vals[i + 1], span ? (x - vals[i]) / span : 0];
        }
      }
      return [vals[0], vals[0], 0];
    }

    function interpolateMaster(opsz, wght) {
      if (!masters.length) return null;
      if (!compatible) {
        let best = masters[0], bestD = Infinity;
        for (const m of masters) {
          const d = Math.hypot((m.opsz - opsz) / 100, (m.wght - wght) / 50);
          if (d < bestD) { bestD = d; best = m; }
        }
        return best;
      }

      const opszVals = [...new Set(masters.map(m => m.opsz))].sort((a, b) => a - b);
      const wghtVals = [...new Set(masters.map(m => m.wght))].sort((a, b) => a - b);
      const [o0, o1, to] = bracket(opszVals, opsz);
      const [w0, w1, tw] = bracket(wghtVals, wght);

      const findM = (o, w) => masters.find(m => m.opsz === o && m.wght === w) || masters[0];
      const m00 = findM(o0, w0), m01 = findM(o0, w1);
      const m10 = findM(o1, w0), m11 = findM(o1, w1);

      const bilerp = (v00, v01, v10, v11) => lerp(lerp(v00, v01, tw), lerp(v10, v11, tw), to);

      const paths = m00.paths.map((p00, pi) => ({
        closed: p00.closed,
        is_comp: p00.is_comp,
        nodes: p00.nodes.map((n00, ni) => [
          bilerp(n00[0], m01.paths[pi].nodes[ni][0], m10.paths[pi].nodes[ni][0], m11.paths[pi].nodes[ni][0]),
          bilerp(n00[1], m01.paths[pi].nodes[ni][1], m10.paths[pi].nodes[ni][1], m11.paths[pi].nodes[ni][1]),
          n00[2],
          n00[3],
        ])
      }));

      const anchors = m00.anchors.map((a00, ai) => [
        a00[0],
        bilerp(a00[1], (m01.anchors[ai] || a00)[1], (m10.anchors[ai] || a00)[1], (m11.anchors[ai] || a00)[1]),
        bilerp(a00[2], (m01.anchors[ai] || a00)[2], (m10.anchors[ai] || a00)[2], (m11.anchors[ai] || a00)[2]),
      ]);

      return {
        width: bilerp(m00.width, m01.width, m10.width, m11.width),
        ascender: m00.ascender,
        descender: m00.descender,
        capHeight: m00.capHeight,
        xHeight: m00.xHeight,
        paths,
        anchors,
      };
    }

    function pathToD(path) {
      const nodes = path.nodes;
      if (!nodes.length) return "";
      const onIdx = [];
      for (let i = 0; i < nodes.length; i++) if (nodes[i][2] !== "offcurve") onIdx.push(i);
      if (!onIdx.length) return "";

      if (path.closed) {
        const s = onIdx[onIdx.length - 1];
        const cmds = [`M ${nodes[s][0].toFixed(2)} ${nodes[s][1].toFixed(2)}`];
        let off = [];
        for (let step = 1; step <= nodes.length; step++) {
          const n = nodes[(s + step) % nodes.length];
          if (n[2] === "offcurve") off.push(n);
          else if (n[2] === "line") { cmds.push(`L ${n[0].toFixed(2)} ${n[1].toFixed(2)}`); off = []; }
          else if (n[2] === "curve") {
            if (off.length === 2) cmds.push(`C ${off[0][0].toFixed(2)} ${off[0][1].toFixed(2)}, ${off[1][0].toFixed(2)} ${off[1][1].toFixed(2)}, ${n[0].toFixed(2)} ${n[1].toFixed(2)}`);
            else cmds.push(`L ${n[0].toFixed(2)} ${n[1].toFixed(2)}`);
            off = [];
          }
        }
        cmds.push("Z");
        return cmds.join(" ");
      }
      return "";
    }

    function renderFrame(opsz, wght) {
      const m = interpolateMaster(opsz, wght);
      if (!m) return;
      const svg = document.getElementById("canvas");
      const padX = 160;
      const vbX = -padX, vbW = Math.max(m.width + padX * 2, 820);
      const topY = Math.max(m.ascender + 120, 860);
      const botY = Math.min(m.descender - 100, -320);
      const vbH = topY - botY;
      svg.setAttribute("viewBox", `${vbX} ${-topY} ${vbW} ${vbH}`);

      const d = m.paths.map(pathToD).join(" ");
      let handles = "", nodes = "";
      for (const p of m.paths) {
        if (p.is_comp) continue;
        const ns = p.nodes;
        for (let i = 0; i < ns.length; i++) {
          const [x, y, t, sm] = ns[i];
          if (t === "offcurve") {
            const prev = ns[(i - 1 + ns.length) % ns.length];
            const next = ns[(i + 1) % ns.length];
            if (prev[2] !== "offcurve") handles += `<line x1="${prev[0]}" y1="${prev[1]}" x2="${x}" y2="${y}" class="handle-line"/>`;
            if (next[2] !== "offcurve") handles += `<line x1="${next[0]}" y1="${next[1]}" x2="${x}" y2="${y}" class="handle-line"/>`;
            nodes += `<circle cx="${x}" cy="${y}" r="4.5" class="node-off"/>`;
            nodes += `<text x="${x + 7}" y="${-(y + 5)}" transform="scale(1,-1)" class="node-lbl off">${i}</text>`;
          } else if (t === "line") {
            nodes += `<rect x="${x - 4.5}" y="${y - 4.5}" width="9" height="9" class="node-line"/>`;
            nodes += `<text x="${x + 8}" y="${-(y + 5)}" transform="scale(1,-1)" class="node-lbl">${i} (${Math.round(x)},${Math.round(y)})</text>`;
          } else {
            nodes += `<circle cx="${x}" cy="${y}" r="5" class="node-curve ${sm ? "smooth" : ""}"/>`;
            nodes += `<text x="${x + 8}" y="${-(y + 5)}" transform="scale(1,-1)" class="node-lbl">${i} (${Math.round(x)},${Math.round(y)})</text>`;
          }
        }
      }

      let anchors = "";
      for (const [name, ax, ay] of m.anchors) {
        anchors += `<polygon points="${ax},${ay+8} ${ax+8},${ay} ${ax},${ay-8} ${ax-8},${ay}" class="anchor-pt"/>`;
        anchors += `<text x="${ax+12}" y="${-(ay-4)}" transform="scale(1,-1)" class="anchor-lbl">${name}</text>`;
      }

      svg.innerHTML = `<g transform="scale(1,-1)">
        <g class="guides">
          <rect x="0" y="${botY}" width="${m.width}" height="${vbH}" class="width-box"/>
          <line x1="${vbX}" y1="0" x2="${vbX + vbW}" y2="0" class="guide baseline"/>
          <line x1="${vbX}" y1="${m.xHeight}" x2="${vbX + vbW}" y2="${m.xHeight}" class="guide"/>
          <line x1="${vbX}" y1="${m.capHeight}" x2="${vbX + vbW}" y2="${m.capHeight}" class="guide"/>
          <line x1="${vbX}" y1="${m.descender}" x2="${vbX + vbW}" y2="${m.descender}" class="guide"/>
        </g>
        <path d="${d}" class="glyph-path"/>
        <g class="nodes-layer">${handles}${nodes}</g>
        <g class="anchors-layer">${anchors}</g>
      </g>`;
    }

    function tick(now) {
      if (playing && animMode.value !== "manual") {
        const t = now * 0.0018;
        const s1 = 0.5 - 0.5 * Math.cos(t);
        const s2 = 0.5 - 0.5 * Math.cos(t * 0.63);
        if (animMode.value === "wght" || animMode.value === "both") {
          slWght.value = Math.round(20 + s1 * (171 - 20));
        }
        if (animMode.value === "opsz" || animMode.value === "both") {
          slOpsz.value = Math.round((animMode.value === "opsz" ? s1 : s2) * 200);
        }
      }
      const o = parseFloat(slOpsz.value);
      const w = parseFloat(slWght.value);
      valOpsz.textContent = `${o} (${(9 + (o / 200) * 31).toFixed(0)}pt)`;
      valWght.textContent = `${w}`;
      renderFrame(o, w);
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);

    async function poll() {
      try {
        const res = await fetch("/state?v=" + currentVersion);
        const data = await res.json();
        if (data.version !== currentVersion) {
          currentVersion = data.version;
          const errEl = document.getElementById("error");
          const metaEl = document.getElementById("meta");
          const compatEl = document.getElementById("compat");
          document.getElementById("timing").textContent = `${data.elapsed_ms} ms`;
          if (data.ok) {
            errEl.style.display = "none";
            masters = data.masters;
            compatible = isCompatible(masters);
            compatEl.style.display = compatible ? "none" : "inline-block";
            metaEl.textContent = `${data.glyph} (U+${data.unicode}) · ${data.category}`;
          } else {
            errEl.style.display = "block";
            errEl.textContent = data.error;
            metaEl.textContent = "Error";
          }
        }
      } catch (e) {}
    }
    poll();
    setInterval(poll, 350);
  </script>
</body>
</html>
"""


class PreviewState:
    """Thread-safe holder for rendered glyph state and file watch loop."""

    def __init__(
        self, script_path: Path, font_path: Path, glyph_name: str | None, func_name: str
    ):
        self.script_path = script_path
        self.font_path = font_path
        self.glyph_name = glyph_name
        self.func_name = func_name
        self.lock = threading.Lock()
        self.version = 0
        self.payload = {"version": 0, "ok": False, "error": "Initializing..."}

    def refresh(self):
        result = run_preview(
            self.script_path, self.font_path, self.glyph_name, self.func_name
        )
        with self.lock:
            self.version += 1
            result["version"] = self.version
            self.payload = result
        status = "OK" if result["ok"] else "ERR"
        print(
            f"[v{self.version}] {status} ({result['elapsed_ms']} ms) -> "
            f"func={self.func_name}"
        )

    def watch_loop(self, interval: float = 0.3):
        last_mtime = None
        while True:
            try:
                mtime = self.script_path.stat().st_mtime
            except FileNotFoundError:
                mtime = None
            if mtime != last_mtime:
                last_mtime = mtime
                self.refresh()
            time.sleep(interval)


def make_handler(state: PreviewState):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/state"):
                with state.lock:
                    body = json.dumps(state.payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    return Handler


def main():
    parser = argparse.ArgumentParser(
        description="Animated single-box live preview for a glyph drawing function."
    )
    parser.add_argument(
        "--glyph",
        default=None,
        help="Glyph name to preview (default: GLYPH_NAME in script)",
    )
    parser.add_argument(
        "--func",
        default="draw_layer",
        help="Function name (default: draw_layer)",
    )
    parser.add_argument(
        "--script",
        type=Path,
        default=DEFAULT_SCRIPT,
        help="Python script to watch (default: this script)",
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=DEFAULT_FONT,
        help="Base .glyphs file (default: upstream/DMSans.glyphs)",
    )
    parser.add_argument(
        "--port", type=int, default=8055, help="HTTP server port (default: 8055)"
    )
    args = parser.parse_args()

    state = PreviewState(
        args.script.resolve(), args.font.resolve(), args.glyph, args.func
    )
    watcher = threading.Thread(target=state.watch_loop, daemon=True)
    watcher.start()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state))
    print(f"Live preview: http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
