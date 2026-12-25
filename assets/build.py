#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "brotli"]
# ///
"""Draws the README's headings, tech badges, project icons and project titles as SVGs for light and dark mode.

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
    "light": {"card": "#ffffff", "edge": "#171717"},
    "dark": {"card": "#171717", "edge": "#fafaf8"},
}

HEADINGS = ["What I’m Building", "My Tech Stack", "More About Me"]

BADGES = [
    "Python", "TypeScript", "JavaScript", "Rust", "Java",
    "React", "TanStack Start", "Tailwind CSS", "Spring", "Quarkus", "Tauri", "Ratatui", "Rich",
    "Supabase", "Postgres", "Vercel", "AWS", "Docker", "Grafana", "Tableau",
]  # fmt: skip

# name: (size of the drawing, drawing). Backgrounds are square: the card clips them to its corners.
LOGOS = {
    "indexed": (32, '<g shape-rendering="crispEdges"><rect width="32" height="32" fill="#0B0D10"/><path d="M6 6h9v2h-9zM6 8h2v7h-2zM17 24h9v2h-9zM24 17h2v7h-2z" fill="#F2F4F6"/><rect x="14" y="14" width="4" height="4" fill="#2340FF"/></g>'),
    "shards": (72, '<rect width="72" height="72" fill="#171614"/><g transform="translate(13.5 15.2) scale(.4167)" fill="none" stroke-width="3.6" stroke-linejoin="round"><path d="M70 2L73.5 13.2Q67.6 31.2 82.8 42.6L92 72L12 96L26 44L70 2Z" stroke="#ECE9E3"/><path d="M85.9 9.3Q80 27.3 95.2 38.7L100.6 19.2Z" stroke="#E8622C"/></g>'),
    "vibe": (96, '<rect width="96" height="96" fill="#D4FF00"/><path d="M16 26H32L40 48L48 26H64L48 70H32Z" fill="#0A0A0C"/><rect x="68" y="58" width="14" height="12" fill="#0A0A0C"/>'),
}  # fmt: skip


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
    bold, code = Face(sans, 600), Face(mono, 500)

    def save(name: str, theme: str, content: str) -> None:
        (OUT / f"{name}-{theme}.svg").write_text(content, encoding="utf-8")

    for theme, c in THEMES.items():
        for text in HEADINGS:
            w = round(code.width(text, 16) + 28)
            body = box(w, 36, 6, c, 3) + code.path(text, 14, 23.5, 16, c["edge"])
            save(f"heading-{slug(text)}", theme, svg(w + 3, 39, text, body))

        for text in BADGES:
            w = round(bold.width(text, 12) + 24)
            body = box(w, 28, 6, c) + bold.path(text, 12, 18.3, 12, c["edge"])
            save(f"badge-{slug(text)}", theme, svg(w, 28, text, body))

        for name, (grid, logo) in LOGOS.items():
            # edge to edge: the logo fills the card up to its border
            body = '<clipPath id="c"><rect x="1" y="1" width="46" height="46" rx="9"/></clipPath>'
            body += box(48, 48, 10, c, 3)
            body += f'<g clip-path="url(#c)"><g transform="translate(2 2) scale({44 / grid:g})">{logo}</g></g>'
            body += f'<rect x="1" y="1" width="46" height="46" rx="9" fill="none" stroke="{c["edge"]}" stroke-width="2"/>'
            save(f"icon-{name}", theme, svg(51, 51, f"{name} icon", body))

            w = round(bold.width(name, 16) + 24)
            body = box(w, 32, 6, c, 3) + bold.path(name, 12, 21, 16, c["edge"])
            save(f"title-{name}", theme, svg(w + 3, 35, name, body))


if __name__ == "__main__":
    main()
