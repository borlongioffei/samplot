# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Field lists for the dialogs, plus the column-chooser used when loading data."""

import tkinter as tk
from tkinter import ttk

from . import defaults as D
from .forms import Field as F

POS = dict(minv=0.0)


def _text_group(sec, title, with_text=True, extra=()):
    fields = []
    if with_text:
        fields.append(F(f"{sec}.text", "Text", "str", width=34))
    fields += [
        F(f"{sec}.size", "Size (pt)", "float", minv=1),
        F(f"{sec}.bold", "Bold", "bool"),
        F(f"{sec}.style", "Style", "choice", D.FONT_STYLES),
        F(f"{sec}.color", "Colour", "color"),
    ]
    return (title, fields + list(extra))


def _axis_page(a, name):
    return (f"{name} axis", 2, [
        ("Range", [
            F(f"{a}.min", "Minimum", "optfloat", hint="blank = auto"),
            F(f"{a}.max", "Maximum", "optfloat", hint="blank = auto"),
            F(f"{a}.margin", "Auto margin (fraction)", "float", minv=0),
            F(f"{a}.invert", "Reversed direction", "bool"),
            F(f"{a}.scale", "Scale", "choice", D.SCALES),
        ]),
        ("Tick marks", [
            F(f"{a}.major_step", "Major tick step", "optfloat", minv=0, hint="blank = auto"),
            F(f"{a}.minor", "Minor ticks", "choice", D.MINOR),
            F(f"{a}.direction", "Direction", "choice", D.TICK_DIR),
            F(f"{a}.major_length", "Major length (pt)", "float", **POS),
            F(f"{a}.major_width", "Major width (pt)", "float", **POS),
            F(f"{a}.minor_length", "Minor length (pt)", "float", **POS),
            F(f"{a}.minor_width", "Minor width (pt)", "float", **POS),
            F(f"{a}.mirror", "Ticks on opposite side", "bool"),
            F(f"{a}.tickcolor", "Tick colour", "color"),
        ]),
        ("Tick labels (numbers)", [
            F(f"{a}.show_labels", "Show numbers", "bool"),
            F(f"{a}.labelsize", "Size (pt)", "float", minv=1),
            F(f"{a}.bold", "Bold", "bool"),
            F(f"{a}.labelcolor", "Colour", "color"),
            F(f"{a}.format", "Format", "choice", D.TICK_FORMAT),
            F(f"{a}.decimals", "Decimals (fixed format)", "int", minv=0, maxv=12),
        ]),
    ])


def graph_pages():
    return [
        ("Figure", 2, [
            ("Size", [
                F("figure.width_cm", "Width (cm)", "float", minv=1, maxv=200),
                F("figure.height_cm", "Height (cm)", "float", minv=1, maxv=200),
            ]),
            ("Colours", [
                F("figure.facecolor", "Figure background", "color"),
                F("figure.axes_facecolor", "Plot area background", "color"),
            ]),
            ("Layout", [
                F("figure.layout", "Margins", "choice", D.LAYOUTS),
                F("figure.pad", "Tight padding", "float", minv=0, hint="x font size"),
                F("figure.left", "Left edge", "float", minv=0, maxv=1, hint="manual, 0-1"),
                F("figure.right", "Right edge", "float", minv=0, maxv=1, hint="manual, 0-1"),
                F("figure.bottom", "Bottom edge", "float", minv=0, maxv=1, hint="manual, 0-1"),
                F("figure.top", "Top edge", "float", minv=0, maxv=1, hint="manual, 0-1"),
            ]),
        ]),
        ("Fonts", 2, [
            ("One font for the whole graph", [
                F("fonts.family", "Font family", "font", hint="also for $...$ math"),
                F("fonts.math_italic", "Italic letters in $...$", "bool"),
                F("fonts.unicode_minus", "Typographic minus sign", "bool"),
            ]),
            ("Sizes (pt)", [
                F("title.size", "Title", "float", minv=1),
                F("xlabel.size", "X axis label", "float", minv=1),
                F("ylabel.size", "Y axis label", "float", minv=1),
                F("xaxis.labelsize", "X tick numbers", "float", minv=1),
                F("yaxis.labelsize", "Y tick numbers", "float", minv=1),
                F("legend.size", "Legend", "float", minv=1),
                F("legend.title_size", "Legend title", "float", minv=1),
            ]),
            ("Bold", [
                F("title.bold", "Title", "bool"),
                F("xlabel.bold", "X axis label", "bool"),
                F("ylabel.bold", "Y axis label", "bool"),
                F("xaxis.bold", "X tick numbers", "bool"),
                F("yaxis.bold", "Y tick numbers", "bool"),
                F("legend.bold", "Legend and labels", "bool"),
            ]),
        ]),
        ("Title", 1, [
            _text_group("title", "Title", extra=[
                F("title.loc", "Position", "choice", D.TITLE_LOC),
                F("title.pad", "Distance from plot (pt)", "float"),
            ]),
        ]),
        ("Axis labels", 1, [
            _text_group("xlabel", "X axis label", extra=[
                F("xlabel.pad", "Distance from axis (pt)", "float")]),
            _text_group("ylabel", "Y axis label", extra=[
                F("ylabel.pad", "Distance from axis (pt)", "float")]),
        ]),
        _axis_page("xaxis", "X"),
        _axis_page("yaxis", "Y"),
        ("Frame & grid", 2, [
            ("Frame (axes box)", [
                F("frame.linewidth", "Line width (pt)", "float", **POS),
                F("frame.color", "Colour", "color"),
                F("frame.left", "Left side", "bool"),
                F("frame.right", "Right side", "bool"),
                F("frame.bottom", "Bottom side", "bool"),
                F("frame.top", "Top side", "bool"),
            ]),
            ("Grid", [
                F("grid.major", "Major grid lines", "bool"),
                F("grid.minor", "Minor grid lines", "bool"),
                F("grid.axis", "Directions", "choice", D.GRID_AXIS),
                F("grid.color", "Colour", "color"),
                F("grid.linestyle", "Line style", "choice", D.LINESTYLES[:4]),
                F("grid.linewidth", "Line width (pt)", "float", **POS),
                F("grid.alpha", "Opacity", "float", minv=0, maxv=1),
            ]),
        ]),
        broken_page(),
        ("Legend", 2, [
            ("Position and content", [
                F("legend.show", "Show legend", "bool"),
                F("legend.loc", "Position", "choice", D.LEGEND_LOC),
                F("legend.x", "Custom x", "float", hint="axes fraction"),
                F("legend.y", "Custom y", "float", hint="axes fraction"),
                F("legend.ncols", "Columns", "int", minv=1, maxv=20),
                F("legend.reverse", "Reverse order", "bool"),
                F("legend.title", "Title", "str", width=24),
            ]),
            ("Labels beside the curves (waterfall)", [
                F("legend.waterfall", "Labels beside the curves", "bool"),
                F("legend.waterfall_dx", "X offset (pt)", "float", minv=0, hint="from the right edge"),
                F("legend.waterfall_dy", "Y offset (pt)", "float", hint="above the curve"),
                F("legend.waterfall_level", "Height of the curve", "choice", D.WATERFALL_LEVEL),
            ]),
            ("Text", [
                F("legend.size", "Size (pt)", "float", minv=1),
                F("legend.bold", "Bold", "bool"),
                F("legend.title_size", "Title size (pt)", "float", minv=1),
                F("legend.textcolor", "Text colour", "color"),
                F("legend.color_by_line", "Text in curve colour", "bool"),
            ]),
            ("Frame", [
                F("legend.frame", "Draw frame", "bool"),
                F("legend.fancybox", "Rounded corners", "bool"),
                F("legend.shadow", "Shadow", "bool"),
                F("legend.framealpha", "Opacity", "float", minv=0, maxv=1),
                F("legend.facecolor", "Background", "color"),
                F("legend.edgecolor", "Edge colour", "color"),
            ]),
            ("Spacing", [
                F("legend.handlelength", "Line sample length", "float", **POS),
                F("legend.markerscale", "Marker scale", "float", **POS),
                F("legend.labelspacing", "Row spacing", "float", **POS),
                F("legend.columnspacing", "Column spacing", "float", **POS),
                F("legend.borderpad", "Inner padding", "float", **POS),
            ]),
        ]),
    ]


def broken_groups():
    """Fields of the broken-axis settings (also used by the tool tab)."""
    def brk(a, k):
        return [F(f"broken.{a}_break{k}_from", f"Break {k}: from", "optfloat", width=8),
                F(f"broken.{a}_break{k}_to", "to", "optfloat", width=8)]
    groups = []
    for a, name in (("x", "X"), ("y", "Y")):
        rows = [[F(f"broken.{a}_on", f"Break the {name} axis", "bool")]]
        rows += [brk(a, k) for k in (1, 2, 3)]
        groups.append((f"{name} axis breaks (plotted units)", rows))
    groups.append(("Piece sizes and gap", [
        [F("broken.x_size", "X widths", "choice", D.BREAK_SIZE, width=12),
         F("broken.x_ratios", "ratios", "str", width=10)],
        [F("broken.y_size", "Y heights", "choice", D.BREAK_SIZE, width=12),
         F("broken.y_ratios", "ratios", "str", width=10)],
        [F("broken.gap", "Gap (%)", "float", minv=0, maxv=30, width=6)],
    ]))
    groups.append(("Break marks", [
        [F("broken.mark", "Style", "choice", D.BREAK_MARK, width=14, span=3)],
        [F("broken.mark_size", "Size (pt)", "float", minv=0, width=5),
         F("broken.mark_angle", "Angle (\u00b0)", "float", minv=5, maxv=90, width=5)],
        [F("broken.mark_width", "Width (pt)", "float", minv=0, width=5),
         F("broken.mark_color", "Colour", "color")],
        [F("broken.hide_inner_spines", "Hide inner lines", "bool"),
         F("broken.inner_ticks", "Inner ticks", "bool")],
    ]))
    return groups


def broken_page():
    """Same fields as broken_groups(), one per line, for the Graph settings dialog."""
    groups = []
    for title, rows in broken_groups():
        groups.append((title, [f for row in rows for f in row]))
    return ("Broken axes", 2, groups)


def export_pages():
    return [("Export", 2, [
        ("Size (same as Graph > Figure)", [
            F("figure.width_cm", "Width (cm)", "float", minv=1, maxv=200),
            F("figure.height_cm", "Height (cm)", "float", minv=1, maxv=200),
        ]),
        ("Output", [
            F("export.format", "Format", "choice", D.EXPORT_FORMATS),
            F("export.dpi", "Resolution (dpi)", "int", minv=10, maxv=2400,
              hint="PNG / rasterized parts"),
            F("export.transparent", "Transparent background", "bool"),
            F("export.bbox", "Page", "choice", D.EXPORT_BBOX),
            F("export.pad_inches", "Crop padding (inch)", "float", minv=0),
        ]),
        ("Fonts in the file", [
            F("export.pdf_fonttype", "PDF / EPS fonts", "choice", D.PDF_FONTTYPE),
            F("export.svg_text", "SVG text", "choice", D.SVG_TEXT),
        ]),
        ("Document properties (PDF / PNG / SVG)", [
            F("export.meta_title", "Title", "str", width=28),
            F("export.meta_author", "Author", "str", width=28),
            F("export.meta_subject", "Subject", "str", width=28),
            F("export.meta_keywords", "Keywords", "str", width=28),
        ]),
    ])]


def dataset_pages():
    return [
        ("Style", 2, [
            ("General", [
                F("label", "Legend label", "str", width=30, hint="blank = not in legend"),
                F("visible", "Visible", "bool"),
                F("in_legend", "Show in legend", "bool"),
                F("kind", "Plot type", "choice", D.KINDS),
                F("color", "Colour", "color"),
                F("alpha", "Opacity", "float", minv=0, maxv=1),
            ]),
            ("Line", [
                F("linestyle", "Line style", "choice", D.LINESTYLES),
                F("linewidth", "Line width (pt)", "float", **POS),
                F("step_where", "Step position", "choice", D.STEP_WHERE),
            ]),
            ("Markers", [
                F("marker", "Marker", "choice", D.MARKERS, icons="marker"),
                F("markersize", "Size (pt)", "float", **POS),
                F("marker_fill", "Fill", "choice", D.MARKER_FILL),
                F("markeredgewidth", "Edge width (pt)", "float", **POS),
                F("markevery", "Draw every N points", "int", minv=1),
            ]),
            ("Sticks / filled area", [
                F("baseline", "Baseline (data units)", "float",
                  hint="moves with the offset"),
                F("fill_alpha", "Fill opacity", "float", minv=0, maxv=1),
            ]),
        ]),
        ("Position", 1, [
            ("Shift and scale  (plotted = data x scale + offset)", [
                F("x_offset", "X offset (added to x)", "float", width=16),
                F("y_offset", "Y offset (added to y)", "float", width=16),
                F("y_scale", "Y multiplied by", "float", width=16),
            ]),
            ("Drawing order", [
                F("zorder", "Layer (higher = in front)", "float"),
                F("rasterized", "Rasterize in vector files", "bool",
                  hint="for very large datasets"),
            ]),
        ]),
        ("Error bars", 1, [
            ("Error bars (only if an error column was loaded)", [
                F("show_errors", "Show error bars", "bool"),
                F("capsize", "Cap size (pt)", "float", **POS),
                F("elinewidth", "Line width (pt)", "float", **POS),
            ]),
        ]),
        ("Tag", 1, [
            ("Text label next to the curve (e.g. pressure in a waterfall)", [
                F("tag", "Text", "str", width=30, hint="blank = no tag"),
                F("tag_x", "At x (data units)", "optfloat", hint="blank = right end"),
                F("tag_dy", "Vertical shift (data units)", "float"),
                F("tag_size", "Size (pt)", "float", minv=1),
                F("tag_color", "Colour", "optcolor", hint="blank = curve colour"),
                F("tag_ha", "Alignment", "choice", D.TAG_HA),
            ]),
        ]),
    ]


TARGETS = [("visible", "all visible datasets"), ("selected", "selected datasets")]


def waterfall_pages():
    return [("Waterfall", 1, [
        ("Stack the curves: offset(i) = first + i x step", [
            F("target", "Apply to", "choice", TARGETS),
            F("y_step", "Y step", "float", width=16),
            F("x_step", "X step", "float", width=16),
            F("y_first", "First Y offset", "float", width=16),
            F("x_first", "First X offset", "float", width=16),
            F("reverse", "Reverse order (first in list on top)", "bool"),
        ]),
    ])]


def shift_pages():
    return [("Shift", 1, [
        ("Added to the current offsets of the selected datasets", [
            F("dx", "Add to X", "float", width=16, hint="negative to subtract"),
            F("dy", "Add to Y", "float", width=16, hint="negative to subtract"),
            F("yscale", "Multiply Y scale by", "float", width=16),
        ]),
    ])]


def colormap_pages():
    return [("Colours", 1, [
        ("Colour the datasets along a colour map, in list order", [
            F("target", "Apply to", "choice", TARGETS),
            F("cmap", "Colour map", "choice", [(c, c) for c in D.COLORMAPS]),
            F("start", "Start (0-1)", "float", minv=0, maxv=1),
            F("end", "End (0-1)", "float", minv=0, maxv=1),
            F("reverse", "Reverse", "bool"),
        ]),
    ])]


class ColumnDialog(tk.Toplevel):
    """Choose X / Y / error columns for a file with more than two columns.

    result: None (cancel all), "skip", or (xcol, [ycols], ecol, apply_to_all)
    xcol / ecol are -1 for "row number" / "none"."""

    def __init__(self, parent, filename, table, more_files):
        super().__init__(parent)
        self.title("Choose columns")
        self.transient(parent)
        self.result = None
        names = [f"{i + 1}: {n}" for i, n in enumerate(table.names)]
        ttk.Label(self, text=f"{filename}\n{table.info}", padding=8, justify="left").pack(fill="x")

        prev = ttk.Treeview(self, columns=list(range(table.ncols)), show="headings", height=6)
        for i, n in enumerate(names):
            prev.heading(i, text=n)
            prev.column(i, width=90, anchor="e")
        for row in table.data[:8]:
            prev.insert("", "end", values=[f"{v:.6g}" for v in row])
        prev.pack(fill="x", padx=8)

        body = ttk.Frame(self, padding=8)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="X column").grid(row=0, column=0, sticky="w")
        self.xvar = tk.StringVar(value=names[0])
        ttk.Combobox(body, textvariable=self.xvar, values=["row number"] + names,
                     state="readonly", width=24).grid(row=0, column=1, sticky="w", pady=2)
        ttk.Label(body, text="Y column(s)\n(one dataset each)").grid(row=1, column=0, sticky="nw")
        self.ylist = tk.Listbox(body, selectmode="extended", height=min(8, len(names)),
                                exportselection=False, width=26)
        for n in names:
            self.ylist.insert("end", n)
        self.ylist.selection_set(1)
        self.ylist.grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(body, text="Y error column").grid(row=2, column=0, sticky="w")
        guess = "none"
        if table.ncols >= 3:
            low = table.names[2].lower()
            if any(k in low for k in ("err", "sig", "std", "unc", "dev")):
                guess = names[2]
        self.evar = tk.StringVar(value=guess)
        ttk.Combobox(body, textvariable=self.evar, values=["none"] + names,
                     state="readonly", width=24).grid(row=2, column=1, sticky="w", pady=2)
        self.allvar = tk.BooleanVar(value=False)
        if more_files:
            ttk.Checkbutton(body, text="Use the same choice for the next files "
                            "with the same number of columns",
                            variable=self.allvar).grid(row=3, column=0, columnspan=2,
                                                       sticky="w", pady=(8, 0))
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Cancel all", command=self.destroy).pack(side="right")
        if more_files:
            ttk.Button(bar, text="Skip this file", command=self._skip).pack(side="right", padx=4)
        ttk.Button(bar, text="Load", command=self._ok).pack(side="right", padx=4)
        self.names = names
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()
        self.wait_window(self)

    def _ok(self):
        xs = self.xvar.get()
        xcol = -1 if xs == "row number" else self.names.index(xs)
        ycols = list(self.ylist.curselection())
        if not ycols:
            return
        es = self.evar.get()
        ecol = -1 if es == "none" else self.names.index(es)
        self.result = (xcol, ycols, ecol, self.allvar.get())
        self.destroy()

    def _skip(self):
        self.result = "skip"
        self.destroy()
