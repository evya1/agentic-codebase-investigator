# Assets

Every visual here is generated from a committed source or a saved result. Regenerate rather than edit by hand.

| Path | What it shows | Source and how to regenerate |
|---|---|---|
| `demo/offline-demo-{light,dark}.svg` | README demo card | `uv run python -m codebase_investigator demo`, then `uv run python scripts/render_demo_card.py`; every text on the card comes from the demo's `result.json` |
| `demo/offline-demo.txt` | Verbatim stdout and stderr of `uv run python -m codebase_investigator demo` at `ca79c35` | Rerun the command |
| `charts/context-size-{light,dark}.svg` | Retrieved-context comparison | `uv run python scripts/measure_context.py`, then `uv run python scripts/render_context_chart.py` |
| `charts/*.png` | Legacy charts from the 2026-06-22 `main.py` run | Historical, not used as evidence; see [`charts/README.md`](charts/README.md) |
| `diagrams/architecture.md` | Mermaid diagrams of the *target* codebase | Written by `main.py` from the Graphify graph |
| `social/social-preview.png` | GitHub social preview (1280 × 640) | Edit `social/social-preview.svg`, then render it at 1280 × 640 with a headless browser (e.g. `chrome --headless=old --window-size=1280,640 --screenshot=...` on an HTML page that embeds the SVG at that size) |

Colors follow one palette: blue `#2a78d6` / `#3987e5` (light / dark) as the accent, orange and aqua for the chart's other two series, and green `#0ca30c` only for a passed check.
