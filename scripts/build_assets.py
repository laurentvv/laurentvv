# /// script
# requires-python = ">=3.11"
# dependencies = ["uharfbuzz>=0.45", "fonttools>=4.55"]
# ///
"""Build the profile README visuals (light and dark) into assets/.

Text is converted to outlines, so every visitor sees the same lettering without a web font.
Usage: uv run --no-project scripts/build_assets.py
The font is Bahnschrift, shipped with Windows. Set PROFILE_FONT to use another variable font.
"""
import os
from html import escape
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

OUT = Path(__file__).resolve().parent.parent / "assets"
FONT = os.environ.get("PROFILE_FONT") or str(Path(os.environ.get("WINDIR", "")) / "Fonts" / "bahnschrift.ttf")
FACE = hb.Face(hb.Blob.from_file_path(FONT))

THEMES = {
    "dark": dict(ink="#e9eef3", soft="#a3afbb", panel="#171e27", edge="#35414e", recess="#0a0e13",
                 metal="#232d38", blue="#5aa2ee", amber="#e3ab35", green="#45bd91"),
    "light": dict(ink="#17202a", soft="#52606d", panel="#f4f6f9", edge="#c0cad4", recess="#d5dde5",
                  metal="#e6ebf0", blue="#1f6fc4", amber="#986000", green="#0f7a56"),
}


def shape(text, size, wght, wdth):
    font = hb.Font(FACE)
    font.set_variations({"wght": wght, "wdth": wdth})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf)
    return font, buf, size / FACE.upem


def width(text, size, wght=400, wdth=100):
    _, buf, k = shape(text, size, wght, wdth)
    return sum(p.x_advance for p in buf.glyph_positions) * k


class Svg:
    def __init__(self, w, h, title, theme):
        self.w, self.h, self.title, self.c, self.body = w, h, title, THEMES[theme], []

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, text, size, fill="ink", wght=400, wdth=100, anchor="start"):
        font, buf, k = shape(text, size, wght, wdth)
        total = sum(p.x_advance for p in buf.glyph_positions) * k
        x -= {"start": 0, "middle": total / 2, "end": total}[anchor]
        assert x >= 0 and x + total <= self.w, f"text overflows the canvas: {text!r}"
        pen = SVGPathPen(None, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            font.draw_glyph_with_pen(info.codepoint, TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, y)))
            x += pos.x_advance * k
        self.add(f'<path fill="{self.c[fill]}" d="{pen.getCommands()}"/>')

    def para(self, x, y, text, size, max_w, lead, fill="soft", wght=400):
        line = ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if width(trial, size, wght) > max_w:
                self.text(x, y, line, size, fill, wght)
                line, y = word, y + lead
            else:
                line = trial
        self.text(x, y, line, size, fill, wght)
        return y

    def rect(self, x, y, w, h, fill="none", stroke=None, r=0, sw=1, extra=""):
        s = f' stroke="{self.c[stroke]}" stroke-width="{sw}"' if stroke else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{self.c.get(fill, fill)}"{s}{extra}/>')

    def path(self, d, stroke, sw=2, extra=""):
        self.add(f'<path d="{d}" fill="none" stroke="{self.c[stroke]}" stroke-width="{sw}" '
                 f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')

    def dot(self, x, y, r, fill, stroke=None, sw=2):
        s = f' stroke="{self.c[stroke]}" stroke-width="{sw}"' if stroke else ""
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{self.c.get(fill, fill)}"{s}/>')

    def save(self, name):
        t = escape(self.title, quote=True)
        (OUT / name).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
            f'height="{self.h}" role="img" aria-label="{t}">\n<title>{t}</title>\n' + "\n".join(self.body) + "\n</svg>\n",
            encoding="utf-8", newline="\n")


# --- Header: a rack whose cable colours name the three kinds of work -----------------------------

DOMAINS = [("Agent tooling", "MCP servers and skills", "blue"),
           ("Windows tools", "Native Rust applications", "amber"),
           ("Local AI", "Vulkan and GGUF, no cloud", "green")]


def rack(s, x, y, w):
    """Front elevation: one patch panel over three units, joined by hanging patch cables."""
    ear, unit, gap = 18, 52, 6
    rows = [y + i * (unit + gap) for i in range(4)]
    s.rect(x - 8, y - 12, 6, 4 * unit + 3 * gap + 24, "metal", "edge", 1)
    s.rect(x + w + 2, y - 12, 6, 4 * unit + 3 * gap + 24, "metal", "edge", 1)
    for ry in rows:
        s.rect(x, ry, w, unit, "panel", "edge", 2)
        for ex in (x + ear / 2, x + w - ear / 2):
            for ey in (ry + 11, ry + unit - 11):
                s.rect(ex - 4, ey - 2.5, 8, 5, "recess", "edge", 2.5)
    # Patch panel: twelve ports, six of them in use.
    pitch, first = 24, x + w - ear - 12 * 24
    ports = [first + i * pitch for i in range(12)]
    for px in ports:
        s.rect(px + 2, rows[0] + 18, 18, 16, "recess", "edge", 2)
    # Units: what the cable colour stands for, then the port pair that takes the cables.
    for (name, detail, colour), ry in zip(DOMAINS, rows[1:]):
        s.rect(x + ear + 6, ry + 13, 4, 26, colour, r=1)
        s.text(x + ear + 20, ry + 24, name, 17, "ink", 600)
        s.text(x + ear + 20, ry + 41, detail, 13, "soft")
    # Cables: every unit takes them on the same two ports; longer runs hang further right, so none cross.
    for n, (_, _, colour) in enumerate(DOMAINS):
        ry = rows[n + 1]
        for j in range(2):
            a, b = ports[(4, 8, 10)[n] + j] + 11, ports[6 + j] + 11
            top, end = rows[0] + 26, ry + 26
            s.rect(b - 9, ry + 18, 18, 16, "recess", "edge", 2)
            turn = end - 56
            d = f"M{a} {top}V{turn}C{a} {turn + 32} {b} {end - 38} {b} {end}"
            s.add(f'<path d="{d}" fill="none" stroke="{s.c["panel"]}" stroke-width="8"/>')
            s.path(d, colour, 4)
            for px, py in ((a, top), (b, end)):
                s.rect(px - 6, py - 5, 12, 10, colour, r=1.5)


TAGLINE = "I run production infrastructure, build Rust tools for Windows, and keep AI on local hardware."


def header(theme):
    s = Svg(846, 270, "laurentvv, senior systems and network administrator. "
            "Agent tooling, native Windows tools in Rust, and local AI.", theme)
    s.text(0, 92, "laurentvv", 80, "ink", 700, 88)
    s.text(3, 136, "Senior systems and network administrator", 19, "ink", 500)
    s.para(3, 170, TAGLINE, 17, 385, 25)
    rack(s, 462, 24, 374)
    s.save(f"header-{theme}.svg")

    s = Svg(400, 462, s.title, theme)
    s.text(0, 66, "laurentvv", 78, "ink", 700, 88)
    s.text(2, 104, "Senior systems and network administrator", 18, "ink", 500)
    s.para(2, 134, TAGLINE, 17, 390, 24)
    rack(s, 10, 220, 380)
    s.save(f"header-mobile-{theme}.svg")


# --- Project cards: each one draws what the project does ------------------------------------------

W, H, M = 415, 252, 24


def card(theme, slug, name, colour, line):
    s = Svg(W, H + 6, f"{name}: {line}", theme)  # 6 px of air below, for the gap between rows
    s.rect(.5, .5, W - 1, H - 1, "panel", "edge", 4)
    # The patch cable carries the domain colour used in the header rack.
    s.rect(W - 45, 26, 21, 18, "recess", "edge", 2)
    s.path(f"M{W - 34.5} 1V32", colour, 4, ' style="stroke-linecap:butt"')
    s.rect(W - 40.5, 29, 12, 11, colour, r=1.5)
    s.text(M, 47, name, 29, "ink", 650, 94)
    s.para(M, 75, line, 15.5, W - 2 * M, 21)
    return s


def robigus(theme):
    s = card(theme, "robigus", "Robigus", "green",
             "Rust LLM engine with its own Vulkan shaders. Runs models larger than your GPU's memory.")
    # To scale: one cell per GiB of the tested 33 GiB model; the bracket is the 16 GB card.
    n, card_gb, pitch = 33, 16, (W - 2 * M) / 33
    s.text(M, 135, "A 33 GiB model", 14, "ink", 600)
    for i in range(n):
        on = i < card_gb
        s.rect(round(M + i * pitch, 2), 146, round(pitch - 2, 2), 36, "green" if on else "metal", None if on else "edge", 1)
    split = M + card_gb * pitch - 1
    s.path(f"M{M} 190V197H{split - 2:.2f}V190", "green", 2)
    s.path(f"M{split + 3:.2f} 190V197H{W - M - 2}V190", "soft", 2)
    s.text(M, 218, "16 GB Radeon", 14, "ink", 500)
    s.text(split + 3, 218, "system memory and CPU", 14, "soft")
    s.save(f"card-robigus-{theme}.svg")


def harness(theme):
    s = card(theme, "rust-harness", "rust-harness", "green",
             "Coding agent that works entirely on your PC, on top of llama.cpp. No cloud, no Electron.")
    y, xs = 172, [M + 8 + i * 58 for i in range(7)]
    s.path(f"M{xs[0]} {y}H{xs[2]}", "green", 3)
    s.path(f"M{xs[2]} {y}H{xs[5]}", "edge", 3, ' stroke-dasharray="1 7"')
    s.path(f"M{xs[2]} {y}C{xs[2] + 30} {y} {xs[2] + 22} {y + 38} {xs[3]} {y + 38}H{xs[6] - 4}", "green", 3)
    s.path(f"M{xs[5]} {y - 13}C{xs[5] - 20} {y - 44} {xs[2] + 26} {y - 44} {xs[2] + 4} {y - 14}", "ink", 2)
    s.path(f"M{xs[2] + 3} {y - 25}L{xs[2] + 3.5} {y - 13}L{xs[2] + 15} {y - 16}", "ink", 2)
    for i in range(6):
        live = i <= 2
        s.dot(xs[i], y, 7, "green" if live else "panel", None if live else "edge", 2.5)
    for i in range(3, 7):
        s.dot(xs[i] - (4 if i == 6 else 0), y + 38, 7, "green")
    s.text(M, y + 43, "Rewind files,", 14, "ink", 500)
    s.text(M, y + 61, "chat, or both", 14, "ink", 500)
    s.save(f"card-rust-harness-{theme}.svg")


def firewall(theme):
    s = card(theme, "rust-firewall", "rust-firewall", "amber",
             "Per-application firewall for Windows. No app gets online until you allow it.")
    wall, rows = 262, [(136, "browser.exe", True), (172, "updater.exe", False), (208, "unknown.exe", False)]
    s.rect(wall, 114, 10, 118, "metal", "edge", 1)
    for y, app, ok in rows:
        s.text(M, y + 5, app, 15, "ink", 500)
        if ok:
            s.rect(wall - 1, y - 8, 12, 16, "panel")
            s.path(f"M128 {y}H{W - M - 72}", "amber", 3)
            s.path(f"M{W - M - 80} {y - 7}L{W - M - 72} {y}L{W - M - 80} {y + 7}", "amber", 3)
            s.text(W - M, y + 5, "allowed", 15, "ink", 600, anchor="end")
        else:
            s.path(f"M128 {y}H{wall - 9}", "soft", 3, ' stroke-dasharray="1 7"')
            s.path(f"M{wall - 6} {y - 8}V{y + 8}", "soft", 3)
            s.text(W - M, y + 5, "blocked", 15, "soft", 400, anchor="end")
    s.save(f"card-rust-firewall-{theme}.svg")


def repocrate(theme):
    s = card(theme, "RepoCrate", "RepoCrate", "blue",
             "Pick the files, see the token count, and paste clean context into any LLM or coding agent.")
    files = [("src/main.rs", True), ("src/scan.rs", True), ("README.md", True), ("target/", False)]
    for i, (name, on) in enumerate(files):
        y = 134 + i * 28
        s.rect(M, y - 8, 16, 16, "blue" if on else "none", "blue" if on else "edge", 2, 1.5)
        if on:
            s.path(f"M{M + 4} {y}L{M + 7} {y + 3.5}L{M + 12.5} {y - 3.5}", "panel", 2.2)
        s.text(M + 26, y + 5, name, 15, "ink" if on else "soft", 500 if on else 400)
        if on:
            s.path(f"M{M + 122} {y}C{M + 158} {y} {M + 150} 162 {M + 186} 162", "blue", 2)
    x, w = 210, W - M - 210
    s.rect(x, 148, w, 28, "recess", "edge", 2)
    s.rect(x + 3, 151, round(w * .42, 1), 22, "blue", r=1)
    s.text(x, 199, "Fits the model's", 14, "ink", 500)
    s.text(x, 217, "context window", 14, "ink", 500)
    s.save(f"card-repocrate-{theme}.svg")


if __name__ == "__main__":
    for t in THEMES:
        for build in (header, robigus, harness, firewall, repocrate):
            build(t)
    print(f"wrote {len(list(OUT.glob('*.svg')))} SVG files to {OUT}")
