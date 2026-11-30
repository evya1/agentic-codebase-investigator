"""Render the README demo card from an offline-demo ``result.json``.

Every text on the card is copied from the result file (bug report, suspects,
root cause, diff, verification command and exit code); only layout is added.

Usage:
  uv run python -m codebase_investigator demo
  uv run python scripts/render_demo_card.py [path/to/result.json]
Output: assets/demo/offline-demo-{light,dark}.svg
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from datetime import UTC, datetime
from html import escape
from pathlib import Path

DEFAULT_RESULT = Path("demo-output/runs/phase7-investigation/result.json")
OUT_DIR = Path("assets/demo")
WIDTH, PAD = 600, 24
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
THEMES = {
    "light": {"surface": "#fcfcfb", "ink": "#0b0b0b", "muted": "#52514e", "rule": "#e1e0d9",
              "accent": "#2a78d6", "good": "#0a7d0a", "add": "#e3f4e3", "del": "#fbe6e6"},
    "dark": {"surface": "#1a1a19", "ink": "#f0efec", "muted": "#c3c2b7", "rule": "#2c2c2a",
             "accent": "#3987e5", "good": "#0ca30c", "add": "#16341a", "del": "#3d1c1c"},
}


def _text(x: float, y: float, value: str, size: int, fill: str, **attrs: str) -> str:
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}"{extra}>{escape(value)}</text>'


def _rows(result: dict) -> list[tuple[str, list[tuple[str, str]]]]:
    """(label, [(style, line), ...]) rows; style is prose, mono, add, del or good."""
    tests = result["test_results"]
    command = " ".join(f'"{p}"' if " " in p else p for p in tests["command"])
    diff = [ln for ln in result["fix_diff"].splitlines()
            if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    suspects = ", ".join(f'{s["file_path"]}:{s["line_start"]}-{s["line_end"]}'
                         for s in result["suspects"])
    status = "passed" if tests["passed"] else "failed"
    return [
        ("BUG REPORT", [("prose", ln) for ln in textwrap.wrap(result["original_problem"], 64)]),
        ("SELECTED", [("mono", f'{suspects}  ({result["files_read"]} file read)')]),
        ("ROOT CAUSE", [("prose", ln) for ln in textwrap.wrap(result["root_cause"], 64)]),
        ("PATCH", [("del" if ln.startswith("-") else "add", ln) for ln in diff]),
        ("VERIFIED", [("mono", ln) for ln in textwrap.wrap(f"$ {command}", 56)]
         + [("good", f'{status} · exit {tests["returncode"]} · verify runs: '
                     f'{result["iterations"]}')]),
    ]


def render(result: dict, theme: dict[str, str], stamp: str) -> str:
    """Build one themed SVG card (single column, so it stays legible on phones)."""
    body = [_text(PAD, 40, "Offline demo", 24, theme["ink"], font_weight="600"),
            _text(178, 40, "uv run python -m codebase_investigator demo", 14, theme["muted"], font_family=MONO),
            _text(PAD, 66, "Real LangGraph workflow · scripted model responses · no API key",
                  15, theme["muted"])]
    y = 86
    for label, lines in _rows(result):
        body.append(f'<line x1="{PAD}" y1="{y}" x2="{WIDTH - PAD}" y2="{y}" '
                    f'stroke="{theme["rule"]}"/>')
        y += 26
        body.append(_text(PAD, y, label, 13, theme["accent"], font_weight="700",
                          letter_spacing="0.8"))
        y += 27
        for style, line in lines:
            if style in ("add", "del"):
                body.append(f'<rect x="{PAD - 6}" y="{y - 18}" width="{WIDTH - 2 * PAD + 12}" '
                            f'height="25" rx="3" fill="{theme[style]}"/>')
            font = SANS if style in ("prose", "good") else MONO
            size = 18 if font == SANS else 16
            fill = theme["good"] if style == "good" else theme["ink"]
            text = ("✓ " + line) if style == "good" else line.replace(" ", "\u00a0")
            weight = "600" if style == "good" else "400"
            body.append(_text(PAD, y, text, size, fill, font_family=font, font_weight=weight))
            y += 26
        y += 4
    body.append(f'<line x1="{PAD}" y1="{y}" x2="{WIDTH - PAD}" y2="{y}" stroke="{theme["rule"]}"/>')
    target = f'andela/buggy-python@{result["target_commit"][:7]}'
    body.append(_text(PAD, y + 26, f"{target} · patched in a work copy · {stamp}", 13,
                      theme["muted"]))
    height = y + 42
    inner = "\n  ".join(body)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" font-family="{SANS}" role="img">\n'
            f'  <rect width="{WIDTH}" height="{height}" rx="10" fill="{theme["surface"]}"/>\n'
            f'  {inner}\n</svg>\n')


def main() -> None:
    """Render both themes from the given (or default) result file."""
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RESULT
    result = json.loads(path.read_text(encoding="utf-8"))
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True, check=False).stdout.strip() or "unknown"
    stamp = f"run {datetime.now(UTC):%Y-%m-%d} at {commit}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        out = OUT_DIR / f"offline-demo-{name}.svg"
        out.write_text(render(result, theme, stamp), encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
