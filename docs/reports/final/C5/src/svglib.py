"""Tiny SVG helpers for the chapter-5 diagrams (copied from ch4/src/svglib.py)."""
from __future__ import annotations

import html
import subprocess

FONT = "Liberation Sans, DejaVu Sans, Arial, sans-serif"
COL = {
    "http": "#1f5fbf",
    "jdbc": "#2e7d32",
    "amqp": "#d35400",
    "ssh": "#7b3fa0",
    "ext": "#555555",
}


class Svg:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.items: list[str] = []
        self.labels: list[str] = []

    # ---------- primitives ----------
    def rect(self, x, y, w, h, fill="#fff", stroke="#333", sw=2, rx=8, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>'
        )

    def text(self, x, y, s, size=20, weight="normal", fill="#111", anchor="middle",
             italic=False, top=False, bg=None):
        st = ' font-style="italic"' if italic else ""
        t = (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
             f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{st}>'
             f'{html.escape(s)}</text>')
        if bg:
            wpx = len(s) * size * 0.52 + 10
            x0 = x - wpx / 2 if anchor == "middle" else (x - 5 if anchor == "start" else x - wpx + 5)
            t = (f'<rect x="{x0:.0f}" y="{y - size * 0.85:.0f}" width="{wpx:.0f}" '
                 f'height="{size * 1.15:.0f}" fill="{bg}" opacity="0.92"/>') + t
        (self.labels if top else self.items).append(t)

    def group(self, x, y, w, h, label, color, fill):
        self.rect(x, y, w, h, fill=fill, stroke=color, sw=2.5, rx=12, dash="10 6")
        self.text(x + 16, y + 30, label, size=21, weight="bold", fill=color, anchor="start")

    def box(self, x, y, w, h, title, lines=(), color="#1f5fbf", fill="#ffffff", tsize=21, lsize=17):
        self.rect(x, y, w, h, fill=fill, stroke=color, sw=2.2, rx=8)
        self.rect(x, y, w, 8, fill=color, stroke=color, sw=0, rx=4)
        n = 1 + len(lines)
        step = lsize + 6
        y0 = y + h / 2 - (n - 1) * step / 2 + tsize * 0.35
        self.text(x + w / 2, y0, title, size=tsize, weight="bold")
        for i, ln in enumerate(lines):
            self.text(x + w / 2, y0 + (i + 1) * step, ln, size=lsize, fill="#333")

    def db(self, x, y, w, h, title, lines=(), color="#2e7d32", tsize=19, lsize=16):
        e = 14
        self.items.append(
            f'<path d="M{x},{y + e} A{w / 2},{e} 0 0,1 {x + w},{y + e} L{x + w},{y + h - e} '
            f'A{w / 2},{e} 0 0,1 {x},{y + h - e} Z" fill="#f3fbf3" stroke="{color}" stroke-width="2.2"/>'
        )
        self.items.append(
            f'<path d="M{x},{y + e} A{w / 2},{e} 0 0,0 {x + w},{y + e}" fill="none" '
            f'stroke="{color}" stroke-width="2.2"/>'
        )
        n = 1 + len(lines)
        step = lsize + 5
        y0 = y + h / 2 + 8 - (n - 1) * step / 2 + tsize * 0.35
        self.text(x + w / 2, y0, title, size=tsize, weight="bold")
        for i, ln in enumerate(lines):
            self.text(x + w / 2, y0 + (i + 1) * step, ln, size=lsize, fill="#333")

    def actor(self, cx, y, label, color="#333"):
        self.items.append(f'<circle cx="{cx}" cy="{y + 14}" r="13" fill="#fff" stroke="{color}" stroke-width="2.5"/>')
        self.items.append(
            f'<path d="M{cx},{y + 27} L{cx},{y + 58} M{cx - 20},{y + 38} L{cx + 20},{y + 38} '
            f'M{cx},{y + 58} L{cx - 16},{y + 82} M{cx},{y + 58} L{cx + 16},{y + 82}" '
            f'stroke="{color}" stroke-width="2.5" fill="none"/>'
        )
        self.text(cx, y + 106, label, size=18)

    def line(self, pts, kind="http", dash=None, arrow_end=True, arrow_start=False, sw=2.4):
        c = COL[kind]
        p = " ".join(f"{x},{y}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#a_{kind})"' if arrow_end else ""
        ms = f' marker-start="url(#s_{kind})"' if arrow_start else ""
        self.items.append(
            f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="{sw}" '
            f'stroke-linejoin="round"{d}{me}{ms}/>'
        )

    def label(self, x, y, s, kind="http", size=16, anchor="middle"):
        self.text(x, y, s, size=size, fill=COL[kind], anchor=anchor, top=True, bg="#ffffff", italic=True)

    # ---------- output ----------
    def svg(self) -> str:
        defs = ["<defs>"]
        for k, c in COL.items():
            defs.append(
                f'<marker id="a_{k}" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="9" '
                f'markerHeight="9" orient="auto"><path d="M0,0 L12,6 L0,12 Z" fill="{c}"/></marker>'
            )
            defs.append(
                f'<marker id="s_{k}" viewBox="0 0 12 12" refX="1" refY="6" markerWidth="9" '
                f'markerHeight="9" orient="auto"><path d="M12,0 L0,6 L12,12 Z" fill="{c}"/></marker>'
            )
        defs.append("</defs>")
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}"><rect width="100%" height="100%" fill="#fff"/>'
            + "".join(defs) + "".join(self.items) + "".join(self.labels) + "</svg>"
        )

    def save(self, svg_path: str, png_path: str | None = None):
        if png_path is None:
            svg_file = svg_path + ".svg"
            png_file = svg_path + ".png"
        else:
            svg_file = svg_path
            png_file = png_path
        open(svg_file, "w", encoding="utf-8").write(self.svg())
        subprocess.run(["magick", "-density", "144", svg_file, png_file], check=True)
