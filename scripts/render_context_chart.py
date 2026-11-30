"""Render the retrieved-context chart from measure_context.py output.

Writes light and dark SVG variants for a README ``<picture>`` element.
Usage: uv run python scripts/render_context_chart.py
Input:  artifacts/evaluations/context-size/results.json
Output: assets/charts/context-size-{light,dark}.svg
"""

from __future__ import annotations

import json
from pathlib import Path

RESULTS = Path("artifacts/evaluations/context-size/results.json")
OUT_DIR = Path("assets/charts")
THEMES = {
    "light": {"surface": "#fcfcfb", "ink": "#0b0b0b", "muted": "#52514e", "grid": "#e4e3df",
              "source file": "#2a78d6", "graph entities and edges": "#eb6834",
              "vault note": "#1baf7a"},
    "dark": {"surface": "#1a1a19", "ink": "#f0efec", "muted": "#c3c2b7", "grid": "#3a3936",
             "source file": "#3987e5", "graph entities and edges": "#d95926",
             "vault note": "#199e70"},
}
LEGEND = [("source file", "Source files"), ("graph entities and edges", "Graph entities + edges"),
          ("vault note", "Obsidian vault notes")]
ROWS = [("naive", "Naive"), ("graph_guided", "Graph-guided")]
WIDTH, LEFT, RIGHT, AXIS_MAX = 640, 132, 72, 1600
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def _x(tokens: float) -> float:
    return LEFT + tokens / AXIS_MAX * (WIDTH - LEFT - RIGHT)


def _segment(x0: float, x1: float, y: float, color: str, last: bool) -> str:
    """A bar segment; only the final segment gets a rounded data-end."""
    if not last:
        return f'<rect x="{x0:.1f}" y="{y}" width="{x1 - x0:.1f}" height="30" fill="{color}"/>'
    r = min(4.0, (x1 - x0) / 2)
    return (f'<path d="M{x0:.1f},{y} H{x1 - r:.1f} Q{x1:.1f},{y} {x1:.1f},{y + r} '
            f'V{y + 30 - r} Q{x1:.1f},{y + 30} {x1 - r:.1f},{y + 30} H{x0:.1f} Z" '
            f'fill="{color}"/>')


def render(data: dict, theme: dict[str, str]) -> str:
    """Build one themed SVG string."""
    out = [f'<rect width="{WIDTH}" height="300" rx="8" fill="{theme["surface"]}"/>',
           f'<text x="20" y="34" font-size="21" font-weight="600" fill="{theme["ink"]}">'
           'Retrieved context sent to the model (tokens)</text>']
    lx = 20
    for key, label in LEGEND:
        out.append(f'<rect x="{lx}" y="52" width="14" height="14" rx="3" fill="{theme[key]}"/>')
        out.append(f'<text x="{lx + 20}" y="65" font-size="16" fill="{theme["muted"]}">{label}</text>')
        lx += 44 + len(label) * 9
    for tick in range(0, AXIS_MAX + 1, 500):
        x = _x(tick)
        out.append(f'<line x1="{x:.1f}" y1="92" x2="{x:.1f}" y2="248" stroke="{theme["grid"]}"/>')
        out.append(f'<text x="{x:.1f}" y="270" font-size="15" text-anchor="middle" '
                   f'fill="{theme["muted"]}">{tick:,}</text>')
    for row, (mode, label) in enumerate(ROWS):
        y = 110 + row * 70
        strategy = data["strategies"][mode]
        out.append(f'<text x="{LEFT - 12}" y="{y + 21}" font-size="18" text-anchor="end" '
                   f'fill="{theme["ink"]}">{label}</text>')
        start, sections, narrow = 0, strategy["sections"], []
        for i, section in enumerate(sections):
            x0, x1 = _x(start) + (2 if i else 0), _x(start + section["tokens"])
            out.append(_segment(x0, x1, y, theme[section["kind"]], i == len(sections) - 1))
            text = f'{section["name"]} · {section["tokens"]:,}'
            if x1 - x0 > 40:
                out.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{y + 52}" font-size="15" '
                           f'text-anchor="middle" fill="{theme["muted"]}">{text}</text>')
            else:
                narrow.append(text)
            start += section["tokens"]
        if narrow:  # segments too thin to label: one combined label under the bar
            out.append(f'<text x="{LEFT}" y="{y + 52}" font-size="15" '
                       f'fill="{theme["muted"]}">{", ".join(narrow)}</text>')
        out.append(f'<text x="{_x(start) + 8:.1f}" y="{y + 21}" font-size="19" font-weight="600" '
                   f'fill="{theme["ink"]}">{strategy["retrieved_context_tokens"]:,}</text>')
    out.append(f'<text x="20" y="292" font-size="13" fill="{theme["muted"]}">'
               f'measured {data["measured_at"]} · commit {data["repo_commit"]} · '
               f'{data["tokenizer"]} · no model call</text>')
    body = "\n  ".join(out)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="300" '
            f'viewBox="0 0 {WIDTH} 300" '
            f'font-family="{FONT}" role="img">\n  {body}\n</svg>\n')


def main() -> None:
    """Render both themes."""
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (OUT_DIR / f"context-size-{name}.svg").write_text(render(data, theme), encoding="utf-8")
        print(OUT_DIR / f"context-size-{name}.svg")


if __name__ == "__main__":
    main()
