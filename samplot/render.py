# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Draw a Project on a matplotlib Figure.

The same function is used for the screen canvas and for export, so the
exported file looks exactly like the screen.

A graph is a grid of "pieces" (matplotlib Axes).  Normally there is one
piece; with a broken X and/or Y axis there are up to 3 x 3 pieces that share
their ranges by row / column.  The title and the legend belong to the
"main" axes, which covers the whole grid (it is the single piece when the
axes are not broken, an invisible frame otherwise).
"""

import math
import re

import matplotlib
import numpy as np
from matplotlib import ticker
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.path import Path
from matplotlib.text import Text
from matplotlib.transforms import (Bbox, IdentityTransform, ScaledTranslation,
                                   blended_transform_factory)

from . import defaults as D

CM = 1 / 2.54
RASTER_FORMATS = ("png", "jpg", "jpeg", "tif", "tiff", "webp", "raw", "rgba")
MAX_PIXELS = 2.5e8           # about 1 GB of memory for the image
MPL_VERSION = tuple(int(v) for v in re.findall(r"\d+", matplotlib.__version__)[:2])


class RenderResult:
    def __init__(self, pieces, main, broken):
        self.pieces = pieces            # rows x columns of Axes (top row first)
        self.axes = [a for row in pieces for a in row]
        self.ax = pieces[-1][0]         # bottom-left piece
        self.main = main                # title / legend axes
        self.broken = broken
        self.legend = None
        self.labels = []     # waterfall labels (one per curve), instead of the legend
        self.artists = {}    # dataset id -> list of artists (moved when dragging)
        self.curves = {}     # dataset id -> (x, y, mode, base, index) for picking
        self.notes = []      # messages for the status bar

    def piece_at(self, px, py):
        """Piece containing the display point, or None."""
        for a in self.axes:
            if a.bbox.contains(px, py):
                return a
        return None


def _fix_math_xheight():
    """matplotlib older than 3.10 reads the x-height of the fonts that have a
    PCLT table (Arial, Times New Roman, ...) about twice too large, so that
    superscripts such as cm$^{-1}$ are drawn far too high.  Measure the
    letter x instead, as matplotlib does for the other fonts (and as newer
    versions do for all): the exponent then sits where LaTeX puts it."""
    try:
        import inspect
        from matplotlib import _mathtext as mt
        cls = mt.TruetypeFonts
        if getattr(cls, "_samplot_xheight", False):
            return
        try:
            old = "pclt" in inspect.getsource(cls.get_xheight)
        except (OSError, TypeError):
            old = MPL_VERSION < (3, 10)
        if not old:
            return

        def get_xheight(self, fontname, fontsize, dpi):
            return self.get_metrics(fontname, matplotlib.rcParams["mathtext.default"], "x",
                                    fontsize, dpi).iceberg

        cls.get_xheight = get_xheight
        cls._samplot_xheight = True
    except Exception:                  # private matplotlib API: never fatal
        pass


_fix_math_xheight()

# Fonts with the same letter widths, used when the chosen one is not installed
# (e.g. Arial on Linux: Liberation Sans / Arimo).
FONT_TWINS = {
    "arial": ["Liberation Sans", "Arimo", "Helvetica", "Nimbus Sans", "Nimbus Sans L",
              "TeX Gyre Heros", "FreeSans"],
    "helvetica": ["Nimbus Sans", "Nimbus Sans L", "TeX Gyre Heros", "Liberation Sans",
                  "Arimo", "Arial", "FreeSans"],
    "times new roman": ["Liberation Serif", "Tinos", "Nimbus Roman", "TeX Gyre Termes",
                        "FreeSerif"],
    "times": ["Nimbus Roman", "TeX Gyre Termes", "Liberation Serif", "Tinos",
              "Times New Roman", "FreeSerif"],
    "courier new": ["Liberation Mono", "Cousine", "Nimbus Mono PS", "FreeMono"],
    "liberation sans": ["Arial", "Arimo"],
    "arimo": ["Arial", "Liberation Sans"],
}
GENERIC_FAMILIES = ("sans-serif", "serif", "monospace", "cursive", "fantasy")
_FONTS = {}
_NOTED = set()


def _installed(name):
    from matplotlib import font_manager as fm
    try:
        fm.findfont(fm.FontProperties(family=name), fallback_to_default=False)
        return True
    except Exception:
        return False


def resolve_font(name):
    """Font family actually used for *name*, and a note if it is not the
    requested one (not installed)."""
    name = (name or "").strip() or D.DEFAULT_SETTINGS["fonts"]["family"]
    if name not in _FONTS:
        if name.lower() in GENERIC_FAMILIES or _installed(name):
            _FONTS[name] = (name, None)
        else:
            for twin in FONT_TWINS.get(name.lower(), []):
                if _installed(twin):
                    _FONTS[name] = (twin, f"font {name} is not installed: {twin} is used "
                                          "(same letter widths)")
                    break
            else:
                _FONTS[name] = ("DejaVu Sans", f"font {name} is not installed: "
                                               "DejaVu Sans is used")
    return _FONTS[name]


def apply_rc(settings):
    """Global font settings (matplotlib reads them when text is created).

    One family for everything: title, labels, tick numbers, legend, tags and
    $...$ math text, which is typeset with the same font as the text (letters
    upright unless "math_italic"; symbols missing in the font come from STIX).
    Returns a note when the chosen font is not installed."""
    f = settings["fonts"]
    fam, note = resolve_font(f["family"])
    rc = matplotlib.rcParams
    rc["font.family"] = fam
    rc["mathtext.fontset"] = "custom"
    for k, suffix in (("rm", ""), ("sf", ""), ("cal", ""), ("it", ":italic"), ("bf", ":bold"),
                      ("bfit", ":italic:bold")):
        if f"mathtext.{k}" in rc:
            rc[f"mathtext.{k}"] = fam + suffix
    rc["mathtext.default"] = "it" if f.get("math_italic") else "regular"
    serif = any(w in fam.lower() for w in ("serif", "times", "roman", "termes", "tinos")) \
        and "sans" not in fam.lower()
    rc["mathtext.fallback"] = "stix" if serif else "stixsans"
    rc["axes.unicode_minus"] = bool(f["unicode_minus"])
    return note


_MATH_OK = {}


def math_ok(s):
    """False if s contains $...$ math text that matplotlib cannot typeset
    (such text is then shown literally instead of stopping the drawing)."""
    if not isinstance(s, str) or s.replace("\\$", "").count("$") < 2:
        return True
    if s not in _MATH_OK:
        try:
            from matplotlib.mathtext import MathTextParser
            MathTextParser("path").parse(s)
            _MATH_OK[s] = True
        except Exception:
            _MATH_OK[s] = False
    return _MATH_OK[s]


def _guard(res, text, where):
    """Keyword arguments for a text: plain text if its math is invalid."""
    if math_ok(text):
        return {}
    res.notes.append(f"invalid math text in {where} (shown as typed)")
    return {"parse_math": False}


def text_kw(sec):
    return dict(fontsize=sec["size"], fontweight=_weight(sec),
                fontstyle=sec["style"], color=sec["color"])


def _weight(sec):
    return "bold" if sec.get("bold") else "normal"


def _text(s, sec):
    """Text of a bold element: \\mathrm{...} in its math becomes bold too (the
    rest of the math already follows the weight of the text)."""
    if sec.get("bold") and isinstance(s, str) and "\\mathrm{" in s:
        return s.replace("\\mathrm{", "\\mathbf{")
    return s


class SafeMultipleLocator(ticker.MultipleLocator):
    """MultipleLocator that falls back to automatic ticks if the step would
    produce an absurd number of ticks (e.g. after zooming out a lot)."""

    def __init__(self, step):
        super().__init__(step)
        self._step = step

    def tick_values(self, vmin, vmax):
        if not np.isfinite(vmin) or not np.isfinite(vmax) \
                or abs(vmax - vmin) / self._step > 400:
            return ticker.AutoLocator().tick_values(vmin, vmax)
        return super().tick_values(vmin, vmax)


# ------------------------------------------------------------------ broken axes
MAX_BREAKS = 3


def breaks(settings, a, notes=None):
    """The breaks of axis a ("x"/"y") as sorted, merged (from, to) intervals
    of plotted values that are left out; [] if the axis is not broken."""
    B = settings["broken"]
    if not B[f"{a}_on"]:
        return []
    out = []
    for k in range(1, MAX_BREAKS + 1):
        f, t = B.get(f"{a}_break{k}_from"), B.get(f"{a}_break{k}_to")
        if f is None and t is None:
            continue
        if f is None or t is None:
            if notes is not None:
                notes.append(f"{a.upper()} break {k}: both 'from' and 'to' are needed")
            continue
        f, t = float(f), float(t)
        if f == t:
            if notes is not None:
                notes.append(f"{a.upper()} break {k}: 'from' and 'to' are equal")
            continue
        out.append((min(f, t), max(f, t)))
    out.sort()
    merged = []
    for lo, hi in out:
        if merged and lo <= merged[-1][1]:            # overlapping breaks: one break
            merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
        else:
            merged.append((lo, hi))
    return merged


def _data_extent(project, a):
    """Smallest and largest plotted value of the drawn datasets along a."""
    lo, hi = np.inf, -np.inf
    with np.errstate(invalid="ignore"):
        for ds in project.datasets:
            s = ds.style
            if not s["visible"]:
                continue
            if a == "x":
                arrs = [ds.plot_x()]
            else:
                y = ds.plot_y()
                arrs = [y]
                e = ds.plot_yerr()
                if e is not None and (s["show_errors"] or s["kind"] == "band"):
                    arrs += [y - e, y + e]
                if s["kind"] in ("sticks", "area"):
                    _, ysc, yof = ds.transform()
                    arrs.append(np.array([float(s["baseline"]) * ysc + yof]))
            for v in arrs:
                v = _finite(np.asarray(v, dtype=float))
                if v.size and np.isfinite(v).any():
                    lo, hi = min(lo, float(np.nanmin(v))), max(hi, float(np.nanmax(v)))
    return (lo, hi) if np.isfinite(lo) and np.isfinite(hi) else None


def axis_range(project, a):
    """Range (low, high) of axis a: the one set by the user, or the data
    range with the axis margin, as matplotlib would choose it."""
    A = project.settings[f"{a}axis"]
    umin, umax = A["min"], A["max"]
    if umin is not None and umax is not None and float(umin) != float(umax):
        return tuple(sorted((float(umin), float(umax))))
    ext = _data_extent(project, a) or (0.0, 1.0)
    m = max(0.0, float(A["margin"]))
    dlo, dhi = ext
    if A["scale"] == "log" and dlo > 0:
        l0, l1 = math.log10(dlo), math.log10(dhi)
        span = (l1 - l0) or 1.0
        lo, hi = 10 ** max(-300.0, l0 - m * span), 10 ** min(300.0, l1 + m * span)
    else:
        span = (dhi - dlo) or (abs(dlo) or 1.0)
        lo, hi = max(-1e300, dlo - m * span), min(1e300, dhi + m * span)
    lo = lo if umin is None else float(umin)
    hi = hi if umax is None else float(umax)
    if lo > hi:
        lo, hi = hi, lo
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    return lo, hi


def segments(project, a, notes=None):
    """Pieces [(low, high), ...] of axis a, in increasing order, that the
    breaks leave of the axis range; None if the axis is not broken."""
    brk = breaks(project.settings, a, notes)
    if not brk:
        if project.settings["broken"][f"{a}_on"] and notes is not None:
            notes.append(f"{a.upper()} axis: break on, but no complete break "
                         "('from' and 'to') is given")
        return None
    lo, hi = axis_range(project, a)
    pieces, start = [], lo
    for b0, b1 in brk:
        if b1 <= lo or b0 >= hi:
            if notes is not None:
                notes.append(f"{a.upper()} break {b0:g} to {b1:g} is outside the axis range "
                             f"{lo:.6g} to {hi:.6g}")
            continue
        if b0 > start:
            pieces.append((start, b0))
        start = max(start, b1)
    if start < hi:
        pieces.append((start, hi))
    if len(pieces) < 2:
        if notes is not None:
            notes.append(f"{a.upper()} axis: the breaks leave less than two pieces of the range "
                         f"{lo:.6g} to {hi:.6g}; the axis is not broken")
        return None
    return pieces


def _ratios(B, a, segs, scale):
    mode = B[f"{a}_size"]
    if mode == "equal":
        return [1.0] * len(segs)
    if mode == "custom":
        try:
            vals = [float(v) for v in re.split(r"[\s,;]+", str(B[f"{a}_ratios"]).strip()) if v]
            if len(vals) >= len(segs) and all(v > 0 for v in vals[:len(segs)]):
                return vals[:len(segs)]
        except ValueError:
            pass
        return [1.0] * len(segs)
    out = []
    for lo, hi in segs:
        if scale == "log" and lo > 0:
            out.append(math.log10(hi) - math.log10(lo))
        else:
            out.append(hi - lo)
    return [max(v, 1e-12) for v in out]


def _space(gap_pct, n):
    """GridSpec wspace/hspace giving a gap of gap_pct % of the total size."""
    g = max(0.0, float(gap_pct)) / 100.0
    return g * n / max(1e-6, 1.0 - (n - 1) * g)


def _break_marks(res, B, frame_vis):
    style = B["mark"]
    if style == "none":
        return
    th = math.radians(float(B["mark_angle"]))
    ncols, nrows = len(res.pieces[0]), len(res.pieces)

    def marker(across_horizontal):
        # one or two short lines making angle th with the frame line they cross
        if across_horizontal:
            v = (math.cos(th), math.sin(th))
            shift = (0.45, 0.0)
        else:
            v = (math.sin(th), math.cos(th))
            shift = (0.0, 0.45)
        offs = [(0.0, 0.0)] if style == "slash" else [(-shift[0], -shift[1]), shift]
        verts, codes = [], []
        for ox, oy in offs:
            verts += [(ox - v[0], oy - v[1]), (ox + v[0], oy + v[1])]
            codes += [Path.MOVETO, Path.LINETO]
        return Path(verts, codes)

    kw = dict(markersize=float(B["mark_size"]), linestyle="none", color=B["mark_color"],
              mec=B["mark_color"], mew=float(B["mark_width"]), clip_on=False, zorder=30)
    mx, my = marker(True), marker(False)
    for r in range(nrows):
        for c in range(ncols):
            ax = res.pieces[r][c]
            vis = frame_vis[(r, c)]
            pts_x, pts_y = [], []                    # marks across horizontal / vertical lines
            if c < ncols - 1:                        # break on the right edge
                pts_x += [(1, 0)] * vis["bottom"] + [(1, 1)] * vis["top"]
            if c > 0:                                # break on the left edge
                pts_x += [(0, 0)] * vis["bottom"] + [(0, 1)] * vis["top"]
            if r < nrows - 1:                        # break on the bottom edge
                pts_y += [(0, 0)] * vis["left"] + [(1, 0)] * vis["right"]
            if r > 0:                                # break on the top edge
                pts_y += [(0, 1)] * vis["left"] + [(1, 1)] * vis["right"]
            for pts, mk in ((pts_x, mx), (pts_y, my)):
                if pts:
                    ax.plot([p[0] for p in pts], [p[1] for p in pts], marker=mk,
                            transform=ax.transAxes, **kw)


# ------------------------------------------------------------------ layout
def _set_layout(fig, F, broken):
    mode = F["layout"]
    if broken and mode == "constrained":
        mode = "tight"                   # gaps between pieces are set by samplot
    if hasattr(fig, "set_layout_engine"):              # matplotlib >= 3.6
        if mode == "tight":
            fig.set_layout_engine("tight", pad=float(F["pad"]))
        elif mode == "constrained":
            fig.set_layout_engine("constrained")
        else:
            fig.set_layout_engine(None)
    else:                                              # older matplotlib
        fig.set_constrained_layout(mode == "constrained")
        fig.set_tight_layout({"pad": float(F["pad"])} if mode == "tight" else False)
    if mode == "manual":
        fig.subplots_adjust(left=F["left"], right=F["right"],
                            bottom=F["bottom"], top=F["top"])


def _minus(s, settings):
    return s.replace("-", "−") if settings["fonts"]["unicode_minus"] else s


def _setup_ticks(ax, which, A, settings, low_outer, high_outer, inner_ticks):
    """Scale, locators, number format and tick marks of one axis of one piece.

    low_outer / high_outer: whether the bottom/left and top/right sides of
    this piece are outer sides of the whole graph."""
    axis = ax.xaxis if which == "x" else ax.yaxis
    scale = A["scale"]
    (ax.set_xscale if which == "x" else ax.set_yscale)(scale)

    if scale == "linear":
        step = A["major_step"]
        if step is not None and float(step) > 0:
            axis.set_major_locator(SafeMultipleLocator(float(step)))
        if A["minor"] == "auto":
            axis.set_minor_locator(ticker.AutoMinorLocator())
        elif A["minor"] == "none":
            axis.set_minor_locator(ticker.NullLocator())
        else:
            axis.set_minor_locator(ticker.AutoMinorLocator(int(A["minor"])))
    elif A["minor"] == "none":
        axis.set_minor_locator(ticker.NullLocator())

    fmt = A["format"]
    dec = max(0, int(A["decimals"]))
    if fmt == "fixed":
        axis.set_major_formatter(ticker.FuncFormatter(
            lambda v, p, d=dec: _minus(f"{v:.{d}f}", settings)))
    elif scale == "linear":
        if fmt == "plain":
            f = ticker.ScalarFormatter(useOffset=False)
            f.set_scientific(False)
            axis.set_major_formatter(f)
        elif fmt == "sci":
            f = ticker.ScalarFormatter(useMathText=True)
            f.set_powerlimits((0, 0))
            axis.set_major_formatter(f)
    elif fmt == "plain":
        axis.set_major_formatter(ticker.FuncFormatter(
            lambda v, p: _minus(f"{v:g}", settings)))
    axis.get_offset_text().set_fontsize(A["labelsize"])
    axis.get_offset_text().set_color(A["labelcolor"])
    w = _weight(A)                  # tick numbers: the ticks made later copy the first one
    axis.get_offset_text().set_fontweight(w)
    for t in axis.get_major_ticks() + axis.get_minor_ticks():
        t.label1.set_fontweight(w)
        t.label2.set_fontweight(w)

    ax.tick_params(axis=which, which="both", direction=A["direction"],
                   color=A["tickcolor"], labelcolor=A["labelcolor"],
                   labelsize=A["labelsize"])
    ax.tick_params(axis=which, which="major", length=A["major_length"], width=A["major_width"])
    ax.tick_params(axis=which, which="minor", length=A["minor_length"], width=A["minor_width"])
    show, mirror = bool(A["show_labels"]), bool(A["mirror"])
    low = low_outer or inner_ticks
    high = (high_outer and mirror) or (not high_outer and inner_ticks)
    if which == "x":
        ax.tick_params(axis="x", which="both", bottom=low, top=high,
                       labelbottom=show and low_outer, labeltop=False)
    else:
        ax.tick_params(axis="y", which="both", left=low, right=high,
                       labelleft=show and low_outer, labelright=False)


def _limits(ax, which, A):
    get_lim = ax.get_xlim if which == "x" else ax.get_ylim
    set_lim = ax.set_xlim if which == "x" else ax.set_ylim
    lo, hi = A["min"], A["max"]
    if lo is not None or hi is not None:
        cur = get_lim()
        lo = cur[0] if lo is None else float(lo)
        hi = cur[1] if hi is None else float(hi)
        if lo != hi:
            set_lim(lo, hi)
    if A["scale"] == "log":
        # absurd data (e.g. 1e-318) would give a log axis whose ticks overflow
        lo, hi = get_lim()
        c_lo = min(max(lo, 1e-150), 1e150) if np.isfinite(lo) else 1e-150
        c_hi = min(max(hi, 1e-150), 1e150) if np.isfinite(hi) else 1e150
        if (c_lo, c_hi) != (lo, hi) and c_lo != c_hi:
            set_lim(c_lo, c_hi)
    inverted = ax.xaxis_inverted() if which == "x" else ax.yaxis_inverted()
    if A["invert"] and not inverted:
        (ax.invert_xaxis if which == "x" else ax.invert_yaxis)()


# ------------------------------------------------------------------ datasets
def _plot_dataset(ax, ds, mode="normal", draw_tag=True, dot=5.0):
    """mode: normal | kill (dots joined by lines, for deleting points) | dim"""
    s = ds.style
    x, y, yerr = (_finite(a) for a in (ds.plot_x(), ds.plot_y(), ds.plot_yerr()))
    color = s["color"] or "black"
    alpha = float(s["alpha"]) * (0.25 if mode == "dim" else 1.0)
    z = float(s["zorder"]) + (5 if mode == "kill" else 0)
    common = dict(color=color, alpha=alpha, zorder=z)
    line_kw = dict(linestyle=s["linestyle"], linewidth=float(s["linewidth"]))
    mfc = color if s["marker_fill"] == "full" else "none"
    mark_kw = dict(marker=s["marker"], markersize=float(s["markersize"]),
                   markerfacecolor=mfc, markeredgecolor=color,
                   markeredgewidth=float(s["markeredgewidth"]),
                   markevery=max(1, int(s["markevery"])))
    kind = s["kind"]
    _, ysc, yof = ds.transform()
    base = float(s["baseline"]) * ysc + yof
    arts, pick = [], "line"
    if mode == "kill":
        (h,) = ax.plot(x, y, linestyle="-", linewidth=max(0.6, 0.6 * float(s["linewidth"])),
                       marker="o", markersize=dot, markerfacecolor=color,
                       markeredgecolor="white", markeredgewidth=0.5, **common)
        arts.append(h)
        pick = "points"
    elif kind == "scatter":
        (h,) = ax.plot(x, y, linestyle="None", **mark_kw, **common)
        arts.append(h)
        pick = "points"
    elif kind == "line+markers":
        (h,) = ax.plot(x, y, **line_kw, **mark_kw, **common)
        arts.append(h)
    elif kind == "steps":
        (h,) = ax.plot(x, y, drawstyle="steps-" + s["step_where"], marker="None",
                       **line_kw, **common)
        arts.append(h)
    elif kind == "sticks":
        ls = s["linestyle"] if s["linestyle"] != "None" else "-"
        lc = ax.vlines(x, base, y, colors=color, linestyles=ls,
                       linewidth=float(s["linewidth"]), alpha=alpha, zorder=z)
        arts.append(lc)
        h = Line2D([], [], color=color, linestyle=ls, linewidth=float(s["linewidth"]),
                   alpha=alpha)
        pick = "sticks"
    elif kind == "band":                    # y +- error, e.g. a confidence band
        e = yerr if yerr is not None else np.zeros_like(y)
        poly = ax.fill_between(x, y - e, y + e, color=color, linewidth=0,
                               alpha=float(s["fill_alpha"]) * alpha, zorder=z)
        arts.append(poly)
        h = poly
        if s["linestyle"] != "None" and float(s["linewidth"]) > 0:
            (edge,) = ax.plot(x, y, marker="None", **line_kw, **common)
            arts.append(edge)
            h = (poly, edge)
    elif kind == "area":
        poly = ax.fill_between(x, base, y, color=color, linewidth=0,
                               alpha=float(s["fill_alpha"]) * alpha, zorder=z)
        arts.append(poly)
        h = poly
        if s["linestyle"] != "None" and float(s["linewidth"]) > 0:
            (edge,) = ax.plot(x, y, marker="None", **line_kw, **common)
            arts.append(edge)
            h = (poly, edge)
    else:                                   # "line"
        (h,) = ax.plot(x, y, marker="None", **line_kw, **common)
        arts.append(h)

    if yerr is not None and s["show_errors"] and mode != "kill" and kind != "band":
        eb = ax.errorbar(x, y, yerr=yerr, fmt="none", ecolor=color,
                         elinewidth=float(s["elinewidth"]), capsize=float(s["capsize"]),
                         alpha=alpha, zorder=z)
        arts.extend(eb.get_children())

    if s["tag"] and draw_tag:
        xt, yt = tag_position(ds)
        dx_pt = {"left": 4, "center": 0, "right": -4}[s["tag_ha"]]
        tr = ax.transData + ScaledTranslation(dx_pt / 72, 0, ax.figure.dpi_scale_trans)
        kw = {} if math_ok(s["tag"]) else {"parse_math": False}
        t = SafeText(xt, yt, s["tag"], transform=tr, ha=s["tag_ha"], va="center",
                     color=s["tag_color"] or color, fontsize=float(s["tag_size"]),
                     zorder=z + 0.1, clip_on=False, alpha=1.0 if mode != "dim" else 0.4, **kw)
        ax.add_artist(t)
        arts.append(t)

    if s["rasterized"]:
        for a in arts:
            a.set_rasterized(True)
    return arts, h, (x, y, pick, base, ds.kept_index())


class SafeText(Text):
    """A curve tag.  It is not drawn when its point lies outside the plotted
    range (the curve is not visible there, e.g. after zooming in): such a tag
    would float beside the graph and spoil the automatic margins.  A small
    overhang on the sides is allowed, for tags placed as a column next to the
    frame.  Far-away tags are also a problem for some FreeType versions."""

    def _hidden(self):
        try:
            x, y = self.get_transform().transform(self.get_unitless_position())
        except Exception:
            return True
        if not (np.isfinite(x) and np.isfinite(y)):
            return True
        fb = self.figure.bbox
        if abs(x) > 5 * fb.width + 2000 or abs(y) > 5 * fb.height + 2000:
            return True
        a = self.axes.bbox
        tx, ty = 0.25 * a.width + 2, 0.05 * a.height + 2
        return x < a.x0 - tx or x > a.x1 + tx or y < a.y0 - ty or y > a.y1 + ty

    def draw(self, renderer):
        if not self._hidden():
            super().draw(renderer)

    def get_window_extent(self, renderer=None, dpi=None):
        if self._hidden():
            a = self.axes.bbox
            return Bbox([[a.x0, a.y0], [a.x0, a.y0]])
        return super().get_window_extent(renderer, dpi)


def _finite(a):
    """Infinite (and absurdly large) values are drawn as gaps, like NaN: they
    would make the axis range overflow."""
    if a is None:
        return None
    with np.errstate(invalid="ignore"):
        return np.where(np.isfinite(a) & (np.abs(a) < 1e300), a, np.nan)


def tag_position(ds):
    s = ds.style
    xr = s["tag_x"]
    if xr is None:
        xk = ds._kept(ds.x)
        finite = xk[np.isfinite(xk)]
        xr = float(finite.max()) if finite.size else 0.0
    xo, ysc, yof = ds.transform()
    xt = float(xr) + xo
    yt = ds.y_at(float(xr)) * ysc + yof + float(s["tag_dy"])
    if not np.isfinite(xt):
        xt = 0.0
    if not np.isfinite(yt):
        yt = 0.0
    return xt, yt


def _nearest_segment(v, segs):
    if not segs:
        return 0
    for k, (lo, hi) in enumerate(segs):
        if lo <= v <= hi:
            return k
    return int(np.argmin([min(abs(v - lo), abs(v - hi)) for lo, hi in segs]))


class CurveLabel(Text):
    """Waterfall label: the legend label of a curve, written inside the frame
    on the right, at the height of the curve (its right end, top or bottom in
    the visible range).  It ends dx points before the right edge of the frame
    and its centre is dy points above the curve; it is kept inside the frame.
    The height is found when the label is drawn, so it follows zoom,
    separation and offsets; the label is hidden when that part of the curve is
    not in view."""

    def __init__(self, ax, x, y, text, level, dx, dy, **kw):
        tr = blended_transform_factory(ax.transAxes, ax.transData) + \
            ScaledTranslation(-max(0.0, dx) / 72, dy / 72, ax.figure.dpi_scale_trans)
        super().__init__(1.0, 0.0, text, transform=tr, ha="right", va="center",
                         clip_on=False, **kw)
        self._xy = (np.asarray(x, float), np.asarray(y, float))
        self._level = level
        self.samplot_yonly = True     # dragging the curve moves it only vertically

    def anchor(self, ax=None):
        """Height (data units) of the label on axes ax (default its own), or None."""
        ax = ax or self.axes
        x, y = self._xy
        if ax is None or x.size == 0 or x.size != y.size:
            return None
        try:
            lo, hi = sorted(ax.get_ylim())
            ymid = 0.5 * (lo + hi)
            if ax.get_yscale() == "log":
                ymid = math.sqrt(lo * hi) if lo > 0 and hi > 0 else 1.0
            with np.errstate(all="ignore"):
                px = ax.transData.transform(np.column_stack([x, np.full_like(x, ymid)]))[:, 0]
            bb = ax.bbox
            u = (px - bb.x0) / bb.width if bb.width > 0 else px * np.nan
            ok = np.isfinite(u) & np.isfinite(y) & (u >= -1e-6) & (u <= 1 + 1e-6)
            if not ok.any():
                return None
            tol = 1e-9 * max(abs(lo), abs(hi), 1e-300)
            inside = ok & (y >= lo - tol) & (y <= hi + tol)
            if self._level == "max":
                if not inside.any():
                    return None
                v = float(np.max(y[inside]))
            elif self._level == "min":
                if not inside.any():
                    return None
                v = float(np.min(y[inside]))
            else:                            # right end: median of its last 3 %
                uo = u[ok]
                v = float(np.median(y[ok][uo >= uo.max() - 0.03]))
            if not (np.isfinite(v) and lo - tol <= v <= hi + tol):
                return None
            return v
        except Exception:
            return None

    def _place(self):
        ax = self.axes
        try:                 # the height is computed again only if the view changed
            key = (ax.get_xlim(), ax.get_ylim(), tuple(ax.bbox.bounds),
                   ax.get_xscale(), ax.get_yscale())
        except Exception:
            key = None
        if key is None or key != getattr(self, "_key", None):
            v = self.anchor()
            self._key, self._v = key, (None if v is None else self._inside(v))
        v = self._v
        if v is None:
            return False
        self.set_y(v)
        return True

    def _inside(self, v):
        """Height that keeps the label inside the frame (top and bottom)."""
        ax = self.axes
        self.set_y(v)
        try:
            bb = Text.get_window_extent(self)
            top, bottom = ax.bbox.y1 - 1, ax.bbox.y0 + 1
            if bb.height >= top - bottom:
                return v
            shift = top - bb.y1 if bb.y1 > top else (bottom - bb.y0 if bb.y0 < bottom else 0.0)
            if shift == 0.0:
                return v
            tr = ax.transData
            px, py = tr.transform((ax.get_xlim()[0], v))
            nv = float(tr.inverted().transform((px, py + shift))[1])
            return nv if np.isfinite(nv) else v
        except Exception:
            return v

    def draw(self, renderer):
        if self._place():
            super().draw(renderer)

    def get_window_extent(self, renderer=None, dpi=None):
        if not self._place():
            a = self.axes.bbox
            return Bbox([[a.x1, a.y0], [a.x1, a.y0]])
        return super().get_window_extent(renderer, dpi)


def _curve_labels(res, settings, items, column):
    """Waterfall labels for items [(dataset, label)], on the pieces of the
    right-most column (top row first)."""
    L = settings["legend"]
    dx, dy = float(L["waterfall_dx"]), float(L["waterfall_dy"])
    level = L["waterfall_level"]
    for ds, lab in items:
        if ds.id not in res.curves:
            continue
        x, y = res.curves[ds.id][:2]
        color = (ds.style["color"] or "black") if L["color_by_line"] else L["textcolor"]
        kw = {} if math_ok(lab) else {"parse_math": False}
        host = column[0]
        probe = CurveLabel(host, x, y, lab, level, dx, dy)
        for ax in column:            # broken Y axis: the piece where the curve is
            if probe.anchor(ax) is not None:
                host = ax
                break
        t = CurveLabel(host, x, y, _text(lab, L), level, dx, dy, color=color,
                       fontsize=float(L["size"]), fontweight=_weight(L), zorder=40, **kw)
        host.add_artist(t)
        res.labels.append(t)
        res.artists.setdefault(ds.id, []).append(t)


def _legend(ax, settings, entries, anchor=None):
    """Legend drawn by axes ax; positions refer to the axes anchor (the
    whole grid of a broken graph), default ax itself."""
    L = settings["legend"]
    if not L["show"] or not entries or L["waterfall"]:
        return None
    if L["reverse"]:
        entries = entries[::-1]
    handles = [h for h, _ in entries]
    labels = [_text(lab, L) for _, lab in entries]
    prop = {"size": L["size"], "weight": _weight(L)}
    kw = dict(prop=prop, frameon=bool(L["frame"]), fancybox=bool(L["fancybox"]),
              shadow=bool(L["shadow"]), framealpha=float(L["framealpha"]),
              facecolor=L["facecolor"], edgecolor=L["edgecolor"],
              markerscale=float(L["markerscale"]), handlelength=float(L["handlelength"]),
              labelspacing=float(L["labelspacing"]), borderpad=float(L["borderpad"]),
              columnspacing=float(L["columnspacing"]),
              labelcolor="linecolor" if L["color_by_line"] else L["textcolor"])
    kw["ncols" if MPL_VERSION >= (3, 6) else "ncol"] = max(1, int(L["ncols"]))
    if L["title"]:
        kw["title"] = L["title"]
        kw["title_fontsize"] = L["title_size"]
    loc = L["loc"]
    if loc == "outside right":
        kw.update(loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0)
    elif loc == "outside top":
        kw.update(loc="lower center", bbox_to_anchor=(0.5, 1.02), borderaxespad=0)
    elif loc == "custom":
        kw.update(loc="lower left", bbox_to_anchor=(float(L["x"]), float(L["y"])),
                  borderaxespad=0)
    else:
        kw["loc"] = loc
    if anchor is not None and anchor is not ax:
        kw.setdefault("bbox_to_anchor", (0, 0, 1, 1))
        kw["bbox_transform"] = anchor.transAxes
    leg = ax.legend(handles, labels, **kw)
    for t in list(leg.get_texts()) + [leg.get_title()]:
        if not math_ok(t.get_text()):
            t.set_parse_math(False)
    leg.get_title().set_fontweight(_weight(L))
    leg.set_zorder(40)
    return leg


# ------------------------------------------------------------------ main entry
def render(project, fig, highlight=()):
    """Clear *fig* and draw the whole project on it.

    highlight: dataset ids drawn as dots joined by lines (kill-data mode)."""
    S = project.settings
    font_note = apply_rc(S)
    if hasattr(project, "relink"):
        project.relink()                 # nested datasets follow their parent
    fig.clear()
    F, B = S["figure"], S["broken"]
    fig.set_facecolor(F["facecolor"])
    notes = []
    xsegs, ysegs = segments(project, "x", notes), segments(project, "y", notes)
    # pieces in drawing order: columns left to right, rows bottom to top
    if xsegs and S["xaxis"]["invert"]:
        xsegs = xsegs[::-1]
    if ysegs and S["yaxis"]["invert"]:
        ysegs = ysegs[::-1]
    broken = bool(xsegs or ysegs)
    ncols = len(xsegs) if xsegs else 1
    nrows = len(ysegs) if ysegs else 1
    if F["layout"] == "manual" and (F["left"] >= F["right"] or F["bottom"] >= F["top"]):
        notes.append("manual margins need left < right and bottom < top: automatic margins used")
        F = dict(F, layout="tight")
    _set_layout(fig, F, broken)

    if broken:
        gs_kw = dict(wspace=_space(B["gap"], ncols) if ncols > 1 else 0.0,
                     hspace=_space(B["gap"], nrows) if nrows > 1 else 0.0)
        if xsegs:
            gs_kw["width_ratios"] = _ratios(B, "x", xsegs, S["xaxis"]["scale"])
        if ysegs:   # rows are drawn top to bottom, pieces are listed bottom to top
            gs_kw["height_ratios"] = _ratios(B, "y", ysegs, S["yaxis"]["scale"])[::-1]
        # One outer cell (handled by the tight layout) split into the pieces;
        # the gaps between pieces are fixed by samplot.
        outer = fig.add_gridspec(1, 1)
        gs = outer[0].subgridspec(nrows, ncols, **gs_kw)
        main = fig.add_subplot(outer[0])
        main.set_axis_off()
        main.set_zorder(-10)
        main.set_navigate(False)
        pieces = [[None] * ncols for _ in range(nrows)]
        for r in range(nrows):
            for c in range(ncols):
                kw = {}
                if r > 0:
                    kw["sharex"] = pieces[0][c]
                if c > 0:
                    kw["sharey"] = pieces[r][0]
                pieces[r][c] = fig.add_subplot(gs[r, c], **kw)
    else:
        main = fig.add_subplot(111)
        pieces = [[main]]
    res = RenderResult(pieces, main, broken)
    res.notes.extend(notes)
    if font_note and font_note not in _NOTED:     # said once per session
        _NOTED.add(font_note)
        res.notes.append(font_note)

    hl = set(highlight)
    dim = bool(hl) and bool(S["view"]["kill_dim"])
    dot = float(S["view"]["kill_dot"])
    entries, labelled = [], []
    for ds in project.datasets:
        if not ds.style["visible"]:
            continue
        mode = "kill" if ds.id in hl else ("dim" if dim else "normal")
        tag_piece = (0, 0)
        if ds.style["tag"] and broken:
            xt, yt = tag_position(ds)
            tag_piece = (nrows - 1 - _nearest_segment(yt, ysegs) if ysegs else 0,
                         _nearest_segment(xt, xsegs) if xsegs else 0)
        res.artists[ds.id] = []
        handle = None
        for r in range(nrows):
            for c in range(ncols):
                arts, h, curve = _plot_dataset(pieces[r][c], ds, mode,
                                               draw_tag=(r, c) == tag_piece, dot=dot)
                res.artists[ds.id].extend(arts)
                if handle is None:
                    handle = h
        res.curves[ds.id] = curve
        lab = ds.style["label"]
        if ds.style["in_legend"] and lab and not lab.startswith("_"):
            entries.append((handle, lab))
            labelled.append((ds, lab))

    X, Y, Fr = S["xaxis"], S["yaxis"], S["frame"]
    inner = bool(B["inner_ticks"])
    frame_vis = {}
    for r in range(nrows):
        for c in range(ncols):
            ax = pieces[r][c]
            ax.set_facecolor(F["axes_facecolor"])
            ax.margins(x=max(0.0, float(X["margin"])), y=max(0.0, float(Y["margin"])))
            _setup_ticks(ax, "x", X, S, r == nrows - 1, r == 0, inner)
            _setup_ticks(ax, "y", Y, S, c == 0, c == ncols - 1, inner)
            if xsegs:
                lo, hi = xsegs[c]
                ax.set_xlim((hi, lo) if X["invert"] else (lo, hi))
            else:
                _limits(ax, "x", X)
            if ysegs:
                lo, hi = ysegs[nrows - 1 - r]
                ax.set_ylim((hi, lo) if Y["invert"] else (lo, hi))
            else:
                _limits(ax, "y", Y)
            outer = {"left": c == 0, "right": c == ncols - 1, "top": r == 0, "bottom": r == nrows - 1}
            vis = {}
            for side, sp in ax.spines.items():
                v = bool(Fr.get(side, True)) if outer.get(side, True) \
                    else not bool(B["hide_inner_spines"])
                vis[side] = v
                sp.set_visible(v)
                sp.set_linewidth(float(Fr["linewidth"]))
                sp.set_color(Fr["color"])
            frame_vis[(r, c)] = vis
            G = S["grid"]
            gkw = dict(axis=G["axis"], color=G["color"], linestyle=G["linestyle"],
                       alpha=float(G["alpha"]))
            if G["major"]:
                ax.grid(True, which="major", linewidth=float(G["linewidth"]), **gkw)
            if G["minor"]:
                ax.grid(True, which="minor", linewidth=0.6 * float(G["linewidth"]), **gkw)
            ax.set_axisbelow(True)

    # Axis labels: on the bottom-left / top-left piece, centred on the whole grid
    XL, YL = S["xlabel"], S["ylabel"]
    bl, tl = pieces[nrows - 1][0], pieces[0][0]
    bl.set_xlabel(_text(XL["text"], XL), labelpad=XL["pad"], **text_kw(XL),
                  **_guard(res, XL["text"], "the X label"))
    tl.set_ylabel(_text(YL["text"], YL), labelpad=YL["pad"], **text_kw(YL),
                  **_guard(res, YL["text"], "the Y label"))
    if broken:
        bl.xaxis.label.set_transform(blended_transform_factory(main.transAxes, IdentityTransform()))
        tl.yaxis.label.set_transform(blended_transform_factory(IdentityTransform(), main.transAxes))
        if ncols > 1:
            fig.align_xlabels(pieces[nrows - 1])
        if nrows > 1:
            fig.align_ylabels([row[0] for row in pieces])
        _break_marks(res, B, frame_vis)

    T = S["title"]
    if T["text"]:
        main.set_title(_text(T["text"], T), loc=T["loc"], pad=T["pad"], **text_kw(T),
                       **_guard(res, T["text"], "the title"))

    host = main
    if broken:                    # legend drawn by the top-right piece, above the others
        host = pieces[0][ncols - 1]
        host.set_zorder(1)
    res.legend = _legend(host, S, entries, anchor=main)
    L = S["legend"]
    if L["show"] and L["waterfall"] and labelled:
        _curve_labels(res, S, labelled[::-1] if L["reverse"] else labelled,
                      [row[ncols - 1] for row in pieces])
    bad = [ds.label for ds in project.datasets if ds.style["visible"] and not
           (math_ok(ds.style["label"]) and math_ok(ds.style["tag"]))]
    if bad:
        res.notes.append(f"invalid math text in the label or tag of {', '.join(bad[:3])} "
                         "(shown as typed)")
    return res


def export_figure(project, path, fmt=None):
    """Render the project on a new figure of the requested size and save it."""
    S = project.settings
    E, F = S["export"], S["figure"]
    fmt = (fmt or E["format"]).lower()
    if fmt in RASTER_FORMATS:
        w = F["width_cm"] * CM * float(E["dpi"])
        h = F["height_cm"] * CM * float(E["dpi"])
        if w * h > MAX_PIXELS or w > 65000 or h > 65000:
            raise ValueError(f"the image would be {w:.0f} x {h:.0f} pixels: "
                             "reduce the resolution (dpi) or the figure size")
    fig = Figure(figsize=(F["width_cm"] * CM, F["height_cm"] * CM), dpi=float(E["dpi"]))
    render(project, fig)
    kw = dict(format=fmt, dpi=float(E["dpi"]), transparent=bool(E["transparent"]))
    if not E["transparent"]:
        kw["facecolor"] = F["facecolor"]
    if E["bbox"] == "tight":
        kw.update(bbox_inches="tight", pad_inches=float(E["pad_inches"]))
    meta = {}
    if fmt == "pdf":
        meta = {"Title": E["meta_title"], "Author": E["meta_author"],
                "Subject": E["meta_subject"], "Keywords": E["meta_keywords"],
                "Creator": f"samplot {D.VERSION}"}
    elif fmt == "png":
        meta = {"Title": E["meta_title"], "Author": E["meta_author"],
                "Description": E["meta_subject"], "Software": f"samplot {D.VERSION}"}
    elif fmt == "svg":
        meta = {"Title": E["meta_title"], "Creator": E["meta_author"],
                "Description": E["meta_subject"], "Keywords": E["meta_keywords"]}
    meta = {k: v for k, v in meta.items() if v}
    if meta:
        kw["metadata"] = meta
    rc = {"pdf.fonttype": int(E["pdf_fonttype"]), "ps.fonttype": int(E["pdf_fonttype"]),
          "svg.fonttype": E["svg_text"]}
    with matplotlib.rc_context(rc):
        fig.savefig(path, **kw)
    return fig
