# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Default values and choice lists for every customisable property.

All graph-wide settings live in a two-level dictionary: section -> key -> value.
Every dataset has its own flat "style" dictionary.  The plain-text project file
writes exactly these sections and keys, so whatever is listed here is saved.
A value of None means "automatic".
"""

import copy

VERSION = "0.6.0"
HOMEPAGE = "https://github.com/borlongioffei/samplot"
FORMAT_VERSION = 3

# Colours given to new datasets, in order (matplotlib "tab10").
PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
           "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]

DEFAULT_SETTINGS = {
    "figure": {
        "width_cm": 16.0,          # size of the exported figure (and of the screen canvas)
        "height_cm": 11.0,
        "facecolor": "white",      # figure background
        "axes_facecolor": "white", # plot-area background
        "layout": "tight",         # tight | constrained | manual
        "pad": 1.08,               # tight-layout padding (fraction of font size)
        "left": 0.12,              # manual layout: plot-area edges as figure fractions
        "right": 0.96,
        "bottom": 0.13,
        "top": 0.95,
    },
    "fonts": {
        # One font for every text of the graph (title, labels, numbers, legend,
        # tags and $...$ math text); only the sizes differ.
        "family": "Arial",
        "math_italic": False,      # letters in $...$ in italic (False: upright, as the text)
        "unicode_minus": True,
    },
    "title": {
        "text": "", "size": 14.0, "weight": "normal",
        "style": "normal", "color": "black", "loc": "center", "pad": 6.0,
    },
    "xlabel": {
        "text": "x", "size": 12.0, "weight": "normal",
        "style": "normal", "color": "black", "pad": 4.0,
    },
    "ylabel": {
        "text": "y", "size": 12.0, "weight": "normal",
        "style": "normal", "color": "black", "pad": 4.0,
    },
    "xaxis": {
        "min": None, "max": None, "scale": "linear", "invert": False,
        "margin": 0.05, "major_step": None, "minor": "auto",
        "direction": "in", "labelsize": 10.0, "tickcolor": "black", "labelcolor": "black",
        "major_length": 5.0, "major_width": 1.0, "minor_length": 2.5, "minor_width": 0.8,
        "mirror": True, "show_labels": True, "format": "auto", "decimals": 1,
    },
    "yaxis": {
        "min": None, "max": None, "scale": "linear", "invert": False,
        "margin": 0.05, "major_step": None, "minor": "auto",
        "direction": "in", "labelsize": 10.0, "tickcolor": "black", "labelcolor": "black",
        "major_length": 5.0, "major_width": 1.0, "minor_length": 2.5, "minor_width": 0.8,
        "mirror": True, "show_labels": True, "format": "auto", "decimals": 1,
    },
    "frame": {
        "linewidth": 1.0, "color": "black",
        "left": True, "right": True, "bottom": True, "top": True,
    },
    "grid": {
        "major": False, "minor": False, "axis": "both", "color": "#b0b0b0",
        "linestyle": "--", "linewidth": 0.5, "alpha": 1.0,
    },
    "legend": {
        "show": True, "loc": "best", "x": 0.70, "y": 0.70,
        "size": 10.0, "textcolor": "black", "color_by_line": False,
        "title": "", "title_size": 10.0,
        "frame": True, "fancybox": True, "shadow": False, "framealpha": 0.8,
        "facecolor": "white", "edgecolor": "#cccccc",
        "ncols": 1, "reverse": False, "markerscale": 1.0, "handlelength": 2.0,
        "labelspacing": 0.5, "borderpad": 0.4, "columnspacing": 2.0,
        # Waterfall labels: instead of the legend box, each curve's label is
        # written inside the frame on the right, at the height of the curve
        # (it follows the curve when the curves are separated or moved).
        "waterfall": False,
        "waterfall_dx": 4.0,       # pt between the label end and the right edge of the frame
        "waterfall_dy": 7.0,       # pt from the curve to the label centre (< 0: below)
        "waterfall_level": "end",  # end | min | max: height of the curve used
    },
    "export": {
        "format": "pdf", "dpi": 300, "transparent": False, "bbox": "figure",
        "pad_inches": 0.05, "pdf_fonttype": 42, "svg_text": "path",
        "meta_title": "", "meta_author": "", "meta_subject": "", "meta_keywords": "",
    },
    "broken": {
        # X and/or Y axis with up to 3 breaks: the values from 'from' to 'to'
        # are left out (plotted units).  The axis range is the one of
        # xaxis / yaxis (or automatic).
        "x_on": False,
        "x_break1_from": None, "x_break1_to": None, "x_break2_from": None,
        "x_break2_to": None, "x_break3_from": None, "x_break3_to": None,
        "y_on": False,
        "y_break1_from": None, "y_break1_to": None, "y_break2_from": None,
        "y_break2_to": None, "y_break3_from": None, "y_break3_to": None,
        "x_size": "range", "x_ratios": "1, 1, 1, 1",   # piece widths
        "y_size": "range", "y_ratios": "1, 1, 1, 1",   # piece heights
        "gap": 3.0,                # % of the plot width (X) / height (Y)
        "mark": "slash",           # slash | double | none
        "mark_size": 8.0,          # pt
        "mark_angle": 60.0,        # degrees from the frame line
        "mark_width": 1.0,         # pt
        "mark_color": "black",
        "hide_inner_spines": True,
        "inner_ticks": False,
    },
    "view": {
        "zoom": "fit",             # on-screen zoom: "fit" or a factor (not used for export)
        "drag_mode": "off",        # off | x | y | xy
        "kill_dot": 5.0,           # dot size (pt) of the curves edited in kill-data mode
        "kill_dim": True,          # fade the other curves in kill-data mode
    },
}

DEFAULT_STYLE = {
    "label": "", "visible": True, "in_legend": True,
    "kind": "line",            # line | scatter | line+markers | steps | sticks | area | band
    "color": None,             # None -> taken from PALETTE when loaded
    "alpha": 1.0,
    "linestyle": "-", "linewidth": 1.5,
    "marker": "o", "markersize": 4.0, "marker_fill": "full",
    "markeredgewidth": 1.0, "markevery": 1,
    "step_where": "mid",
    "baseline": 0.0,           # sticks / area baseline (moves with the Y offset)
    "fill_alpha": 0.3,
    "x_offset": 0.0, "y_offset": 0.0, "y_scale": 1.0,
    "show_errors": True, "capsize": 2.0, "elinewidth": 1.0,
    "zorder": 2.0, "rasterized": False,
    "tag": "", "tag_x": None, "tag_dy": 0.0, "tag_size": 10.0,
    "tag_color": None, "tag_ha": "left",
}

# Per-dataset bookkeeping saved with the data (not style).  "format" holds the
# import options (separator, columns, ...) used to read the file again.
DEFAULT_META = {"source": "", "columns": "", "loaded": "", "format": None,
                "curvemole": None}     # where a CurveMole curve or fit function comes from

# Settings sections that form the "style" of a graph (what "save style as
# default" stores); "export" and "view" are also kept.
STYLE_SECTIONS = ["figure", "fonts", "title", "xlabel", "ylabel", "xaxis",
                  "yaxis", "frame", "grid", "legend", "export"]


def default_settings():
    return copy.deepcopy(DEFAULT_SETTINGS)


def default_style():
    return copy.deepcopy(DEFAULT_STYLE)


# ---------------------------------------------------------------- choice lists
# (value, label) pairs used by the dialogs.

KINDS = [("line", "Line"), ("scatter", "Dots / markers"),
         ("line+markers", "Line + markers"), ("steps", "Steps (histogram)"),
         ("sticks", "Sticks (vertical bars)"), ("area", "Filled area"),
         ("band", "Band (y \u00b1 error)")]

LINESTYLES = [("-", "solid"), ("--", "dashed"), (":", "dotted"),
              ("-.", "dash-dot"), ("None", "none")]

MARKERS = [("o", "circle"), ("s", "square"), ("^", "triangle up"),
           ("v", "triangle down"), ("<", "triangle left"), (">", "triangle right"),
           ("D", "diamond"), ("d", "thin diamond"), ("p", "pentagon"),
           ("h", "hexagon"), ("*", "star"), ("+", "plus"), ("x", "cross"),
           (".", "point"), (",", "pixel"), ("|", "vertical line"),
           ("_", "horizontal line"), ("None", "none")]

MARKER_FILL = [("full", "filled"), ("none", "hollow")]

STEP_WHERE = [("pre", "pre"), ("mid", "mid"), ("post", "post")]

WEIGHTS = [("normal", "normal"), ("light", "light"), ("semibold", "semibold"),
           ("bold", "bold"), ("heavy", "heavy")]

FONT_STYLES = [("normal", "normal"), ("italic", "italic"), ("oblique", "oblique")]

WATERFALL_LEVEL = [("end", "right end of the curve"), ("max", "top of the curve"),
                   ("min", "bottom of the curve")]

TITLE_LOC = [("center", "center"), ("left", "left"), ("right", "right")]

SCALES = [("linear", "linear"), ("log", "logarithmic"), ("symlog", "symmetric log")]

MINOR = [("auto", "automatic"), ("none", "none"), ("2", "2 subdivisions"),
         ("4", "4 subdivisions"), ("5", "5 subdivisions"), ("10", "10 subdivisions")]

TICK_DIR = [("in", "inside"), ("out", "outside"), ("inout", "crossing")]

TICK_FORMAT = [("auto", "automatic"), ("plain", "plain numbers (no offset)"),
               ("sci", "scientific (x10^n)"), ("fixed", "fixed decimals")]

GRID_AXIS = [("both", "both"), ("x", "x only"), ("y", "y only")]

LEGEND_LOC = [("best", "best"), ("upper right", "upper right"), ("upper left", "upper left"),
              ("lower left", "lower left"), ("lower right", "lower right"),
              ("right", "right"), ("center left", "center left"),
              ("center right", "center right"), ("lower center", "lower center"),
              ("upper center", "upper center"), ("center", "center"),
              ("outside right", "outside, right"), ("outside top", "outside, top"),
              ("custom", "custom (drag it with the mouse)")]

LAYOUTS = [("tight", "automatic (tight)"),
           ("constrained", "automatic (constrained)"),
           ("manual", "manual margins")]

EXPORT_FORMATS = [("pdf", "PDF"), ("png", "PNG"), ("svg", "SVG"), ("eps", "EPS")]

EXPORT_BBOX = [("figure", "exact size"), ("tight", "crop to content")]

PDF_FONTTYPE = [(42, "TrueType (Type 42)"), (3, "Type 3")]

SVG_TEXT = [("path", "text as paths"), ("none", "text as text")]

TAG_HA = [("left", "left"), ("center", "center"), ("right", "right")]

DRAG_MODES = [("off", "Off"), ("x", "X only"), ("y", "Y only"), ("xy", "X and Y")]

BREAK_SIZE = [("range", "by range"), ("equal", "equal"), ("custom", "custom ratios")]
BREAK_MARK = [("slash", "slash  /"), ("double", "double  //"), ("none", "none (gap only)")]
SEP_UNITS = [("abs", "absolute"), ("pct", "% of curve height")]
SEP_UNITS_X = [("abs", "absolute"), ("pct", "% of X range")]

COLORMAPS = ["viridis", "plasma", "inferno", "magma", "cividis", "turbo",
             "coolwarm", "RdBu", "Spectral", "jet", "rainbow", "Blues", "Reds",
             "Greens", "Greys", "Purples", "Oranges", "cool", "autumn", "winter",
             "tab10", "tab20", "Dark2", "Set1"]
