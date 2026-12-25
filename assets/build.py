#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "brotli"]
# ///
"""Draws the README's headings, project cards and tech badges as SVGs, each for light and dark mode.

GitHub strips CSS from READMEs, so the look has to live in images. Text becomes outlines, so no font is needed
to view them. Change the copy below, then run `uv run assets/build.py` (or `pip install fonttools brotli`
and `python assets/build.py`). The banner is not here: zuendorf.me serves it.
"""
import io
import re
import tarfile
import urllib.request
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = Path(__file__).parent
GEIST = "https://registry.npmjs.org/geist/-/geist-1.10.0.tgz"

THEMES = {
    "light": {"card": "#ffffff", "edge": "#171717", "soft": "#5c5c5c"},
    "dark": {"card": "#171717", "edge": "#fafaf8", "soft": "#b4b4ae"},
}

HEADINGS = ["What I’m Building", "My Tech Stack", "More About Me"]

BADGES = [
    "Python", "TypeScript", "JavaScript", "Rust", "Java",
    "React", "TanStack Start", "Tailwind CSS", "Spring", "Quarkus", "Tauri", "Ratatui", "Rich",
    "Supabase", "Postgres", "Vercel", "AWS", "Docker", "Grafana", "Tableau",
]  # fmt: skip

CARDS = [
    {
        "name": "indexed",
        "text": "Index code, docs, tickets and wikis on your own machine, and let agents search them all.",
        "stack": "Python, Rich, MCP",
        "dot": "#3572a5",
        "logo": (32, '<g shape-rendering="crispEdges"><rect width="32" height="32" fill="#0B0D10"/><path d="M6 6h9v2h-9zM6 8h2v7h-2zM17 24h9v2h-9zM24 17h2v7h-2z" fill="#F2F4F6"/><rect x="14" y="14" width="4" height="4" fill="#2340FF"/></g>'),
    },
    {
        "name": "shards",
        "text": "Structure and orchestrate shared work for humans and agents: tasks, memories, scratchpads and notes, backed by a Markdown vault.",
        "stack": "Rust, Tauri, Ratatui",
        "dot": "#dea584",
        "logo": (72, '<rect x=".5" y=".5" width="71" height="71" rx="16" fill="#171614" stroke="#3A3733"/><g transform="translate(13.5 15.2) scale(.4167)" fill="none" stroke-width="3.6" stroke-linejoin="round"><path d="M70 2L73.5 13.2Q67.6 31.2 82.8 42.6L92 72L12 96L26 44L70 2Z" stroke="#ECE9E3"/><path d="M85.9 9.3Q80 27.3 95.2 38.7L100.6 19.2Z" stroke="#E8622C"/></g>'),
    },
    {
        "name": "vibe",
        "text": "Simple, effective vibe coding with spec and flow frameworks and config tooling, as skills, CLI and MCP.",
        "stack": "Rust, clap, MCP",
        "dot": "#dea584",
        "logo": (96, '<rect width="96" height="96" rx="14" fill="#0A0A0C"/><path d="M16 26H32L40 48L48 26H64L48 70H32Z" fill="#D4FF00"/><rect x="68" y="58" width="14" height="12" fill="#F2F2EE"/>'),
    },
]  # fmt: skip


class Face:
    """One font at one weight, turned into SVG paths."""

    def __init__(self, data: bytes, weight: int):
        self.font = instancer.instantiateVariableFont(TTFont(io.BytesIO(data)), {"wght": weight})
        self.glyphs, self.cmap = self.font.getGlyphSet(), self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm

    def width(self, text: str, size: float) -> float:
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.upm

    def path(self, text: str, x: float, y: float, size: float, fill: str) -> str:
        k, pen = size / self.upm, SVGPathPen(self.glyphs, lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for c in text:
            glyph = self.glyphs[self.cmap[ord(c)]]
            glyph.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += glyph.width * k
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'

    def wrap(self, text: str, size: float, width: float) -> list[str]:
        lines = [""]
        for word in text.split():
            longer = f"{lines[-1]} {word}".strip()
            if self.width(longer, size) <= width:
                lines[-1] = longer
            else:
                lines.append(word)
        return lines


def svg(w: float, h: float, label: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}" '
        f'role="img" aria-label="{escape(label)}">{body}</svg>\n'
    )


def box(w: float, h: float, r: float, c: dict, shadow: int = 0) -> str:
    """A 2px-bordered box with an optional hard shadow. w and h are the outer size of the box."""
    rect = f'width="{w - 2:g}" height="{h - 2:g}" rx="{r - 1:g}" stroke="{c["edge"]}" stroke-width="2"'
    back = f'<rect x="{1 + shadow}" y="{1 + shadow}" {rect} fill="{c["edge"]}"/>' if shadow else ""
    return f'{back}<rect x="1" y="1" {rect} fill="{c["card"]}"/>'


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("’", "")).strip("-")


def main() -> None:
    with urllib.request.urlopen(GEIST) as res, tarfile.open(fileobj=io.BytesIO(res.read())) as tar:
        sans = tar.extractfile("package/dist/fonts/geist-sans/Geist-Variable.ttf").read()
        mono = tar.extractfile("package/dist/fonts/geist-mono/GeistMono-Variable.ttf").read()
    regular, bold, code = Face(sans, 400), Face(sans, 600), Face(mono, 500)

    def save(name: str, theme: str, content: str) -> None:
        (OUT / f"{name}-{theme}.svg").write_text(content, encoding="utf-8")

    width, pad = 232, 16
    wrapped = {c["name"]: regular.wrap(c["text"], 15, width - 2 * pad - 4) for c in CARDS}
    rows = max(map(len, wrapped.values()))  # every card is as tall as the longest one

    for theme, c in THEMES.items():
        for text in HEADINGS:
            w = round(code.width(text, 16) + 28)
            body = box(w, 36, 6, c, 3) + code.path(text, 14, 23.5, 16, c["edge"])
            save(f"heading-{slug(text)}", theme, svg(w + 3, 39, text, body))

        for text in BADGES:
            w = round(bold.width(text, 12) + 24)
            body = box(w, 28, 6, c) + bold.path(text, 12, 18.3, 12, c["edge"])
            save(f"badge-{slug(text)}", theme, svg(w, 28, text, body))

        for card in CARDS:
            grid, logo = card["logo"]
            name, lines, stack = card["name"], wrapped[card["name"]], card["stack"]
            h = 176 + rows * 22.5
            mid = lambda face, text, size: (width - face.width(text, size)) / 2  # noqa: E731
            body = box(width, h, 12, c, 4)
            body += f'<g transform="translate({width / 2 - 36:g} 26) scale({72 / grid:g})">{logo}</g>'
            body += bold.path(name, mid(bold, name, 18), 126, 18, c["edge"])
            for i, line in enumerate(lines):
                body += regular.path(line, mid(regular, line, 15), 154 + i * 22.5, 15, c["edge"])
            left = (width - regular.width(stack, 14) - 18) / 2
            body += f'<circle cx="{left + 6:g}" cy="{h - 23:g}" r="6" fill="{card["dot"]}"/>'
            body += regular.path(stack, left + 18, h - 18, 14, c["soft"])
            label = f"{name}: {card['text']} Built with {stack}."
            save(f"card-{name}", theme, svg(width + 4, h + 4, label, body))


if __name__ == "__main__":
    main()
