#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""Generate the samplot icon: samplot/icons/samplot.svg and PNG sizes.

A waterfall of three spectra whose main peak shifts to the right, drawn in
a publication-style frame (ticks inside) on a deep-blue tile.
Needs cairosvg (pip install cairosvg) for the PNG files.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "samplot", "icons")
COLORS = ["#2dd4bf", "#fbbf24", "#fb7185"]          # teal, amber, rose


def lorentz(x, c, w):
    return 1.0 / (1.0 + ((x - c) / w) ** 2)


def curve(i, small):
    base = (356, 282, 208)[i] if not small else (362, 272, 182)[i]
    x0, x1 = (138, 402) if not small else (130, 410)
    pts = []
    n = 220
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        y = (112 + 6 * i) * lorentz(x, 222 + 30 * i, 11 if not small else 16)
        if not small:
            y += 40 * lorentz(x, 330 + 16 * i, 13)
        pts.append((x, base - y))
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def svg(small=False):
    sw = 13 if not small else 30
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">',
        "<defs>",
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#1e3a8a"/><stop offset="1" stop-color="#0b1330"/></linearGradient>',
        '<linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/>'
        '<stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/></linearGradient>',
        "</defs>",
        '<rect x="16" y="16" width="480" height="480" rx="104" fill="url(#bg)"/>',
        '<rect x="16" y="16" width="480" height="480" rx="104" fill="url(#gloss)"/>',
    ]
    if not small:
        # faint grid
        for g in (184, 264, 344):
            parts.append(f'<line x1="{g}" y1="92" x2="{g}" y2="404" stroke="#ffffff" '
                         'stroke-opacity="0.07" stroke-width="4"/>')
        for g in (170, 250, 330):
            parts.append(f'<line x1="104" y1="{g}" x2="420" y2="{g}" stroke="#ffffff" '
                         'stroke-opacity="0.07" stroke-width="4"/>')
    # curves: soft shadow, then colour
    for i in range(3):
        d = curve(i, small)
        parts.append(f'<path d="{d}" fill="none" stroke="#000000" stroke-opacity="0.28" '
                     f'stroke-width="{sw + 6}" stroke-linejoin="round" stroke-linecap="round" '
                     'transform="translate(3,7)"/>')
        parts.append(f'<path d="{d}" fill="none" stroke="{COLORS[i]}" stroke-width="{sw}" '
                     'stroke-linejoin="round" stroke-linecap="round"/>')
    # axes frame with inside ticks
    aw = 14 if not small else 30
    if small:
        parts.append(f'<path d="M 96,80 L 96,420 L 432,420" fill="none" stroke="#f8fafc" '
                     f'stroke-width="{aw}" stroke-linecap="round" stroke-linejoin="round"/>')
    else:
        parts.append(f'<path d="M 104,88 L 104,408 L 424,408" fill="none" stroke="#f8fafc" '
                     f'stroke-width="{aw}" stroke-linecap="round" stroke-linejoin="round"/>')
        for t in (184, 264, 344):
            parts.append(f'<line x1="{t}" y1="408" x2="{t}" y2="390" stroke="#f8fafc" '
                         'stroke-width="10" stroke-linecap="round"/>')
        for t in (170, 250, 330):
            parts.append(f'<line x1="104" y1="{t}" x2="122" y2="{t}" stroke="#f8fafc" '
                         'stroke-width="10" stroke-linecap="round"/>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    full, small = svg(False), svg(True)
    with open(os.path.join(OUT, "samplot.svg"), "w") as fh:
        fh.write(full)
    try:
        import cairosvg
    except ImportError:
        sys.exit("SVG written; install cairosvg to render the PNG files")
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        src = small if size <= 32 else full
        cairosvg.svg2png(bytestring=src.encode(), write_to=os.path.join(OUT, f"samplot-{size}.png"),
                         output_width=size, output_height=size)
    print("icons written to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
