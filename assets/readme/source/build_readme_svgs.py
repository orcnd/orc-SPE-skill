#!/usr/bin/env python3
"""Build the README SVGs from the benchmark data in docs/data.js.

Usage: python3 assets/readme/source/build_readme_svgs.py
Writes assets/readme/{hero.svg, results.svg, workflow.svg, hero-motion.json}.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape as E

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets" / "readme"
D = json.loads((ROOT / "docs" / "data.js").read_text().removeprefix("window.SPE=").rstrip(";\n"))

BG, PANEL, LINE = "#070b18", "#0f1733", "#22305e"
INK, MUT, LIME, CORAL, CYAN = "#eef2ff", "#8f9ac0", "#c6ff2e", "#ff5a3c", "#22e4d4"
# Real font names first: macOS sips (used by the GIF renderer) ignores generic families.
SANS = "'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "Menlo, Consolas, 'DejaVu Sans Mono', monospace"
CW = 0.602  # Menlo advance width per em


def mono_runs(x, y, size, parts, weight="400"):
    """Coloured monospace runs as separate <text> nodes (sips ignores tspan fill)."""
    out, col = [], 0
    for colour, text, *w in parts:
        lead = len(text) - len(text.lstrip(" "))  # sips drops leading spaces: move x instead
        col += lead
        text = text.lstrip(" ")
        out.append(f'<text x="{x + col * size * CW:.1f}" y="{y}" font-family="{MONO}" font-size="{size}" '
                   f'font-weight="{w[0] if w else weight}" fill="{colour}" xml:space="preserve">{E(text)}</text>')
        col += len(text)
    return "".join(out)


def leader(label, value, width=10):
    """Aviation checklist row: LABEL ······ value."""
    return f"{label} {'·' * max(2, width - len(label))} {value}"


# ---------------------------------------------------------------- hero
ex = next(e for e in D["examples"] if e["id"] == "h01")
pct = round((1 - ex["t1"] / ex["t0"]) * 100)
src_lines = [
    "You're an agent that keeps improving a Python",
    "function's performance. Each time, you'll get the",
    "current code plus benchmark timings. Try out one",
    "optimization idea per iteration, and only keep it…",
]
rows = [
    ("ROLE", "Python optimizer"),
    ("INPUT", "function code, timings"),
    ("NEVER", "retry STATE ideas"),
    ("STEPS", "keep idea IF faster AND tests pass"),
    ("METRIC", "speedup = original / current"),
    ("STATE", "ideas, results"),
    ("STOP", "speedup ≥ 2x OR 8 iterations"),
]
row_svg = []
for i, (k, v) in enumerate(rows):
    y = 226 + i * 29
    dots = "·" * (8 - len(k))
    row_svg.append(f'<g id="row-{i+1}">' + mono_runs(614, y, 18, [(LIME, k, "700"), ("#46527f", f" {dots} "), (INK, v)]) + '</g>')
bar_w = 506
hero = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="470" viewBox="0 0 1200 470" role="img" aria-labelledby="title desc">
  <title id="title">Simplified Prompt English</title>
  <desc id="desc">A verbose {ex["t0"]}-token agent prompt rewritten in Simplified Prompt English as a {ex["t1"]}-token checklist, {pct}% shorter.</desc>
  <defs>
    <radialGradient id="glow" cx="78%" cy="20%" r="60%"><stop offset="0" stop-color="{LIME}" stop-opacity=".13"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>
    <clipPath id="frame"><rect width="1200" height="470" rx="28"/></clipPath>
  </defs>
  <g clip-path="url(#frame)">
    <rect id="base-bg" width="1200" height="470" fill="{BG}"/>
    <rect width="1200" height="470" fill="url(#glow)"/>
    <g stroke="#13204a" stroke-width="1">
      <path d="M0 430 H1200 M0 446 H1200"/>
    </g>
  </g>

  <g id="title-block">
    <text x="60" y="88" font-family="{MONO}" font-size="18" font-weight="600" fill="{CYAN}" letter-spacing="2.5">CLAUDE SKILL · INSPIRED BY ASD-STE100</text>
    <text x="56" y="152" font-family="{SANS}" font-size="62" font-weight="800" fill="{INK}" letter-spacing="-1">Simplified</text>
    <text x="56" y="214" font-family="{SANS}" font-size="62" font-weight="800" fill="{INK}" letter-spacing="-1">Prompt</text>
    <text x="56" y="276" font-family="{SANS}" font-size="62" font-weight="800" fill="{LIME}" letter-spacing="-1">English</text>
    <text x="60" y="326" font-family="{SANS}" font-size="24" fill="{INK}">Aviation-grade prompts for AI agents.</text>
    <text x="60" y="358" font-family="{SANS}" font-size="24" fill="{MUT}">About a third fewer tokens, same behavior.</text>
    {mono_runs(60, 410, 18, [(LIME, f"−{abs(round(D['final']['saving']))}%", "700"), (MUT, " tokens  "), (CYAN, f"{D['final']['fidelity']:.2f}", "700"), (MUT, " fidelity  "), (INK, "20", "700"), (MUT, "-prompt benchmark")])}
  </g>

  <g id="source-card">
    <rect x="652" y="34" width="500" height="150" rx="16" fill="#120f1f" stroke="#ff5a3c55"/>
    <text x="676" y="66" font-family="{MONO}" font-size="16" font-weight="700" fill="{CORAL}" letter-spacing="1.5">SOURCE PROMPT</text>
    <text x="1128" y="66" text-anchor="end" font-family="{MONO}" font-size="16" font-weight="700" fill="{CORAL}">{ex["t0"]} tokens</text>
    {"".join(f'<text x="676" y="{96 + i*22}" font-family="{MONO}" font-size="15" fill="#a99a9a">{E(l)}</text>' for i, l in enumerate(src_lines))}
  </g>

  <g id="spe-card">
    <rect x="590" y="150" width="554" height="290" rx="18" fill="{PANEL}" stroke="{LIME}" stroke-opacity=".55" stroke-width="1.5"/>
    <text x="614" y="188" font-family="{MONO}" font-size="16" font-weight="700" fill="{LIME}" letter-spacing="1.5">SPE CHECKLIST</text>
    <text x="1120" y="188" text-anchor="end" font-family="{MONO}" font-size="16" font-weight="700" fill="{LIME}">{ex["t1"]} tokens · −{pct}%</text>
    <path d="M614 200 H1120" stroke="#22305e"/>
    <rect x="614" y="418" width="{bar_w}" height="8" rx="4" fill="{CORAL}" fill-opacity=".35"/>
  </g>
  {"".join(row_svg)}
  <g id="meter"><rect x="614" y="418" width="{round(bar_w * ex["t1"] / ex["t0"])}" height="8" rx="4" fill="{LIME}"/></g>
</svg>
'''
(OUT / "hero.svg").write_text(hero)

motion = {
    "width": 1200, "fps": 30, "duration": 7.0, "colors": 256, "dither": "none",
    "clip_to_base_alpha": True, "max_size_mb": 2.0,
    # reveals are drawn before layers, in list order: card first, then the meter on top of it
    "reveals": [{"id": "spe-card", "axis": "y", "start": 0.5, "end": 1.3, "exit": {"start": 6.3, "end": 6.95}},
                {"id": "meter", "axis": "x", "start": 3.3, "end": 4.3, "exit": {"start": 6.3, "end": 6.95}}],
    "layers": [{"id": f"row-{i+1}", "enter": {"start": 1.2 + i * 0.22, "end": 1.95 + i * 0.22, "from": [-22, 0]}, "exit": {"start": 6.3, "end": 6.95, "to": [0, 0]}} for i in range(len(rows))],
}
(OUT / "hero-motion.json").write_text(json.dumps(motion, indent=2))

# ---------------------------------------------------------------- results board
its = D["iterations"]
W, H = 1200, 600
cx, cy, cw, ch = 56, 150, 690, 400  # chart panel
pl, pr, pt, pb = 96, 24, 88, 52
lo, hi = -150, 50
y = lambda v: cy + pt + (hi - v) * (ch - pt - pb) / (hi - lo)
bw = (cw - pl - pr) / len(its)
kept = lambda d: d["decision"].startswith(("keep", "baseline"))
bars, grid = [], []
for v in (-150, -100, -50, 0, 50):
    grid.append(f'<path d="M{cx+pl} {y(v):.1f} H{cx+cw-pr}" stroke="{"#4a5890" if v == 0 else "#1a2550"}" stroke-width="{1.5 if v == 0 else 1}"/>'
                f'<text x="{cx+pl-12}" y="{y(v)+6:.1f}" text-anchor="end" font-family="{MONO}" font-size="18" fill="{MUT}">{"+" if v > 0 else ""}{v}%</text>')
for i, d in enumerate(its):
    v = d["saving"]
    x = cx + pl + i * bw + bw * .17
    top, h = (y(v), y(0) - y(v)) if v >= 0 else (y(0), y(v) - y(0))
    col = LIME if v >= 0 else CORAL
    style = f'fill="{col}"' if kept(d) else f'fill="{col}" fill-opacity=".2" stroke="{col}" stroke-dasharray="3 3"'
    bars.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw*.66:.1f}" height="{max(h,1.5):.1f}" rx="3" {style}/>')
best_i = max((i for i, d in enumerate(its) if kept(d)), key=lambda i: its[i]["saving"])
tiles = [
    ("20 / 20", LIME, "prompts got shorter", "than their source"),
    (f'{D["final"]["fidelity"]:.2f}', CYAN, "of source constraints kept", "(Claude Sonnet as judge)"),
    ("0.94 = 0.94", INK, "behavior probes passed:", "original vs SPE, 17 probes"),
]
tile_svg = []
for i, (big, col, l1, l2) in enumerate(tiles):
    ty = 150 + i * 140
    tile_svg.append(f'''<g><rect x="770" y="{ty}" width="374" height="120" rx="18" fill="{PANEL}" stroke="{LINE}"/>
    <text x="796" y="{ty+58}" font-family="{SANS}" font-size="46" font-weight="800" fill="{col}" letter-spacing="-1.5">{big}</text>
    <text x="796" y="{ty+88}" font-family="{SANS}" font-size="20" fill="{INK}">{l1}</text>
    <text x="796" y="{ty+110}" font-family="{SANS}" font-size="18" fill="{MUT}">{l2}</text></g>''')
results = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="rt rd">
  <title id="rt">SPE benchmark results</title>
  <desc id="rd">Token saving rose from minus 140 percent to plus 32 percent over 21 iterations in five self-improving loops. All 20 prompts got shorter, fidelity 0.96, behavior probe pass rate 0.94 for both original and SPE prompts.</desc>
  <rect width="{W}" height="{H}" rx="28" fill="{BG}"/>
  <text x="56" y="78" font-family="{SANS}" font-size="44" font-weight="800" fill="{INK}" letter-spacing="-1.5">Measured, not claimed</text>
  <text x="58" y="116" font-family="{MONO}" font-size="18" fill="{MUT}">20 prompts · 2 runs each · Claude Sonnet · 5 self-improving loops</text>
  <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="18" fill="{PANEL}" stroke="{LINE}"/>
  <text x="{cx+28}" y="{cy+44}" font-family="{SANS}" font-size="24" font-weight="700" fill="{INK}">Token saving per iteration</text>
  <text x="{cx+cw-28}" y="{cy+46}" text-anchor="end" font-family="{SANS}" font-size="30" font-weight="800"><tspan fill="{CORAL}">−140%</tspan><tspan fill="{MUT}"> → </tspan><tspan fill="{LIME}">+{round(its[best_i]["saving"])}%</tspan></text>
  {"".join(grid)}
  {"".join(bars)}
  <text x="{cx+pl}" y="{cy+ch-18}" font-family="{MONO}" font-size="18" fill="{MUT}">v0.1</text>
  <text x="{cx+cw-pr}" y="{cy+ch-18}" text-anchor="end" font-family="{MONO}" font-size="18" fill="{MUT}">final</text>
  {"".join(tile_svg)}
</svg>
'''
(OUT / "results.svg").write_text(results)

# ---------------------------------------------------------------- workflow
st = [
    ("01", LIME, "Write in SPE", [(LIME, "GOAL"), (INK, " · summarize meeting")], [(LIME, "INPUT"), (INK, " · transcript")]),
    ("02", CYAN, "Lint vs source", [(CORAL, "REPEAT"), (INK, " INPUT = GOAL")], [(CORAL, "BUDGET"), (INK, " 96 > 57 tokens")]),
    ("03", "#ffb21e", "Fix, max 2×", [(LIME, "GOAL"), (INK, " · summarize meeting")], [(LIME, "errors=0"), (INK, " within budget")]),
]
cards = []
for i, (no, col, name, l1, l2) in enumerate(st):
    x = 56 + i * 372
    spans = lambda parts: "".join(f'<tspan fill="{c}">{E(t)}</tspan>' for c, t in parts)
    cards.append(f'''<g><rect x="{x}" y="96" width="344" height="196" rx="18" fill="{PANEL}" stroke="{LINE}"/>
    <rect x="{x+24}" y="120" width="46" height="30" rx="8" fill="{col}"/><text x="{x+47}" y="141" text-anchor="middle" font-family="{MONO}" font-size="18" font-weight="700" fill="{BG}">{no}</text>
    <text x="{x+86}" y="143" font-family="{SANS}" font-size="26" font-weight="700" fill="{INK}">{name}</text>
    <rect x="{x+24}" y="172" width="296" height="96" rx="12" fill="{BG}"/>
    <text x="{x+40}" y="210" font-family="{MONO}" font-size="18">{spans(l1)}</text>
    <text x="{x+40}" y="246" font-family="{MONO}" font-size="18">{spans(l2)}</text></g>''')
workflow = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="350" viewBox="0 0 1200 350" role="img" aria-labelledby="wt wd">
  <title id="wt">How SPE works</title>
  <desc id="wd">Three steps: write the prompt in SPE, lint it against the source prompt, then send the errors back to the model and fix them, at most twice.</desc>
  <rect width="1200" height="350" rx="28" fill="{BG}"/>
  <text x="56" y="62" font-family="{SANS}" font-size="30" font-weight="800" fill="{INK}" letter-spacing="-1">Rules plus a linter loop</text>
  <text x="1144" y="62" text-anchor="end" font-family="{MONO}" font-size="18" fill="{MUT}">benchmark 76 → 82 after adding the fix loop</text>
  <path d="M400 194 H428 M772 194 H800" stroke="{MUT}" stroke-width="2.5"/>
  <path d="M422 187 L430 194 L422 201 M794 187 L802 194 L794 201" fill="none" stroke="{MUT}" stroke-width="2.5"/>
  <path d="M972 292 V320 H600 V296" fill="none" stroke="#ffb21e" stroke-width="2" stroke-dasharray="6 5"/>
  <path d="M593 303 L600 293 L607 303" fill="none" stroke="#ffb21e" stroke-width="2"/>
  {"".join(cards)}
</svg>
'''
(OUT / "workflow.svg").write_text(workflow)
print("wrote hero.svg results.svg workflow.svg hero-motion.json")
