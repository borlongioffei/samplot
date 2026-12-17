# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Main window: side panel (dataset list, tool tabs), canvas, table window, mouse
tools (drag curves, delete or move data points), undo/redo, files."""

import copy
import json
import os
import re
import time
import traceback
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.colors as mcolors  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_tkagg import (  # noqa: E402
    FigureCanvasTkAgg, NavigationToolbar2Tk)
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.transforms import Affine2D  # noqa: E402

from . import curvemole as cmole  # noqa: E402
from . import dataio, dialogs, projectio, schema  # noqa: E402
from . import defaults as D  # noqa: E402
from .desktop import icon_path  # noqa: E402
from .filedialogs import ask_open_file, ask_open_files, ask_save_file  # noqa: E402
from .forms import Field as F  # noqa: E402
from .cmimport import CurveMoleDialog  # noqa: E402
from .forms import PropertyDialog  # noqa: E402
from .importer import ImportDialog, Source  # noqa: E402
from .model import Dataset, Project, merge_settings  # noqa: E402
from .render import CM, export_figure, render  # noqa: E402
from .ribbon import Btn, Custom, Info, ToolTabs, combo, radio_row  # noqa: E402
from .sheet import CalcDialog, TableWindow  # noqa: E402

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "samplot")
STYLE_FILE = os.path.join(CONFIG_DIR, "default_style.sam")
PROJECT_EXT = (".sam", ".samplot", ".xyp")       # .samplot / .xyp: pre-release names
PROJECT_TYPES = [("samplot project", "*.sam"), ("Text files", "*.txt"), ("All files", "*")]
DATA_TYPES = [("Data files", "*.txt *.dat *.csv *.tsv *.xy *.xye *.chi *.asc *.prn *.out"),
              ("All files", "*")]
ZOOMS = ["Fit", "50%", "75%", "100%", "125%", "150%", "200%", "300%"]
SHORT_KIND = {"line": "line", "scatter": "dots", "line+markers": "line+mk",
              "steps": "steps", "sticks": "sticks", "area": "area", "band": "band"}
CURVEMOLE_TYPES = [("CurveMole project or analysis export",
                    "*.fitproj *.zip manifest.json *.csv"),
                   ("CurveMole project", "*.fitproj"), ("Zipped analysis export", "*.zip"),
                   ("All files", "*")]
NOT_STYLE = {("xaxis", "min"), ("xaxis", "max"), ("yaxis", "min"), ("yaxis", "max")}
SKULL = "pirate"          # X11 cursor: skull and crossbones
POINTS_TAB = "Move data points"
AXES_TAB = "Axes"
POINT_MODES = [("off", "Off"), ("kill", "\u2620 Delete"), ("move", "\u2725 Move")]
MOVE_DIRS = [("y", "Only Y"), ("x", "Only X"), ("xy", "Free")]
MOVE_CURSORS = {"y": "sb_v_double_arrow", "x": "sb_h_double_arrow", "xy": "fleur"}
MAX_CANVAS_PX = 4000      # largest side of the canvas on screen, in pixels
SIDE_WIDTH = 400          # default width of the side panel, pixels
LIST_HEIGHT = 210         # default height of the dataset list, pixels
LAYOUT_FILE = os.path.join(CONFIG_DIR, "layout.json")
DM_TAB = "Dataset manager"

LOCAL_DEFAULTS = dict(sep_y=100.0, sep_y_unit="pct", sep_x=0.0, sep_x_unit="abs",
                      sep_keep=True, sep_reverse=False, add_x=0.0, add_y=0.0, mul_y=1.0,
                      nested_alone=False)    # drag the lines of a group one by one

GUIDE = """\
THE WINDOW
  The graph is on the right; the side panel on the left has the dataset list
  and, below it, the tool tabs.  Changing tab never moves the graph.  Drag
  the dividers to share the room as you like (it is remembered).  F9 hides
  the side panel, F10 the dataset list.

CURVEMOLE (Data tab, or File > Import CurveMole project)
  Data fitted with CurveMole (github.com/SebRoLENS/curvemole): open its
  project (.fitproj, needs CurveMole installed) or its analysis export
  (the manifest.json of the exported folder, or the folder zipped).  A window
  lists every curve with its fit functions nested under it: choose what to
  import and what to draw.  In the list each curve keeps its fit, functions,
  confidence band, residuals and excluded points nested under it: they move
  and scale with it, each one with its own style.  Ticking a curve shows or
  hides the whole group (Ctrl+click: only that line).  To move a single
  function: Ctrl+drag it, or tick "Fit lines move on their own" (Arrange
  tab); the arrow keys move the lines selected in the list.  Reload from CurveMole
  updates the values after a new fit, keeping the styles.

DATASETS
  Every loaded file is a dataset: a table with all the columns of the file.
  Its curve uses one column as X and one as Y (and optionally one as Y error).
  The list shows the datasets; the tick decides if a dataset is drawn
  (unticked datasets stay in memory).  Order in the list = drawing, legend
  and waterfall order.

LOADING (tab Data, or Ctrl+L)
  A preview window shows the first lines of the file coloured by how they
  will be read, the table and a small plot.  Separator, decimal mark, lines
  to skip, comment marks, column names and the X / Y / error columns can be
  changed there and the preview updates at once.  Untick a file to load it
  without drawing it.  Reload re-reads a file with the same settings.

DATASET MANAGER (tab)
  Opens the table of the selected dataset in its own window.  Double-click a
  cell to edit it.  Choose the X, Y and error columns, add or delete columns
  and rows, and compute columns with formulas (Calculate): col("A") or A is a
  column, i the row number, any numpy function.  Clone a dataset to work on a
  copy without loading the file again.

CURVES, ARRANGE (tabs)
  Style of the selected datasets.  Drag mode Off / X / Y / XY: click near a
  curve and drag it; arrow keys move the selection by 1 pixel (Shift: 10).
  Separation: stack the selected curves with a step given as a value or as a
  percentage of the tallest curve.  Shift, normalise, reset offsets.

MOVE DATA POINTS (tab)
  Works only while this tab is open, on the datasets selected in the list:
  their curves are drawn as dots.  Choose what the mouse does:
    Delete (Ctrl+K): the cursor becomes a skull; double-click a dot to delete
      that point.  Deleted points are only hidden: they stay in the data and
      can be restored.
    Move: drag a dot to change its value in the table, only in Y (default),
      only in X, or freely.
  Ctrl+Z undoes both.

ZOOM AND HOME (toolbar at the bottom left)
  In the Axes tab the zoom lens and the pan hand set the From / To values of
  the axes.  In every other tab they only change the view for a while (e.g.
  to look closely at a point before deleting it): the project and the export
  keep the ranges of the Axes tab.  The Home button always goes back to the
  ranges written in the Axes tab.  Autoscale (Axes tab, Ctrl+R) empties them.

AXES, BROKEN AXIS, TEXT & LEGEND, FIGURE & EXPORT (tabs)
  Ranges, scales, labels, ticks; up to 3 breaks on each axis, each given by
  where it starts and where it ends, with all the details of the break marks;
  title, fonts, legend (drag it with the mouse); figure size in cm, export to
  PDF / SVG / EPS / PNG.  The Graph menu opens dialogs with every setting.
  Math text: $\\Delta\\nu$ (cm$^{-1}$), $P$ (GPa), $\\mathrm{H_2O}$.
  One font for the whole graph (Arial by default), math text included: only
  the sizes differ; each kind of text can be set in bold.

WATERFALL LABELS (Text & legend tab)
  "Each label beside its curve" replaces the legend box: each curve's label
  inside the frame on the right, at the height of the curve; the labels
  follow the curves.  Drag a label to move them all.

Every change can be undone with Ctrl+Z.
"""


class NavToolbar(NavigationToolbar2Tk):
    toolitems = [t for t in NavigationToolbar2Tk.toolitems
                 if t[0] in ("Home", "Back", "Forward", "Pan", "Zoom", None)]

    def __init__(self, canvas, window, app):
        self.app = app
        self._before = None
        super().__init__(canvas, window, pack_toolbar=False)

    def set_message(self, s):
        if hasattr(self, "app"):
            self.app.set_coords(s)

    def _lims(self):
        return self.app.view_limits()

    def press_pan(self, event):
        self._before = self._lims()
        super().press_pan(event)

    def press_zoom(self, event):
        self._before = self._lims()
        super().press_zoom(event)

    def release_pan(self, event):
        super().release_pan(event)
        self.app.view_changed(self._before)

    def release_zoom(self, event):
        super().release_zoom(event)
        self.app.view_changed(self._before)

    def home(self, *args):
        self.app.home_view()

    def back(self, *args):
        before = self._lims()
        super().back(*args)
        self.app.view_changed(before)

    def forward(self, *args):
        before = self._lims()
        super().forward(*args)
        self.app.view_changed(before)


class DatasetDialog(PropertyDialog):
    def __init__(self, app, ids):
        self.ids = list(ids)
        self.app = app
        super().__init__(
            app, "Dataset properties", dialogs.dataset_pages(),
            getter=lambda k: self._get(k),
            applier=lambda ch: app.apply_style(self.ids, ch),
            header=self._header(), defaults=self._default)

    def _datasets(self):
        return [d for d in (self.app.project.get(i) for i in self.ids) if d is not None]

    def _get(self, key):
        ds = self._datasets()
        return ds[0].style[key] if ds else D.DEFAULT_STYLE[key]

    def _default(self, key):
        if key in ("label", "color", "x_offset", "y_offset", "y_scale", "tag", "visible"):
            return self._get(key)
        return D.DEFAULT_STYLE[key]

    def _header(self):
        ds = self._datasets()
        if len(ds) == 1:
            d = ds[0]
            err = f", error column {d.names[d.ecol]}" if d.ecol >= 0 else ""
            src = d.meta.get("source") or "-"
            return (f"{d.label or '(no label)'}  -  {d.nrows} rows x {d.ncols} columns, "
                    f"X = {d.column_label(d.xcol)}, Y = {d.column_label(d.ycol)}{err}\n"
                    f"source: {src}")
        names = ", ".join(d.label or "?" for d in ds[:6]) + (" ..." if len(ds) > 6 else "")
        return (f"{len(ds)} datasets: {names}\n"
                "Only the fields you change are applied to all of them.")

    def sync(self):
        if not self._datasets():
            self.close()
            return
        self.ids = [d.id for d in self._datasets()]
        self.header.configure(text=self._header())
        super().sync()


class App:
    def __init__(self, root, args=(), ask_import=True):
        self.root = root
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self.project = Project()
        self._apply_default_style(self.project)
        self.path = None
        self.modified = False
        self.undo_stack, self.redo_stack = [], []
        self._undo_tag, self._undo_time = None, 0.0
        self.open_dialogs = []
        self.graph_dialog = self.export_dialog = None
        self.result = None
        self._drag = None
        self.view_override = None     # temporary zoom outside the Axes tab
        self._legend_press = None
        self._label_drag = None       # waterfall labels being dragged
        self._canvas_px = None
        self._hover_t = 0.0
        self._recovering = False
        self._setting_vars = False
        self._sel_job = None
        self._fit_job = None
        self._last_dir = os.getcwd()
        self.last_fmt, self.last_cols = None, None
        self.local = dict(LOCAL_DEFAULTS)
        self.screen_dpi = float(root.winfo_fpixels("1i")) or 96.0

        self.drag_var = tk.StringVar(value="off")
        self.zoom_var = tk.StringVar(value="Fit")
        self.points_var = tk.StringVar(value="off")     # mouse on the points: off/kill/move
        self.move_dir_var = tk.StringVar(value="y")     # moving points: y / x / xy
        self.data_info = tk.StringVar()
        self.cm_info = tk.StringVar()
        self.dm_info = tk.StringVar()
        self.sep_info = tk.StringVar()
        self.kill_info = tk.StringVar()
        self.dm_x, self.dm_y, self.dm_e = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.dm_col, self.dm_title = tk.StringVar(), tk.StringVar()
        self._dm_cbs = {}

        self._build_layout()
        self._build_menus()
        self._bind_keys()
        self.drag_var.trace_add("write", lambda *a: self._drag_mode_changed())
        self.zoom_var.trace_add("write", lambda *a: self._zoom_changed())
        self.points_var.trace_add("write", lambda *a: self._points_mode_changed())
        self.move_dir_var.trace_add("write", lambda *a: self._move_dir_changed())
        self._pdrag = None
        try:
            self.cw.configure(cursor=SKULL)
            self.skull = SKULL
        except tk.TclError:
            self.skull = "X_cursor"
        self.cw.configure(cursor="")
        self._sync_view_vars()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self._update_title()
        self.refresh_tree()
        self.redraw()
        self.refresh_panels()
        self.set_status("Load data with the Data tab or Ctrl+L.  Help > Quick guide (F1).")

        self._restore_layout()

        projects = [a for a in args if a.lower().endswith(PROJECT_EXT)]
        data = [a for a in args if not a.lower().endswith(PROJECT_EXT)]
        if projects:
            root.after(100, lambda: self.open_project(projects[0], ask=False))
        elif data:
            root.after(300, lambda: self.import_files(data, ask=ask_import))

    # ================================================================ layout
    def _build_layout(self):
        """Side panel (dataset list + tool tabs) on the left, the graph on all
        the rest.  Changing tab only changes the side panel: the graph never
        moves.  The data table opens in its own window."""
        root = self.root
        sbar = ttk.Frame(root, relief="sunken", padding=(2, 0))
        sbar.pack(side="bottom", fill="x")
        self.main_pw = ttk.PanedWindow(root, orient="horizontal")
        self.main_pw.pack(fill="both", expand=True)
        self.side = ttk.PanedWindow(self.main_pw, orient="vertical")
        vf = ttk.Frame(self.main_pw)
        self.main_pw.add(self.side, weight=0)
        self.main_pw.add(vf, weight=1)

        # ---- dataset list (top of the side panel)
        self.left = ttk.Frame(self.side, padding=(4, 2))
        self.side.add(self.left, weight=1)
        ttk.Label(self.left, text="Datasets   (\u2713 = drawn)",
                  font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        tf = ttk.Frame(self.left)
        tf.pack(fill="both", expand=True)
        # the label is in the tree column: datasets nested under another one
        # (e.g. the fit functions of a CurveMole curve) are indented under it
        cols = ("vis", "kind", "dx", "dy")
        self.tree = ttk.Treeview(tf, columns=cols, show="tree headings", selectmode="extended",
                                 height=6)
        self.tree.heading("#0", text="Label", anchor="w")
        self.tree.column("#0", width=150, minwidth=60, stretch=True)
        for c, text, w, anchor in (("vis", "\u2713", 26, "center"), ("kind", "Type", 50, "w"),
                                   ("dx", "X offset", 62, "e"), ("dy", "Y offset", 62, "e")):
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w, minwidth=20, anchor=anchor, stretch=False)
        self._closed = set()                     # groups folded in the list
        self.tree.bind("<<TreeviewOpen>>", lambda e: self._closed.discard(self.tree.focus()))
        self.tree.bind("<<TreeviewClose>>", lambda e: self._closed.add(self.tree.focus()))
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self._tree_click)
        self.tree.bind("<Double-1>", lambda e: self.dataset_dialog())
        self.tree.bind("<Return>", lambda e: self.dataset_dialog())
        self.tree.bind("<Delete>", lambda e: self.remove_selected())
        self.tree.bind("<space>", lambda e: (self.toggle_selected(), "break")[1])
        self.tree.bind("<Button-3>", self._tree_menu)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._selection_changed())

        # ---- tool tabs (bottom of the side panel)
        tools = ttk.Frame(self.side, padding=(4, 4, 2, 2))
        self.side.add(tools, weight=3)
        self.tabs = ToolTabs(tools, self)
        self.tabs.pack(fill="both", expand=True)

        # ---- the graph: canvas inside a scrollable grey "desk"
        self.view = tk.Canvas(vf, background="#9a9a9a", highlightthickness=0)
        hs = ttk.Scrollbar(vf, orient="horizontal", command=self.view.xview)
        vs = ttk.Scrollbar(vf, orient="vertical", command=self.view.yview)
        self.view.configure(xscrollcommand=hs.set, yscrollcommand=vs.set)
        self.view.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        vf.rowconfigure(0, weight=1)
        vf.columnconfigure(0, weight=1)
        self.fig = Figure(dpi=self.screen_dpi)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.view)
        self.cw = self.canvas.get_tk_widget()
        self.cw.configure(highlightthickness=0, takefocus=1)
        self.cw_item = self.view.create_window(0, 0, window=self.cw, anchor="center")
        self.view.bind("<Configure>", self._view_resized)

        # ---- the data table, in its own window
        self.table = TableWindow(self)
        self.sheet = self.table.sheet

        # ---- status bar: navigation buttons, messages, coordinates
        self.toolbar = NavToolbar(self.canvas, sbar, self)
        self.toolbar.pack_propagate(True)        # matplotlib >= 3.9 fixes its width
        self.toolbar.pack(side="left")
        self.status = ttk.Label(sbar, anchor="w")
        self.status.pack(side="left", fill="x", expand=True, padx=6)
        self.coords = ttk.Label(sbar, anchor="e", width=36)
        self.coords.pack(side="right")

        c = self.canvas
        c.mpl_connect("button_press_event", self.on_press)
        c.mpl_connect("motion_notify_event", self.on_motion)
        c.mpl_connect("button_release_event", self.on_release)
        for key, (kx, ky) in (("Left", (-1, 0)), ("Right", (1, 0)),
                              ("Up", (0, 1)), ("Down", (0, -1))):
            self.cw.bind(f"<{key}>", lambda e, kx=kx, ky=ky: self.nudge(kx, ky, False))
            self.cw.bind(f"<Shift-{key}>", lambda e, kx=kx, ky=ky: self.nudge(kx, ky, True))

        self._build_tabs()
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self._tab_changed())

    @property
    def sheet_shown(self):
        return self.table.shown

    def _build_tabs(self):
        T = self.tabs
        W = 300                                   # wrap length of the notes, pixels
        T.add_tab("Data", [
            ("Datasets", [[Btn("Load files...", self.load_data), Btn("Paste table", self.paste_data)],
                          [Btn("Reload from file", self.reload_selected),
                           Btn("Unload selected", self.remove_selected)],
                          [Btn("Clone selected", self.duplicate_selected),
                           Btn("New empty", self.new_dataset)]]),
            ("CurveMole (data fitted with CurveMole)", [
                [Btn("Open CurveMole project...", self.import_curvemole),
                 Btn("Reload from CurveMole", self.reload_curvemole)],
                [Info(self.cm_info, wrap=W)]]),
            ("Drawn (\u2713) and order", [
                [Btn("Tick selected", lambda: self.set_visible(True)),
                 Btn("Untick selected", lambda: self.set_visible(False))],
                [Btn("Tick all", lambda: self.set_visible(True, everything=True)),
                 Btn("Untick all", lambda: self.set_visible(False, everything=True))],
                [Btn("Move up", lambda: self.move_selected(-1)),
                 Btn("Move down", lambda: self.move_selected(1))]]),
            ("Project (.sam)", [[Btn("New", self.new_project), Btn("Open...", self.open_project)],
                                [Btn("Save", self.save_project),
                                 Btn("Save as...", lambda: self.save_project(save_as=True))]]),
            ("In memory", [[Info(self.data_info, wrap=W)]]),
        ])
        T.add_tab(DM_TAB, [
            ("Table", [[Btn("Show the table window", self.show_table)],
                       [Info(self.dm_info, wrap=W)]]),
            ("Columns drawn", [
                [Custom(lambda p: self._dm_combo(p, "X", self.dm_x, "x"))],
                [Custom(lambda p: self._dm_combo(p, "Y", self.dm_y, "y"))],
                [Custom(lambda p: self._dm_combo(p, "Y error", self.dm_e, "e"))]]),
            ("Columns", [
                [Custom(lambda p: self._dm_combo(p, "Column", self.dm_col, "col"), span=4)],
                [Custom(self._dm_title_entry, span=4)],
                [Btn("Add column", self.dm_add_column), Btn("Delete column", self.dm_delete_column)],
                [Btn("Calculate (formula)...", self.dm_calculate)]]),
            ("Rows", [[Btn("Add row", lambda: self.dm_add_rows(1)),
                       Btn("Add 10 rows", lambda: self.dm_add_rows(10))],
                      [Btn("Delete selected rows", self.dm_delete_rows)]]),
            ("Dataset", [[Btn("Clone dataset", self.duplicate_selected),
                          Btn("New empty dataset", self.new_dataset)]]),
        ])
        T.add_tab("Curves", [
            ("Selected datasets", [[F("ds.label", "Label", "str", width=22)],
                                   [F("ds.kind", "Type", "choice", D.KINDS, width=19)],
                                   [F("ds.color", "Colour", "color")],
                                   [F("ds.in_legend", "In the legend", "bool")]]),
            ("Line", [[F("ds.linestyle", "Style", "choice", D.LINESTYLES, width=9)],
                      [F("ds.linewidth", "Width (pt)", "float", minv=0, width=6)],
                      [F("ds.alpha", "Opacity", "float", minv=0, maxv=1, width=6)],
                      [F("ds.step_where", "Steps", "choice", D.STEP_WHERE, width=6)]]),
            ("Markers", [[F("ds.marker", "Marker", "choice", D.MARKERS, width=13, icons="marker")],
                         [F("ds.markersize", "Size (pt)", "float", minv=0, width=6)],
                         [F("ds.marker_fill", "Fill", "choice", D.MARKER_FILL, width=8)],
                         [F("ds.markevery", "Every N points", "int", minv=1, width=6)]]),
            ("Tag (text next to the curve)", [
                [F("ds.tag", "Text", "str", width=16)],
                [F("ds.tag_size", "Size (pt)", "float", minv=1, width=6)],
                [F("ds.tag_x", "At x", "optfloat", width=8)],
                [F("ds.tag_dy", "Shift up", "float", width=8)]]),
            ("More", [[Btn("All properties...", self.dataset_dialog),
                       Btn("Colours from map...", self.colormap_dialog)]]),
        ])
        T.add_tab("Arrange", [
            ("Drag curves with the mouse", [
                [Custom(lambda p: radio_row(p, self.drag_var,
                                            [("off", "Off"), ("x", "X"), ("y", "Y"),
                                             ("xy", "X and Y")]), span=4)],
                [F("local.nested_alone", "Fit lines move on their own", "bool", span=4)],
                [Info("Drag a curve: its fit follows (Ctrl+drag: the other way). Arrow "
                      "keys: the selected lines, 1 pixel (Shift: 10).", wrap=W)]]),
            ("Separation of the selected curves", [
                [F("local.sep_y", "Y step", "float", width=8),
                 F("local.sep_y_unit", "", "choice", D.SEP_UNITS, width=15)],
                [F("local.sep_x", "X step", "float", width=8),
                 F("local.sep_x_unit", "", "choice", D.SEP_UNITS_X, width=15)],
                [F("local.sep_keep", "First curve stays in place", "bool")],
                [F("local.sep_reverse", "Reverse order", "bool")],
                [Btn("Apply separation", self.apply_separation)],
                [Info(self.sep_info, wrap=W)]]),
            ("Shift the selected curves", [
                [F("local.add_x", "Add to X", "float", width=8)],
                [F("local.add_y", "Add to Y", "float", width=8)],
                [F("local.mul_y", "Multiply Y by", "float", width=8)],
                [Btn("Apply shift", self.apply_shift)]]),
            ("Offsets", [[Btn("Reset offsets", self.reset_offsets),
                          Btn("Normalise (max = 1)", self.normalise)],
                         [Btn("Waterfall...", self.waterfall_dialog)]]),
        ])
        T.add_tab(POINTS_TAB, [
            ("Mouse on the data points", [
                [Custom(lambda p: radio_row(p, self.points_var, POINT_MODES), span=4)],
                [Info("Works only while this tab is open, on the datasets selected "
                      "in the list: their curves are drawn as dots.", wrap=W)]]),
            ("\u2620 Delete  (Ctrl+K)", [
                [Info("Double-click a dot to delete that point. Deleted "
                      "points are only hidden and can be restored.", wrap=W)],
                [Info(self.kill_info, wrap=W)],
                [Btn("Restore deleted points of the selection", self.restore_points)]]),
            ("\u2725 Move", [
                [Custom(lambda p: radio_row(p, self.move_dir_var, MOVE_DIRS), span=4)],
                [Info("Drag a dot: its X and/or Y value changes in the "
                      "table of the dataset (Ctrl+Z to undo).", wrap=W)]]),
            ("Display", [[F("view.kill_dot", "Dot size (pt)", "float", minv=1, width=6)],
                         [F("view.kill_dim", "Fade the other curves", "bool")],
                         [Btn("Undo (Ctrl+Z)", self.undo)]]),
        ])
        T.add_tab("Axes", [
            ("X axis", [[F("xaxis.min", "From", "optfloat", width=8),
                         F("xaxis.max", "to", "optfloat", width=8)],
                        [F("xaxis.scale", "Scale", "choice", D.SCALES, width=10),
                         F("xaxis.invert", "Reversed", "bool")],
                        [F("xlabel.text", "Label", "str", width=26, span=3)],
                        [F("xaxis.major_step", "Step", "optfloat", width=8),
                         F("xaxis.minor", "Minor", "choice", D.MINOR, width=11)]]),
            ("Y axis", [[F("yaxis.min", "From", "optfloat", width=8),
                         F("yaxis.max", "to", "optfloat", width=8)],
                        [F("yaxis.scale", "Scale", "choice", D.SCALES, width=10),
                         F("yaxis.invert", "Reversed", "bool")],
                        [F("ylabel.text", "Label", "str", width=26, span=3)],
                        [F("yaxis.major_step", "Step", "optfloat", width=8),
                         F("yaxis.minor", "Minor", "choice", D.MINOR, width=11)]]),
            ("Ticks", [[F("xaxis.direction", "X", "choice", D.TICK_DIR, width=8),
                        F("yaxis.direction", "Y", "choice", D.TICK_DIR, width=8)],
                       [F("xaxis.mirror", "X on top", "bool"),
                        F("yaxis.mirror", "Y on right", "bool")],
                       [F("xaxis.show_labels", "X numbers", "bool"),
                        F("yaxis.show_labels", "Y numbers", "bool")]]),
            ("Range", [[Btn("Autoscale X", lambda: self.autoscale("x")),
                        Btn("Autoscale Y", lambda: self.autoscale("y"))],
                       [Btn("All axis settings...", lambda: self.graph_dialog_open("X axis"))],
                       [Info("Zoom with the lens (or pan with the hand) of the toolbar while "
                             "this tab is open: From and To take the values of the view.  In "
                             "the other tabs the zoom is only temporary; Home always goes back "
                             "to the values written here.", wrap=W)]]),
        ])
        bgroups = dialogs.broken_groups()
        bgroups[0][1].append([Info("Each break leaves out the values from 'from' to 'to'.  The "
                                   "axis range is the one of the Axes tab (or automatic); empty "
                                   "rows are not used.", wrap=W)])
        T.add_tab("Broken axis", bgroups)
        T.add_tab("Text & legend", [
            ("Title", [[F("title.text", "Text", "str", width=24, span=3)],
                       [F("title.size", "Size (pt)", "float", minv=1, width=5),
                        F("title.bold", "Bold", "bool")]]),
            ("Fonts", [[F("fonts.family", "Font", "font", width=22, span=3)],
                       [Info("One font for everything, math included.", wrap=W)],
                       [F("xlabel.size", "X label (pt)", "float", minv=1, width=5),
                        F("xlabel.bold", "Bold", "bool")],
                       [F("ylabel.size", "Y label (pt)", "float", minv=1, width=5),
                        F("ylabel.bold", "Bold", "bool")],
                       [F("xaxis.labelsize", "X numbers", "float", minv=1, width=5),
                        F("xaxis.bold", "Bold", "bool")],
                       [F("yaxis.labelsize", "Y numbers", "float", minv=1, width=5),
                        F("yaxis.bold", "Bold", "bool")]]),
            ("Legend", [[F("legend.show", "Show legend", "bool"),
                         F("legend.loc", "Position", "choice", D.LEGEND_LOC, width=12)],
                        [F("legend.size", "Size (pt)", "float", minv=1, width=5),
                         F("legend.bold", "Bold", "bool")],
                        [F("legend.ncols", "Columns", "int", minv=1, width=5),
                         F("legend.frame", "Frame", "bool")],
                        [F("legend.reverse", "Reverse order", "bool")],
                        [F("legend.title", "Title", "str", width=24, span=3)]]),
            ("Labels beside the curves (waterfall)", [
                [F("legend.waterfall", "Each label beside its curve", "bool", span=3)],
                [F("legend.waterfall_dx", "X offset (pt)", "float", minv=0, width=5),
                 F("legend.waterfall_dy", "Y offset (pt)", "float", width=5)],
                [F("legend.waterfall_level", "Height", "choice", D.WATERFALL_LEVEL,
                   width=20, span=3)],
                [F("legend.color_by_line", "In the curve colour", "bool", span=3)],
                [Info("Drag a label to move them all.", wrap=W)]]),
            ("More", [[Btn("Fonts...", lambda: self.graph_dialog_open("Fonts")),
                       Btn("Legend...", lambda: self.graph_dialog_open("Legend"))],
                      [Btn("Title...", lambda: self.graph_dialog_open("Title"))]]),
        ])
        T.add_tab("Figure & export", [
            ("Figure", [[F("figure.width_cm", "Width (cm)", "float", minv=1, width=6),
                         F("figure.height_cm", "Height (cm)", "float", minv=1, width=6)],
                        [F("figure.layout", "Margins", "choice", D.LAYOUTS, width=20, span=3)],
                        [Custom(lambda p: ttk.Label(p, text="Screen zoom"), span=1),
                         Custom(lambda p: combo(p, self.zoom_var, ZOOMS, 7), span=1)]]),
            ("Colours", [[F("figure.facecolor", "Background", "color")],
                         [F("figure.axes_facecolor", "Plot area", "color")]]),
            ("Export", [[F("export.format", "Format", "choice", D.EXPORT_FORMATS, width=6),
                         F("export.dpi", "dpi", "int", minv=10, maxv=2400, width=6)],
                        [F("export.bbox", "Page", "choice", D.EXPORT_BBOX, width=12),
                         F("export.transparent", "Transparent", "bool")],
                        [F("export.pdf_fonttype", "PDF fonts", "choice", D.PDF_FONTTYPE, width=18,
                           span=3)],
                        [Btn("Export...", self.export_now),
                         Btn("Export settings...", self.export_dialog_open)]]),
            ("Style", [[Btn("Save style as default", self.save_default_style)],
                       [Btn("Import style...", self.import_style),
                        Btn("Reset style", self.reset_style)]]),
        ])

    def _dm_combo(self, parent, label, var, role, width=20):
        """Column chooser; the same variable is shown in the side panel and in
        the table window."""
        f = ttk.Frame(parent)
        ttk.Label(f, text=label, width=8 if width >= 20 else None).pack(side="left", padx=(0, 2))
        cb = ttk.Combobox(f, textvariable=var, state="readonly", width=width)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._dm_selected(role))
        self._dm_cbs.setdefault(role, []).append(cb)
        if not hasattr(self, f"dm_cb_{role}"):
            setattr(self, f"dm_cb_{role}", cb)
        return f

    def _dm_title_entry(self, parent):
        f = ttk.Frame(parent)
        ttk.Label(f, text="Title", width=8).pack(side="left")
        e = ttk.Entry(f, textvariable=self.dm_title, width=22)
        e.pack(side="left")
        e.bind("<Return>", lambda ev: self.dm_set_title())
        e.bind("<FocusOut>", lambda ev: self.dm_set_title())
        return f

    def _build_menus(self):
        m = tk.Menu(self.root)
        self.root.configure(menu=m)

        def menu(label):
            sub = tk.Menu(m, tearoff=False)
            m.add_cascade(label=label, menu=sub)
            return sub

        f = menu("File")
        f.add_command(label="New project", accelerator="Ctrl+N", command=self.new_project)
        f.add_command(label="Open project...", accelerator="Ctrl+O", command=self.open_project)
        f.add_command(label="Save project", accelerator="Ctrl+S", command=self.save_project)
        f.add_command(label="Save project as...", accelerator="Ctrl+Shift+S",
                      command=lambda: self.save_project(save_as=True))
        f.add_separator()
        f.add_command(label="Load data...", accelerator="Ctrl+L", command=self.load_data)
        f.add_command(label="Import CurveMole project...", command=self.import_curvemole)
        f.add_command(label="Paste data from clipboard", accelerator="Ctrl+Shift+V",
                      command=self.paste_data)
        f.add_command(label="Reload selected from file", command=self.reload_selected)
        f.add_command(label="Unload selected", command=self.remove_selected)
        f.add_separator()
        f.add_command(label="Export figure...", accelerator="Ctrl+E",
                      command=self.export_dialog_open)
        f.add_separator()
        f.add_command(label="Save current style as default", command=self.save_default_style)
        f.add_command(label="Import style from another project...", command=self.import_style)
        f.add_command(label="Reset style to factory defaults", command=self.reset_style)
        f.add_separator()
        f.add_command(label="Quit", accelerator="Ctrl+Q", command=self.quit)

        e = menu("Edit")
        e.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo)
        e.add_command(label="Redo", accelerator="Ctrl+Y", command=self.redo)
        e.add_separator()
        for i, (value, text) in enumerate(D.DRAG_MODES):
            e.add_radiobutton(label=f"Drag curves: {text}", value=value,
                              variable=self.drag_var, accelerator=f"Ctrl+{i}")
        e.add_separator()
        for value, text, acc in (("off", "Data points: mouse off", ""),
                                 ("kill", "Data points: delete (double-click)", "Ctrl+K"),
                                 ("move", "Data points: move (drag)", "")):
            e.add_radiobutton(label=text, value=value, variable=self.points_var, accelerator=acc)

        d = menu("Data")
        d.add_command(label="Properties of selected...", accelerator="Enter",
                      command=self.dataset_dialog)
        d.add_command(label="Dataset table (window)", command=self.show_table)
        d.add_command(label="Clone selected", command=self.duplicate_selected)
        d.add_command(label="New empty dataset", command=self.new_dataset)
        d.add_separator()
        d.add_command(label="Waterfall...", command=self.waterfall_dialog)
        d.add_command(label="Shift selected (add / subtract)...", command=self.shift_dialog)
        d.add_command(label="Reset offsets and scale of selected", command=self.reset_offsets)
        d.add_command(label="Normalise selected (maximum = 1)", command=self.normalise)
        d.add_command(label="Restore deleted points of selected", command=self.restore_points)
        d.add_command(label="Colours from colour map...", command=self.colormap_dialog)
        d.add_separator()
        d.add_command(label="Show / hide selected", accelerator="Space",
                      command=self.toggle_selected)
        d.add_command(label="Move up", command=lambda: self.move_selected(-1))
        d.add_command(label="Move down", command=lambda: self.move_selected(1))
        d.add_separator()
        d.add_command(label="Unload selected", accelerator="Del", command=self.remove_selected)

        g = menu("Graph")
        for label, page in (("Figure size, colours and margins...", "Figure"),
                            ("Fonts...", "Fonts"), ("Title...", "Title"),
                            ("Axis labels...", "Axis labels"), ("X axis...", "X axis"),
                            ("Y axis...", "Y axis"), ("Frame and grid...", "Frame & grid"),
                            ("Broken axes...", "Broken axes"), ("Legend...", "Legend")):
            g.add_command(label=label, command=lambda p=page: self.graph_dialog_open(p))
        g.add_separator()
        g.add_command(label="All graph settings...", accelerator="Ctrl+G",
                      command=lambda: self.graph_dialog_open("Figure"))

        v = menu("View")
        for z in ZOOMS:
            v.add_radiobutton(label="Zoom: fit to window" if z == "Fit" else f"Zoom {z}",
                              value=z, variable=self.zoom_var)
        v.add_separator()
        v.add_command(label="Autoscale both axes", accelerator="Ctrl+R",
                      command=lambda: self.autoscale("both"))
        v.add_command(label="Autoscale X", command=lambda: self.autoscale("x"))
        v.add_command(label="Autoscale Y", command=lambda: self.autoscale("y"))
        v.add_separator()
        v.add_command(label="Show / hide the side panel", accelerator="F9",
                      command=self.toggle_tabs)
        v.add_command(label="Show / hide the dataset list", accelerator="F10",
                      command=self.toggle_list)
        v.add_command(label="Dataset table window", command=self.show_table)
        v.add_command(label="Redraw", accelerator="F5", command=self.redraw)

        h = menu("Help")
        h.add_command(label="Quick guide", accelerator="F1", command=self.show_guide)
        h.add_command(label="About samplot", command=self.about)

    def _bind_keys(self):
        r = self.root
        for seq, cmd in (("<Control-n>", self.new_project), ("<Control-o>", self.open_project),
                         ("<Control-s>", self.save_project),
                         ("<Control-S>", lambda: self.save_project(save_as=True)),
                         ("<Control-l>", self.load_data), ("<Control-V>", self.paste_data),
                         ("<Control-e>", self.export_dialog_open), ("<Control-q>", self.quit),
                         ("<Control-z>", self.undo), ("<Control-y>", self.redo),
                         ("<Control-Z>", self.redo), ("<Control-r>", lambda: self.autoscale("both")),
                         ("<Control-g>", lambda: self.graph_dialog_open(None)),
                         ("<Control-k>", self.toggle_kill),
                         ("<F5>", self.redraw), ("<F1>", self.show_guide),
                         ("<F9>", self.toggle_tabs), ("<F10>", self.toggle_list)):
            r.bind(seq, lambda e, c=cmd: (c(), "break")[1])
        for i, (value, _) in enumerate(D.DRAG_MODES):
            r.bind(f"<Control-Key-{i}>", lambda e, v=value: self.drag_var.set(v))

    # ================================================================ helpers
    def set_status(self, text):
        self.status.configure(text=text)

    def set_coords(self, text):
        if hasattr(self, "coords"):
            self.coords.configure(text=text.replace("\n", "  "))

    def _update_title(self):
        name = os.path.basename(self.path) if self.path else "untitled"
        self.root.title(f"samplot - {name}{' *' if self.modified else ''}")

    def selected_ids(self):
        return [int(i) for i in self.tree.selection()]

    def first_selected(self):
        ids = self.selected_ids()
        return self.project.get(ids[0]) if ids else None

    def register_dialog(self, d):
        self.open_dialogs.append(d)

    def unregister_dialog(self, d):
        if d in self.open_dialogs:
            self.open_dialogs.remove(d)
        if d is self.graph_dialog:
            self.graph_dialog = None
        if d is self.export_dialog:
            self.export_dialog = None

    def sync_dialogs(self):
        for d in list(self.open_dialogs):
            try:
                d.sync()
            except tk.TclError:
                self.unregister_dialog(d)

    def show_tab(self, name):
        tab = self.tabs.tabs_by_name.get(name)
        if tab is not None:
            if str(self.side) not in self.main_pw.panes():
                self.toggle_tabs()
            self.tabs.select(name)
            if name == DM_TAB:
                self.show_table()

    def toggle_tabs(self):
        """Show / hide the whole side panel (F9): the graph takes the window."""
        if str(self.side) in self.main_pw.panes():
            self._side_width = self.main_pw.sashpos(0)
            self.main_pw.forget(self.side)
        else:
            self.main_pw.insert(0, self.side, weight=0)
            self.root.after_idle(lambda: self._set_sash(self.main_pw, getattr(
                self, "_side_width", SIDE_WIDTH)))

    def toggle_list(self):
        """Show / hide the dataset list (F10): more room for the tools."""
        if str(self.left) in self.side.panes():
            self.side.forget(self.left)
        else:
            self.side.insert(0, self.left, weight=1)

    @staticmethod
    def _set_sash(pw, pos):
        try:
            if pw.panes():
                pw.sashpos(0, int(pos))
        except tk.TclError:
            pass

    def _tab_changed(self):
        cur = self.tabs.current()
        if cur == DM_TAB:
            self.show_table()
        active = self.points_mode() != "off"
        if active != getattr(self, "_points_active", False):
            self._points_active = active
            self._cancel_point_drag()
            self._set_points_cursor()
            self.redraw()
            if active:
                self._points_status()
            else:
                self.set_status("Data points: the mouse works on them only in the "
                                f"'{POINTS_TAB}' tab.")

    def show_table(self):
        """Open (or bring to front) the window with the table of the selected dataset."""
        self.table.show()
        self.refresh_panels()

    def _sync_view_vars(self):
        self._setting_vars = True
        try:
            V = self.project.settings["view"]
            self.drag_var.set(V["drag_mode"] if V["drag_mode"] in ("off", "x", "y", "xy") else "off")
            z = V["zoom"]
            self.zoom_var.set("Fit" if z == "fit" else f"{int(round(float(z) * 100))}%")
        finally:
            self._setting_vars = False

    def _leave_toolbar_mode(self):
        mode = str(self.toolbar.mode)
        if mode:
            (self.toolbar.pan if "pan" in mode.lower() else self.toolbar.zoom)()

    def _drag_mode_changed(self):
        mode = self.drag_var.get()
        self.project.settings["view"]["drag_mode"] = mode
        if not self._setting_vars:
            txt = dict(D.DRAG_MODES)[mode]
            if mode != "off":
                self._leave_toolbar_mode()
            self.set_status("Drag mode off." if mode == "off" else
                            f"Drag mode {txt}: click near a curve and drag it; "
                            "arrow keys move the selected datasets.")

    def _zoom_changed(self):
        v = self.zoom_var.get()
        try:
            z = "fit" if v == "Fit" else float(v.rstrip("%")) / 100
        except ValueError:
            return
        self.project.settings["view"]["zoom"] = z
        if not self._setting_vars:
            self.redraw()

    # ================================================================ tool-tab values
    def tab_get(self, key):
        ns, k = key.split(".", 1)
        if ns == "ds":
            ds = self.first_selected()
            return ds.style[k] if ds is not None else D.DEFAULT_STYLE[k]
        if ns == "local":
            return self.local[k]
        return self.project.settings[ns][k]

    def tab_commit(self, fw):
        key = fw.f.key
        if fw.get_str() == fw.last:
            return
        try:
            val = fw.parse()
        except ValueError as exc:
            self.set_status(f"⚠ {exc}")
            fw.set(self.tab_get(key))
            fw.last = fw.get_str()
            return
        ns, k = key.split(".", 1)
        fw.last = fw.get_str()
        if ns == "local":
            self.local[k] = val
            self.refresh_panels()
            return
        if ns == "ds":
            ids = self.selected_ids()
            if not ids:
                self.set_status("Select one or more datasets in the list first.")
                fw.set(self.tab_get(key))
                fw.last = fw.get_str()
                return
            if all(self.project.get(i).style[k] == val for i in ids):
                return
            self.apply_style(ids, {k: val})
        else:
            if self.project.settings[ns][k] == val:
                return
            self.apply_settings({key: val})

    # ================================================================ undo
    def push_undo(self, tag=None):
        now = time.monotonic()
        if tag is not None and tag == self._undo_tag and now - self._undo_time < 1.5:
            self._undo_time = now
            return
        self.undo_stack.append(self.project.snapshot())
        del self.undo_stack[:-200]
        self.redo_stack.clear()
        self._undo_tag, self._undo_time = tag, now

    def undo(self):
        if not self.undo_stack:
            self.set_status("Nothing to undo.")
            return
        self.redo_stack.append(self.project.snapshot())
        self.project.restore(self.undo_stack.pop())
        self._undo_tag = None
        self._sync_view_vars()
        self.changed()
        self.set_status("Undone.")

    def redo(self):
        if not self.redo_stack:
            self.set_status("Nothing to redo.")
            return
        self.undo_stack.append(self.project.snapshot())
        self.project.restore(self.redo_stack.pop())
        self._undo_tag = None
        self._sync_view_vars()
        self.changed()
        self.set_status("Redone.")

    def changed(self, tree=True, redraw=True):
        """Call after every modification of the project."""
        self.modified = True
        self._update_title()
        if tree:
            self.refresh_tree()
        ok = self.redraw() if redraw else True
        self.sync_dialogs()
        self.tabs.sync()
        self.refresh_panels()
        return ok

    # ================================================================ drawing
    def _zoom_factor(self):
        F_ = self.project.settings["figure"]
        w100 = float(F_["width_cm"]) * CM * self.screen_dpi
        h100 = float(F_["height_cm"]) * CM * self.screen_dpi
        cap = MAX_CANVAS_PX / max(w100, h100)       # keep the screen image a sane size
        z = self.project.settings["view"]["zoom"]
        if z != "fit":
            try:
                return min(5.0, cap, max(0.1, float(z)))
            except (TypeError, ValueError):
                return min(1.0, cap)
        vw, vh = self.view.winfo_width(), self.view.winfo_height()
        if vw < 50 or vh < 50:
            return min(1.0, cap)
        return min(5.0, cap, max(0.05, min((vw - 24) / w100, (vh - 24) / h100)))

    def _view_resized(self, _event=None):
        self._center_canvas()
        if self.project.settings["view"]["zoom"] == "fit":
            if self._fit_job is not None:
                self.root.after_cancel(self._fit_job)
            self._fit_job = self.root.after(200, self._refit)

    def _refit(self):
        self._fit_job = None
        if abs(self.screen_dpi * self._zoom_factor() - self.fig.dpi) > 0.5:
            self.redraw()

    def _update_canvas_size(self):
        """At zoom 100% one cm of the figure is one cm on the screen."""
        F_ = self.project.settings["figure"]
        dpi = self.screen_dpi * self._zoom_factor()
        ratio = getattr(self.canvas, "device_pixel_ratio", 1) or 1
        if hasattr(self.fig, "_original_dpi"):
            self.fig._original_dpi = dpi / ratio
        if abs(self.fig.dpi - dpi) > 1e-6:
            self.fig.set_dpi(dpi)
        w = max(50, int(round(float(F_["width_cm"]) * CM * dpi)))
        h = max(50, int(round(float(F_["height_cm"]) * CM * dpi)))
        if (w, h) != (int(self.cw.cget("width")), int(self.cw.cget("height"))) \
                or (w, h) != self._canvas_px:
            self._canvas_px = (w, h)
            self.cw.configure(width=w, height=h)
            self.fig.set_size_inches(w / dpi, h / dpi, forward=False)
            self._center_canvas()

    def _center_canvas(self):
        vw, vh = self.view.winfo_width(), self.view.winfo_height()
        w, h = self._canvas_px or (1, 1)
        W, H = max(vw, w + 24), max(vh, h + 24)
        self.view.coords(self.cw_item, W / 2, H / 2)
        self.view.configure(scrollregion=(0, 0, W, H))

    def redraw(self):
        self._update_canvas_size()
        self._label_drag = None
        if self.result is not None and self.result.legend is not None:
            try:
                self.result.legend.set_draggable(False)
            except Exception:
                pass
        hl = self.selected_ids() if self.points_mode() != "off" else ()
        dropped = False
        try:
            self.result = render(self.project, self.fig, highlight=hl)
            if self.view_override:
                try:
                    self._apply_view_override()
                    self.canvas.draw()
                except Exception:             # the temporary view can't be drawn: drop it
                    self.view_override, dropped = None, True
                    self.result = render(self.project, self.fig, highlight=hl)
                    self.canvas.draw()
            else:
                self.canvas.draw()
        except Exception as exc:              # bad math text, impossible value, ...
            traceback.print_exc()
            self._draw_failed(exc)
            return False
        if self.result.legend is not None:
            self.result.legend.set_draggable(True)
        if self._pdrag is not None or self._drag:
            self._reattach_drags()
        self.toolbar.update()
        if self.result.notes:
            self.set_status("⚠ " + "  ".join(self.result.notes))
        elif dropped:
            self.set_status("The temporary zoom could not be drawn: back to the ranges of the "
                            "Axes tab.")
        return True

    def _draw_failed(self, exc):
        if self._recovering or not self.undo_stack:
            messagebox.showerror("Cannot draw the graph", str(exc), parent=self.root)
            self.fig.clear()
            self.result = None
            self.canvas.draw_idle()
            return
        messagebox.showerror("Cannot draw the graph",
                             f"{exc}\n\nThe last change has been undone.", parent=self.root)
        self._recovering = True
        try:
            self.project.restore(self.undo_stack.pop())
            self.refresh_tree()
            self.redraw()
        finally:
            self._recovering = False

    # ---- zoom, pan and Home
    def view_limits(self):
        """((xlim, ylim), ...) of every piece of the graph as it is shown."""
        if self.result is None:
            return None
        return tuple((tuple(ax.get_xlim()), tuple(ax.get_ylim())) for ax in self.result.axes)

    def _range_sig(self):
        """What the axis ranges of the drawing depend on: if it changes, a
        temporary zoom no longer applies."""
        S = self.project.settings
        part = {a: {k: S[a][k] for k in ("min", "max", "scale", "invert")}
                for a in ("xaxis", "yaxis")}
        part["broken"] = S["broken"]
        return json.dumps(part, sort_keys=True, default=str)

    def view_changed(self, before):
        """After the toolbar zoom, pan, back or forward.  In the Axes tab the
        view becomes the axis range (From / To); elsewhere it is only a
        temporary view that Home takes back to the ranges of the Axes tab."""
        if self.result is None:
            return
        now = self.view_limits()
        if before is not None and len(before) == len(now) and all(
                np.allclose(b[0], n[0]) and np.allclose(b[1], n[1]) for b, n in zip(before, now)):
            return
        if self.tabs.current() == AXES_TAB and not self.result.broken:
            ax = self.result.ax
            xl, yl = tuple(ax.get_xlim()), tuple(ax.get_ylim())
            if not all(np.isfinite(v) and abs(v) < 1e300 for v in xl + yl):
                self.set_status("This view cannot become the axis range (infinite values).")
                return
            self.push_undo("view")
            S = self.project.settings
            qx, qy = self._quantum(ax)        # round to what one screen pixel can tell
            for key, lim, q in (("xaxis", xl, qx), ("yaxis", yl, qy)):
                lo, hi = (float(f"{(round(v / q) * q if q and np.isfinite(v / q) else v):.10g}")
                          for v in lim)
                if lo == hi:
                    lo, hi = (float(f"{v:.8g}") for v in lim)
                S[key]["min"], S[key]["max"] = lo, hi
            self.view_override = None
            self.modified = True
            self._update_title()
            self.sync_dialogs()
            self.tabs.sync(["xaxis", "yaxis"])
            self.set_status("Axis ranges set from the view (X and Y From / To in this tab).  "
                            "Autoscale or Ctrl+R: automatic ranges.")
            return
        self.view_override = dict(sig=self._range_sig(), lims=now)
        where = ("Broken axes: the ranges of the pieces come from the Axes and Broken axis "
                 "tabs, this zoom is only a view.  " if self.result.broken else
                 "Temporary view, not saved and not exported (only in the Axes tab does the "
                 "zoom set the ranges).  ")
        self.set_status(where + "Home: back to the ranges of the Axes tab.")

    def home_view(self):
        """Home button: the ranges written in the Axes tab (or automatic)."""
        self.view_override = None
        self.redraw()
        self.set_status("View: the ranges of the Axes tab.")

    def _apply_view_override(self):
        vo = self.view_override
        if not vo:
            return
        axes = self.result.axes
        if vo["sig"] != self._range_sig() or len(vo["lims"]) != len(axes):
            self.view_override = None              # the ranges were changed meanwhile
            return
        for ax, (xl, yl) in zip(axes, vo["lims"]):
            ax.set_xlim(xl)
            ax.set_ylim(yl)

    def autoscale(self, which):
        S = self.project.settings
        axes = ("xaxis", "yaxis") if which == "both" else (which + "axis",)
        if all(S[a]["min"] is None and S[a]["max"] is None for a in axes):
            self.redraw()
            return
        self.push_undo()
        for a in axes:
            S[a]["min"] = S[a]["max"] = None
        self.changed(tree=False)

    # ================================================================ dataset list
    def refresh_tree(self):
        sel = self.selected_ids()
        self.tree.delete(*self.tree.get_children())
        for ds in self.project.datasets:
            s = ds.style
            tag = f"c{ds.id}"
            try:
                fg = mcolors.to_hex(s["color"] or "black")
            except ValueError:
                fg = "black"
            self.tree.tag_configure(tag, foreground=fg)
            parent = str(ds.parent) if ds.parent and self.tree.exists(str(ds.parent)) else ""
            text = s["label"] or "(no label)"
            if parent:                  # under "sample": "sample: Fit" is shown as "Fit"
                head = (self.project.get(ds.parent).style["label"] or "") + ": "
                if text.startswith(head) and len(text) > len(head):
                    text = text[len(head):]
            self.tree.insert(parent, "end", iid=str(ds.id), tags=(tag,), text=text,
                             open=str(ds.id) not in self._closed, values=(
                                 "✓" if s["visible"] else "",
                                 SHORT_KIND.get(s["kind"], s["kind"]),
                                 f"{float(s['x_offset']):.6g}", f"{float(s['y_offset']):.6g}"))
        keep = [str(i) for i in sel if self.project.get(i) is not None]
        if keep:
            self.tree.selection_set(keep)

    def _selection_changed(self):
        if self._sel_job is not None:
            self.root.after_cancel(self._sel_job)
        self._sel_job = self.root.after(30, self._after_selection)

    def _after_selection(self):
        self._sel_job = None
        self.tabs.sync(["ds."])
        self.refresh_panels()
        if self.points_mode() != "off":
            self.redraw()

    def refresh_panels(self):
        """Information labels, separation preview and the dataset manager."""
        P = self.project
        ids = self.selected_ids()
        nvis = sum(1 for d in P.datasets if d.style["visible"])
        txt = f"{len(P.datasets)} dataset(s) in memory, {nvis} drawn."
        if ids:
            ds = P.get(ids[0])
            txt += f"\nSelected: {len(ids)}" + (
                f"  ({ds.nrows} rows x {ds.ncols} columns)" if len(ids) == 1 else "")
        self.data_info.set(txt)
        sel = [P.get(i) for i in ids]
        self.cm_info.set(cmole.describe(sel[0]) if sel and cmole.describe(sel[0]) else
                         "Open a CurveMole project (.fitproj) or analysis export: every curve "
                         "comes with its fit functions nested under it.")
        ndel = sum(len(d.excluded) for d in sel)
        self.kill_info.set(f"{ndel} point(s) deleted in the {len(sel)} selected dataset(s)."
                           if sel else "No dataset selected.")
        # separation preview
        osel = P.outermost(sel)
        group = osel if len(osel) >= 2 else [d for d in P.datasets
                                             if d.style["visible"] and not d.parent]
        H, W = self._extent(group)
        L = self.local
        dy = L["sep_y"] * H / 100 if L["sep_y_unit"] == "pct" else L["sep_y"]
        dx = L["sep_x"] * W / 100 if L["sep_x_unit"] == "pct" else L["sep_x"]
        who = "selected" if len(sel) >= 2 else "drawn"
        self.sep_info.set(f"{len(group)} {who}: dY = {dy:.4g}, dX = {dx:.4g}  "
                          f"(100% = {H:.4g} | {W:.4g})")
        self._refresh_manager()

    @staticmethod
    def _extent(datasets):
        H = W = 0.0
        for d in datasets:
            y = d._kept(d.y) * float(d.style["y_scale"])
            x = d._kept(d.x)
            y, x = y[np.isfinite(y)], x[np.isfinite(x)]
            if y.size:
                H = max(H, float(y.max() - y.min()))
            if x.size:
                W = max(W, float(x.max() - x.min()))
        return H, W

    def _tree_click(self, event):
        if self.tree.identify_region(event.x, event.y) == "cell" \
                and self.tree.identify_column(event.x) == "#1":
            iid = self.tree.identify_row(event.y)
            ds = self.project.get(int(iid)) if iid else None
            if ds is not None:
                self.push_undo()
                value = not ds.style["visible"]
                ctrl = bool(event.state & 0x0004)
                for d in [ds] + ([] if ctrl else self.project.children(ds.id)):
                    d.style["visible"] = value       # a group: with its nested datasets
                self.changed()
                return "break"
        return None

    def _tree_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        menu = tk.Menu(self.root, tearoff=False)
        for label, cmd in (("Properties...", self.dataset_dialog),
                           ("Show the table", self.show_table),
                           ("Clone", self.duplicate_selected),
                           ("Reload from file", self.reload_selected),
                           ("Shift (add / subtract)...", self.shift_dialog),
                           ("Show / hide", self.toggle_selected),
                           ("Reset offsets and scale", self.reset_offsets),
                           ("Unload", self.remove_selected)):
            menu.add_command(label=label, command=cmd)
        menu.tk_popup(event.x_root, event.y_root)

    def _need_selection(self):
        ids = self.selected_ids()
        if not ids:
            messagebox.showinfo("No dataset selected",
                                "Select one or more datasets in the list first.",
                                parent=self.root)
        return ids

    def toggle_selected(self):
        ids = self._need_selection()
        if ids:
            self.push_undo()
            sel = [self.project.get(i) for i in ids]
            for ds in self.project.outermost(sel):        # a group: with its nested datasets
                value = not ds.style["visible"]
                for d in [ds] + self.project.children(ds.id):
                    d.style["visible"] = value
            self.changed()

    def set_visible(self, value, everything=False):
        targets = self.project.datasets if everything else \
            [self.project.get(i) for i in self._need_selection()]
        if not everything:                      # a group: with its nested datasets
            targets = targets + [k for d in self.project.outermost(targets)
                                 for k in self.project.children(d.id)]
        targets = [d for d in targets if d.style["visible"] != value]
        if targets:
            self.push_undo()
            for d in targets:
                d.style["visible"] = value
            self.changed()

    def remove_selected(self):
        ids = self._need_selection()
        if ids:
            self.push_undo()
            n = len(self.project.datasets)
            self.project.remove(ids)
            n -= len(self.project.datasets)
            self.changed()
            self.set_status(f"Unloaded {n} dataset(s) (a curve goes with the functions nested "
                            "under it).  Ctrl+Z to undo.")

    def duplicate_selected(self):
        ids = self._need_selection()
        if ids:
            self.push_undo()
            new = self.project.duplicate(ids)
            self.changed()
            self.tree.selection_set([str(i) for i in new])
            self.set_status(f"Cloned {len(new)} dataset(s): the copies share the data "
                            "until you change them.")

    def move_selected(self, delta):
        ids = self._need_selection()
        if ids:
            self.push_undo()
            self.project.move(ids, max(-len(self.project.datasets),
                                       min(len(self.project.datasets), delta)))
            self.changed()

    def _arrange_targets(self, ids):
        """Datasets to move or scale: a group once, through its outermost dataset
        (the datasets nested under it follow)."""
        return self.project.outermost([d for d in (self.project.get(i) for i in ids)
                                       if d is not None])

    def reset_offsets(self):
        ids = self._need_selection()
        if ids:
            self.push_undo()
            for d in self._arrange_targets(ids):
                d.style.update(x_offset=0.0, y_offset=0.0, y_scale=1.0)
            self.changed()

    def normalise(self):
        ids = self._need_selection()
        if not ids:
            return
        self.push_undo()
        for ds in self._arrange_targets(ids):
            finite = np.abs(ds.y[np.isfinite(ds.y)])
            if finite.size and finite.max() > 0:
                ds.style["y_scale"] = float(f"{1.0 / finite.max():.10g}")
        self.changed()

    def apply_style(self, ids, changes):
        targets = [d for d in (self.project.get(i) for i in ids) if d is not None]
        if not targets:
            return False
        self.push_undo()
        for ds in targets:
            ds.style.update(changes)
        self.changed()
        return True

    def apply_separation(self):
        sel = self._arrange_targets(self.selected_ids())
        group = sel if len(sel) >= 2 else [d for d in self.project.datasets
                                           if d.style["visible"] and not d.parent]
        if len(group) < 2:
            messagebox.showinfo("Separation", "Select at least two datasets (or draw at least "
                                "two).", parent=self.root)
            return
        L = self.local
        H, W = self._extent(group)
        dy = L["sep_y"] * H / 100 if L["sep_y_unit"] == "pct" else L["sep_y"]
        dx = L["sep_x"] * W / 100 if L["sep_x_unit"] == "pct" else L["sep_x"]
        order = group[::-1] if L["sep_reverse"] else group
        by = float(order[0].style["y_offset"]) if L["sep_keep"] else 0.0
        bx = float(order[0].style["x_offset"]) if L["sep_keep"] else 0.0
        self.push_undo()
        for n, d in enumerate(order):
            d.style["y_offset"] = float(f"{by + n * dy:.10g}")
            d.style["x_offset"] = float(f"{bx + n * dx:.10g}")
        self.changed()
        self.set_status(f"{len(group)} curves separated by dY = {dy:.6g}, dX = {dx:.6g}.")

    def apply_shift(self):
        ids = self._need_selection()
        if not ids:
            return
        L = self.local
        self.push_undo()
        for d in self._arrange_targets(ids):
            st = d.style
            st["x_offset"] = float(f"{float(st['x_offset']) + L['add_x']:.12g}")
            st["y_offset"] = float(f"{float(st['y_offset']) + L['add_y']:.12g}")
            st["y_scale"] = float(f"{float(st['y_scale']) * L['mul_y']:.12g}")
        self.changed()

    # ================================================================ dataset manager
    def _refresh_manager(self):
        ds = self.first_selected()
        cbs = self._dm_cbs
        if ds is None:
            self.dm_info.set("Select a dataset in the list.")
            for lst in cbs.values():
                for cb in lst:
                    cb.configure(values=())
            for v in (self.dm_x, self.dm_y, self.dm_e, self.dm_col, self.dm_title):
                v.set("")
        else:
            labels = [ds.column_label(k) for k in range(ds.ncols)]
            self.dm_info.set(f"{ds.label or '(no label)'}\n{ds.nrows} rows x {ds.ncols} columns"
                             + (f", {len(ds.excluded)} deleted" if ds.excluded else ""))
            for role, values in (("x", ["row number"] + labels), ("y", labels),
                                 ("e", ["none"] + labels), ("col", labels)):
                for cb in cbs.get(role, []):
                    cb.configure(values=values)
            self.dm_x.set(ds.column_label(ds.xcol))
            self.dm_y.set(labels[ds.ycol])
            self.dm_e.set("none" if ds.ecol < 0 else labels[ds.ecol])
            k = min(self.sheet.sel_col, ds.ncols - 1)
            self.dm_col.set(labels[k])
            if self.root.focus_get() is None or "entry" not in str(self.root.focus_get()):
                self.dm_title.set(ds.titles[k])
        if self.sheet_shown:
            self.sheet.show(ds)

    def _dm_index(self, ds, value):
        labels = [ds.column_label(k) for k in range(ds.ncols)]
        return labels.index(value) if value in labels else -1

    def _dm_selected(self, role):
        ds = self.first_selected()
        if ds is None:
            return
        if role == "col":
            k = self._dm_index(ds, self.dm_col.get())
            if k >= 0:
                self.sheet.select_column(k)
            return
        var = {"x": self.dm_x, "y": self.dm_y, "e": self.dm_e}[role]
        k = self._dm_index(ds, var.get())
        attr = {"x": "xcol", "y": "ycol", "e": "ecol"}[role]
        if getattr(ds, attr) == k or (role == "y" and k < 0):
            return
        self.push_undo()
        setattr(ds, attr, k)
        self.changed()
        self.set_status(f"{ds.label}: X = {ds.column_label(ds.xcol)}, "
                        f"Y = {ds.column_label(ds.ycol)}.")

    def sheet_column_selected(self, k):
        ds = self.first_selected()
        if ds is not None and 0 <= k < ds.ncols:
            self.dm_col.set(ds.column_label(k))
            self.dm_title.set(ds.titles[k])

    def _dm_ds(self):
        ds = self.first_selected()
        if ds is None:
            messagebox.showinfo("Dataset manager", "Select a dataset in the list first.",
                                parent=self.root)
        return ds

    def sheet_set_cell(self, ds_id, col, row, value):
        ds = self.project.get(ds_id)
        if ds is None:
            return
        old = ds.columns[col][row]
        if (np.isnan(old) and np.isnan(value)) or old == value:
            return
        self.push_undo()
        ds.set_cell(col, row, value)
        ds.formulas.pop(ds.names[col], None)
        self.sheet.set_cell_text(row, col, value)
        self.sheet.sig = self.sheet.signature(ds)        # the table is already up to date
        self.changed(tree=False)

    def sheet_calculate(self, ds_id, target, values, r0, r1, formula):
        ds = self.project.get(ds_id)
        if ds is None:
            return None
        self.push_undo()
        if target < 0:
            target = ds.add_column()
        new = np.array(ds.columns[target])
        new[r0 - 1:r1] = values[r0 - 1:r1]
        whole = r0 == 1 and r1 == ds.nrows
        ds.set_column(target, new, formula if whole else None)
        self.sheet.sel_col = target
        self.changed(tree=False)
        self.set_status(f"Column {ds.names[target]} of '{ds.label}' calculated.")
        return target

    def dm_add_column(self):
        ds = self._dm_ds()
        if ds is not None:
            self.push_undo()
            k = ds.add_column()
            self.sheet.sel_col = k
            self.changed(tree=False)
            self.set_status(f"Column {ds.names[k]} added: type values or use Calculate.")

    def dm_delete_column(self):
        ds = self._dm_ds()
        if ds is None:
            return
        k = self._dm_index(ds, self.dm_col.get())
        if k < 0:
            return
        if ds.ncols <= 2:
            messagebox.showinfo("Delete column", "A dataset keeps at least two columns.",
                                parent=self.root)
            return
        self.push_undo()
        name = ds.names[k]
        ds.delete_column(k)
        self.sheet.sel_col = max(0, k - 1)
        self.changed(tree=False)
        self.set_status(f"Column {name} deleted (Ctrl+Z to undo).")

    def dm_set_title(self):
        ds = self.first_selected()
        if ds is None:
            return
        k = self._dm_index(ds, self.dm_col.get())
        t = self.dm_title.get().strip()
        if k < 0 or ds.titles[k] == t:
            return
        self.push_undo()
        ds.titles[k] = t
        self.changed(tree=False)

    def dm_calculate(self):
        ds = self._dm_ds()
        if ds is not None:
            k = self._dm_index(ds, self.dm_col.get())
            CalcDialog(self, ds.id, k)

    def dm_add_rows(self, n):
        ds = self._dm_ds()
        if ds is not None:
            self.push_undo()
            ds.add_rows(n)
            self.changed(tree=False)
            if self.sheet_shown:
                self.sheet.tree.see(str(min(ds.nrows, 20000) - 1))

    def dm_delete_rows(self):
        ds = self._dm_ds()
        if ds is None:
            return
        rows = self.sheet.selected_rows() if self.sheet_shown else []
        if not rows:
            messagebox.showinfo("Delete rows", "Select rows in the table first (click, "
                                "Shift+click, Ctrl+click).", parent=self.root)
            return
        try:
            self.push_undo()
            ds.delete_rows(rows)
        except ValueError as exc:
            self.undo_stack.pop()
            messagebox.showinfo("Delete rows", str(exc), parent=self.root)
            return
        self.changed(tree=False)
        self.set_status(f"{len(rows)} row(s) deleted (Ctrl+Z to undo).")

    def new_dataset(self):
        n = len(self.project.datasets) + 1
        ds = Dataset(columns=[np.full(10, np.nan), np.full(10, np.nan)],
                     style={"label": f"dataset {n}"},
                     meta={"source": "typed in", "loaded": time.strftime("%Y-%m-%d %H:%M:%S")})
        self.push_undo()
        self.project.add_dataset(ds)
        self.changed()
        self.tree.selection_set(str(ds.id))
        self.show_tab(DM_TAB)
        self.set_status("New dataset with 2 empty columns: double-click a cell to type values.")

    # ================================================================ dialogs
    def dataset_dialog(self):
        ids = self._need_selection()
        if ids:
            DatasetDialog(self, ids)

    def _settings_get(self, key):
        sec, k = key.split(".", 1)
        return self.project.settings[sec][k]

    def _settings_default(self, key):
        sec, k = key.split(".", 1)
        return D.DEFAULT_SETTINGS[sec][k]

    def apply_settings(self, changes):
        self.push_undo()
        for key, val in changes.items():
            sec, k = key.split(".", 1)
            self.project.settings[sec][k] = val
        self.changed(tree=False)
        return True

    def graph_dialog_open(self, page=None):
        if self.graph_dialog is None:
            self.graph_dialog = PropertyDialog(
                self, "Graph settings", dialogs.graph_pages(), self._settings_get,
                self.apply_settings, defaults=self._settings_default)
        else:
            self.graph_dialog.deiconify()
            self.graph_dialog.lift()
        if page:
            self.graph_dialog.form.show_page(page)

    def export_dialog_open(self):
        if self.export_dialog is None:
            self.export_dialog = PropertyDialog(
                self, "Export figure", dialogs.export_pages(), self._settings_get,
                self.apply_settings, defaults=self._settings_default,
                extra_buttons=[("Export...", self.export_now)],
                header="Everything else (fonts, ticks, legend, ...) is set in the tabs and "
                       "the Graph menu: the file looks exactly like the canvas.")
        else:
            self.export_dialog.lift()

    def _target_ids(self, target):
        """Datasets stacked or coloured together: groups count once."""
        if target == "selected":
            return [d.id for d in self._arrange_targets(self.selected_ids())]
        return [d.id for d in self.project.datasets if d.style["visible"] and not d.parent]

    def waterfall_dialog(self):
        if not self.project.datasets:
            return
        target = "selected" if len(self.selected_ids()) > 1 else "visible"
        H, _ = self._extent([self.project.get(i) for i in self._target_ids(target)])
        step = float(f"{(H * 1.05 or 1.0):.2g}")
        local = dict(target=target, y_step=step, x_step=0.0, y_first=0.0, x_first=0.0,
                     reverse=False)

        def apply(vals):
            ids = self._target_ids(vals["target"])
            if not ids:
                messagebox.showinfo("Waterfall", "No dataset to stack.", parent=self.root)
                return False
            order = ids[::-1] if vals["reverse"] else ids
            self.push_undo()
            for n, i in enumerate(order):
                st = self.project.get(i).style
                st["y_offset"] = float(f"{vals['y_first'] + n * vals['y_step']:.10g}")
                st["x_offset"] = float(f"{vals['x_first'] + n * vals['x_step']:.10g}")
            local.update(vals)
            self.changed()
            return True

        PropertyDialog(self, "Waterfall", dialogs.waterfall_pages(), local.get, apply,
                       only_changed=False,
                       header=f"Suggested Y step (tallest curve + 5%): {step:g}\n"
                              "Datasets are stacked in list order; the offsets stay "
                              "editable afterwards (by hand or in Properties).")

    def shift_dialog(self):
        if not self._need_selection():
            return
        local = dict(dx=0.0, dy=0.0, yscale=1.0)

        def apply(vals):
            ids = self.selected_ids()
            if not ids:
                return False
            self.push_undo()
            for d in self._arrange_targets(ids):
                st = d.style
                st["x_offset"] = float(f"{float(st['x_offset']) + vals['dx']:.12g}")
                st["y_offset"] = float(f"{float(st['y_offset']) + vals['dy']:.12g}")
                st["y_scale"] = float(f"{float(st['y_scale']) * vals['yscale']:.12g}")
            self.changed()
            return True

        PropertyDialog(self, "Shift selected datasets", dialogs.shift_pages(), local.get,
                       apply, only_changed=False,
                       header="Each Apply adds the values again to the selected datasets.")

    def colormap_dialog(self):
        if not self.project.datasets:
            return
        local = dict(target="selected" if len(self.selected_ids()) > 1 else "visible",
                     cmap="viridis", start=0.0, end=0.9, reverse=False)

        def apply(vals):
            ids = self._target_ids(vals["target"])
            if not ids:
                return False
            try:
                cmap = matplotlib.colormaps[vals["cmap"]]
            except AttributeError:                       # matplotlib < 3.5
                cmap = matplotlib.cm.get_cmap(vals["cmap"])
            n = len(ids)
            order = ids[::-1] if vals["reverse"] else ids
            self.push_undo()
            for k, i in enumerate(order):
                t = vals["start"] + (vals["end"] - vals["start"]) * (k / (n - 1) if n > 1 else 0)
                self.project.get(i).style["color"] = mcolors.to_hex(cmap(t))
            local.update(vals)
            self.changed()
            return True

        PropertyDialog(self, "Colours from colour map", dialogs.colormap_pages(), local.get,
                       apply, only_changed=False)

    def about(self):
        messagebox.showinfo(
            "About samplot",
            f"samplot {D.VERSION}\n"
            "Interactive XY data plotting with publication-quality export.\n\n"
            "Copyright (C) 2026 Samuele Fanetti\n"
            "License: GNU General Public License, version 3 or later.\n"
            "This program comes with ABSOLUTELY NO WARRANTY.\n\n"
            f"{D.HOMEPAGE}\n\n"
            f"matplotlib {matplotlib.__version__}, numpy {np.__version__}, "
            f"Tk {self.root.tk.call('info', 'patchlevel')}",
            parent=self.root)

    def show_guide(self):
        top = tk.Toplevel(self.root)
        top.title("samplot - quick guide")
        txt = tk.Text(top, width=82, height=40, wrap="word", padx=10, pady=8)
        txt.insert("1.0", GUIDE)
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)

    # ================================================================ mouse
    def _piece(self, px, py):
        if self.result is None:
            return None
        ax = self.result.piece_at(px, py)
        if ax is None and not self.result.broken:
            ax = self.result.ax
        return ax

    def pick_curve(self, px, py, tol=8.0):
        """Dataset whose curve passes within tol pixels of (px, py)."""
        ax = self._piece(px, py)
        if ax is None:
            return None
        p = np.array([px, py], dtype=float)
        best_d, best_id = tol, None
        with np.errstate(invalid="ignore", divide="ignore"):
            for ds_id, (x, y, mode, base, _) in self.result.curves.items():
                if len(x) == 0:
                    continue
                P = ax.transData.transform(np.column_stack([x, y]))
                if mode == "sticks":
                    Bs = ax.transData.transform(np.column_stack([x, np.full_like(y, base)]))
                    d = _seg_dist(Bs, P, p)
                elif mode == "line" and len(P) > 1:
                    d = _seg_dist(P[:-1], P[1:], p)
                else:
                    d = np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])
                d = d[np.isfinite(d)]
                if d.size and d.min() < best_d:
                    best_d, best_id = d.min(), ds_id
        return best_id

    def pick_point(self, px, py, ids, tol=10.0):
        """(dataset id, raw row index) of the dot nearest to (px, py)."""
        ax = self._piece(px, py)
        if ax is None:
            return None
        best = None
        with np.errstate(invalid="ignore"):
            for ds_id in ids:
                if ds_id not in self.result.curves:
                    continue
                x, y, _, _, idx = self.result.curves[ds_id]
                if len(x) == 0:
                    continue
                P = ax.transData.transform(np.column_stack([x, y]))
                d = np.hypot(P[:, 0] - px, P[:, 1] - py)
                d[~np.isfinite(d)] = np.inf
                k = int(np.argmin(d))
                if d[k] <= tol and (best is None or d[k] < best[0]):
                    best = (d[k], ds_id, int(idx[k]))
        return None if best is None else best[1:]

    def on_press(self, event):
        if self.result is None:
            return
        self.cw.focus_set()
        if event.button != 1:
            return
        pm = self.points_mode()
        if pm == "kill":                        # delete: only double-clicks on dots
            if event.dblclick and not self.toolbar.mode:
                self._kill_point(event)
            return
        if pm == "move":                        # move: drag a dot
            if not self.toolbar.mode:
                self._start_point_drag(event)
            return
        labels = getattr(self.result, "labels", [])
        hit = [t for t in labels if t.contains(event)[0]] if labels else []
        if hit and not self.toolbar.mode:
            L = self.project.settings["legend"]
            self._label_drag = dict(x0=event.x, y0=event.y, dx=0.0, dy=0.0, label=hit[0],
                                    ox=float(L["waterfall_dx"]), oy=float(L["waterfall_dy"]),
                                    arts=[(t, t.get_transform()) for t in labels])
            self.cw.configure(cursor="fleur")
            return
        leg = self.result.legend
        if leg is not None and leg.contains(event)[0]:
            self._legend_press = tuple(leg.get_window_extent().bounds)
            return
        if self.toolbar.mode:
            return
        mode = self.project.settings["view"]["drag_mode"]
        if mode == "off":
            return
        ds_id = self.pick_curve(event.x, event.y)
        if ds_id is None:
            return
        picked = self.project.get(ds_id)
        # By default a curve moves with everything nested under it (its fit and
        # functions).  "Fit lines move on their own" (Arrange tab) moves only the
        # line under the mouse; Ctrl does the other way round of the tick.
        alone = bool(self.local.get("nested_alone")) != self._ctrl(event)
        if picked is not None and picked.parent and not alone:
            ds_id = picked.parent
        self.tree.selection_set(str(ds_id))
        self.tree.see(str(ds_id))
        ax = self._piece(event.x, event.y)
        x0, y0 = ax.transData.inverted().transform((event.x, event.y))
        self._drag = dict(id=ds_id, x0=x0, y0=y0, dx=0.0, dy=0.0, mode=mode, ax=ax,
                          pi=self._piece_index(ax), alone=alone,
                          arts=self._drag_artists(ds_id, alone))
        self.cw.configure(cursor="fleur")

    @staticmethod
    def _ctrl(event):
        """Ctrl held during a mouse event (also when the canvas did not get the key)."""
        if "ctrl" in (getattr(event, "modifiers", None) or ()):
            return True
        if event.key and ("control" in event.key or event.key.startswith("ctrl")):
            return True
        try:
            return bool(int(event.guiEvent.state) & 0x0004)
        except (AttributeError, TypeError, ValueError):
            return False

    def _drag_artists(self, ds_id, alone):
        if not alone:
            return self._group_artists(ds_id)
        return [(a, a.get_transform()) for a in self.result.artists.get(ds_id, [])]

    def _group_artists(self, ds_id):
        """Artists of a dataset and of the datasets nested under it, with their
        transforms (they move together while a curve is dragged)."""
        ids = [ds_id] + [k.id for k in self.project.children(ds_id)]
        return [(a, a.get_transform()) for i in ids for a in self.result.artists.get(i, [])]

    def _kill_point(self, event):
        # a triple click (or a quick second double-click on the same spot) must
        # not delete the next point as well
        now = time.monotonic()
        last = getattr(self, "_last_kill", None)
        self._last_kill = (now, event.x, event.y)
        if last and now - last[0] < 0.5 and abs(event.x - last[1]) + abs(event.y - last[2]) < 4:
            return
        ids = self.selected_ids()
        hit = self.pick_point(event.x, event.y, ids)
        if hit is None:
            self.set_status("☠ No dot there: double-click right on a dot of the "
                            "highlighted curve(s).")
            return
        ds_id, row = hit
        ds = self.project.get(ds_id)
        self.push_undo()
        ds.excluded = tuple(sorted(set(ds.excluded) | {row}))
        self.changed(tree=False)
        self.set_status(f"☠ Deleted point {row + 1} (x = {ds.x[row]:.6g}, "
                        f"y = {ds.y[row]:.6g}) of '{ds.label}'.  Ctrl+Z to undo.")

    def restore_points(self):
        ids = [i for i in self._need_selection() if self.project.get(i).excluded]
        if not ids:
            self.set_status("No deleted points in the selected datasets.")
            return
        self.push_undo()
        n = 0
        for i in ids:
            ds = self.project.get(i)
            n += len(ds.excluded)
            ds.excluded = ()
        self.changed(tree=False)
        self.set_status(f"{n} point(s) restored.")

    # ---- mouse on the data points (tab "Move data points")
    def points_mode(self):
        """What the mouse does on the data points now: off, kill or move.  It
        works only while the points tab is open."""
        mode = self.points_var.get()
        if mode == "off" or self.tabs.current() != POINTS_TAB:
            return "off"
        return mode

    def toggle_kill(self):
        if self.points_var.get() == "kill" and self.tabs.current() == POINTS_TAB:
            self.points_var.set("off")
        else:
            self.show_tab(POINTS_TAB)
            self.points_var.set("kill")

    def _points_mode_changed(self):
        mode = self.points_var.get()
        if mode == getattr(self, "_points_prev", "off"):
            return
        if mode != "off" and not self.selected_ids():
            messagebox.showinfo("Data points", "Select in the list the dataset(s) whose points "
                                "you want to delete or move, then choose the action.",
                                parent=self.root)
            self.points_var.set("off")
            return
        self._points_prev = mode
        if mode != "off":
            self._leave_toolbar_mode()
            if self.tabs.current() != POINTS_TAB:
                self.show_tab(POINTS_TAB)       # the actions work only in their tab
        self._points_active = self.points_mode() != "off"
        self._cancel_point_drag()
        self._set_points_cursor()
        self._points_status()
        self.redraw()

    def _move_dir_changed(self):
        self._set_points_cursor()
        if self.points_mode() == "move":
            self._points_status()

    def _points_status(self):
        mode = self.points_mode()
        if mode == "kill":
            self.set_status("\u2620 Delete points: double-click a dot of the highlighted "
                            "curve(s).  Ctrl+Z to undo.")
        elif mode == "move":
            d = dict(MOVE_DIRS)[self.move_dir_var.get()].lower()
            self.set_status(f"\u2725 Move points ({d}): drag a dot of the highlighted curve(s).  "
                            "Ctrl+Z to undo.")
        else:
            self.set_status("Data points: mouse off.")

    def _set_points_cursor(self):
        mode = self.points_mode()
        cursor = (self.skull if mode == "kill" else
                  MOVE_CURSORS[self.move_dir_var.get()] if mode == "move" else "")
        try:
            self.cw.configure(cursor=cursor)
        except tk.TclError:
            self.cw.configure(cursor="")

    def _start_point_drag(self, event):
        ids = self.selected_ids()
        hit = self.pick_point(event.x, event.y, ids)
        if hit is None:
            self.set_status("\u2725 No dot there: press the mouse right on a dot of the "
                            "highlighted curve(s) and drag it.")
            return
        ds_id, row = hit
        ds = self.project.get(ds_id)
        how = self.move_dir_var.get()
        if how in ("x", "xy") and ds.xcol < 0:
            if how == "x":
                self.set_status(f"'{ds.label}': X is the row number, it cannot be moved.  "
                                "Choose another X column in the table window, or move in Y.")
                return
            how = "y"
        if how in ("y", "xy") and float(ds.style["y_scale"]) == 0:
            if how == "y":
                self.set_status(f"'{ds.label}': its Y scale factor is 0, Y cannot be moved.")
                return
            how = "x"
        x, y, _, _, idx = self.result.curves[ds_id]
        k = int(np.flatnonzero(idx == row)[0])
        lines = [a for a in self.result.artists.get(ds_id, [])
                 if isinstance(a, Line2D) and len(a.get_xdata()) == len(x)]
        ax = self._piece(event.x, event.y)
        self._pdrag = dict(id=ds_id, row=row, k=k, how=how, ax=ax, pi=self._piece_index(ax),
                           px=event.x, py=event.y, moved=False,
                           x0=float(x[k]), y0=float(y[k]), x=float(x[k]), y=float(y[k]),
                           lines=[(a, np.array(a.get_xdata(), float),
                                   np.array(a.get_ydata(), float)) for a in lines])

    def _point_drag_motion(self, event):
        d = self._pdrag
        if not d["moved"]:
            if abs(event.x - d["px"]) + abs(event.y - d["py"]) < 3:
                return                      # a click, not a drag: the value stays as it is
            d["moved"] = True
        x, y = d["ax"].transData.inverted().transform((event.x, event.y))
        if not (np.isfinite(x) and np.isfinite(y)):
            return
        d["x"] = float(x) if d["how"] in ("x", "xy") else d["x0"]
        d["y"] = float(y) if d["how"] in ("y", "xy") else d["y0"]
        for a, xs, ys in d["lines"]:
            xs, ys = xs.copy(), ys.copy()
            xs[d["k"]], ys[d["k"]] = d["x"], d["y"]
            a.set_data(xs, ys)
        self.canvas.draw_idle()
        nx, ny = self._point_raw(d)
        self.set_status(f"\u2725 Point {d['row'] + 1}:  x = {nx:.6g}   y = {ny:.6g}")

    def _point_raw(self, d):
        """Table values of the dragged point (the plot shows x + X offset and
        y * Y scale + Y offset), rounded to what one screen pixel can tell."""
        ds = self.project.get(d["id"])
        st = ds.style
        ys = float(st["y_scale"])
        qx, qy = self._quantum(d["ax"])
        nx, ny = float(ds.x[d["row"]]), float(ds.y[d["row"]])
        if d["how"] in ("x", "xy"):
            nx = d["x"] - float(st["x_offset"])
            if qx and np.isfinite(nx / qx):
                nx = round(nx / qx) * qx
            nx = float(f"{nx:.10g}")
        if d["how"] in ("y", "xy"):
            ny = (d["y"] - float(st["y_offset"])) / ys
            q = qy / abs(ys) if qy else None
            if q and np.isfinite(q) and q > 0:
                q = 10.0 ** np.floor(np.log10(q))
                if np.isfinite(ny / q):
                    ny = round(ny / q) * q
            ny = float(f"{ny:.10g}")
        return nx, ny

    def _finish_point_drag(self):
        d, self._pdrag = self._pdrag, None
        ds = self.project.get(d["id"])
        if ds is None:
            return
        if not d["moved"] or (d["x"], d["y"]) == (d["x0"], d["y0"]):
            self.redraw()
            return
        nx, ny = self._point_raw(d)
        if not (np.isfinite(nx) and np.isfinite(ny)) or max(abs(nx), abs(ny)) >= 1e300:
            self.redraw()
            self.set_status("\u2725 The point cannot go there (the value would be infinite).")
            return
        row = d["row"]
        ox, oy = float(ds.x[row]), float(ds.y[row])
        changes = []
        if d["how"] in ("x", "xy") and ds.xcol >= 0 and nx != ox:
            changes.append((ds.xcol, nx))
        if d["how"] in ("y", "xy") and ny != oy:
            changes.append((ds.ycol, ny))
        if not changes:
            self.redraw()
            return
        self.push_undo()
        moved = []
        for col, v in changes:
            old = ox if col == ds.xcol else oy
            moved.append(f"{'x' if col == ds.xcol else 'y'}: {old:.6g} \u2192 {v:.6g}")
            ds.set_cell(col, row, v)
            ds.formulas.pop(ds.names[col], None)      # the column is no longer a formula
        self.changed(tree=False)
        moved = "   ".join(moved)
        self.set_status(f"\u2725 Point {row + 1} of '{ds.label}' moved   {moved}   "
                        "(Ctrl+Z to undo)")

    def _piece_index(self, ax):
        """Where an axes is in the drawing, to find it again after a redraw."""
        pieces = list(self.result.axes)
        return pieces.index(ax) if ax in pieces else (-2 if ax is self.result.ax else -1)

    def _axes_at(self, pi):
        if pi == -2:
            return self.result.ax
        pieces = list(self.result.axes)
        return pieces[pi] if 0 <= pi < len(pieces) else None

    def _reattach_drags(self):
        """After a redraw during a drag (e.g. a selection refresh) the axes and
        lines are new objects: the drag goes on with them."""
        res = self.result
        d = self._pdrag
        if d is not None:
            curve = res.curves.get(d["id"])
            pos = np.flatnonzero(curve[4] == d["row"]) if curve is not None else []
            ax = self._axes_at(d["pi"])
            if curve is None or len(pos) == 0 or ax is None:
                self._pdrag = None
            else:
                x = curve[0]
                d["k"], d["ax"] = int(pos[0]), ax
                d["lines"] = []
                for a in res.artists.get(d["id"], []):
                    if isinstance(a, Line2D) and len(a.get_xdata()) == len(x):
                        xs, ys = np.array(a.get_xdata(), float), np.array(a.get_ydata(), float)
                        d["lines"].append((a, xs.copy(), ys.copy()))
                        if d["moved"]:
                            xs[d["k"]], ys[d["k"]] = d["x"], d["y"]
                            a.set_data(xs, ys)
        d = self._drag
        if d:
            ax = self._axes_at(d.get("pi", -1))
            if d["id"] not in res.artists or ax is None:
                self._drag = None
                self.cw.configure(cursor="")
            else:
                d["ax"] = ax
                d["arts"] = self._drag_artists(d["id"], d.get("alone", False))
                self._shift_artists(d["arts"], d["dx"], d["dy"])
        if self._pdrag is not None or self._drag:
            self.canvas.draw_idle()

    def _cancel_point_drag(self):
        if self._pdrag is not None:
            self._pdrag = None
            self.redraw()

    @staticmethod
    def _shift_artists(arts, dx, dy):
        """Move artists by (dx, dy) data units while a curve is dragged; the
        waterfall labels stay at the right edge and move only vertically."""
        for a, orig in arts:
            sx = 0.0 if getattr(a, "samplot_yonly", False) else dx
            a.set_transform(Affine2D().translate(sx, dy) + orig)

    def _label_drag_motion(self, event):
        d = self._label_drag
        k = 72.0 / self.fig.dpi
        # not beyond the right edge of the frame
        d["dx"], d["dy"] = min(event.x - d["x0"], d["ox"] / k), event.y - d["y0"]
        tr = Affine2D().translate(d["dx"], d["dy"])
        for a, orig in d["arts"]:
            a.set_transform(orig + tr)
        self.canvas.draw_idle()
        self.set_status(f"Labels: X offset {d['ox'] - d['dx'] * k:.1f} pt, "
                        f"Y offset {d['oy'] + d['dy'] * k:+.1f} pt")

    def _label_drag_end(self):
        d, self._label_drag = self._label_drag, None
        self.cw.configure(cursor="")
        if abs(d["dx"]) < 1 and abs(d["dy"]) < 1:
            for a, orig in d["arts"]:
                a.set_transform(orig)
            self.canvas.draw_idle()
            return
        k = 72.0 / self.fig.dpi
        # the labels stay inside the frame: X offset from its right edge
        new_dx = max(0.0, d["ox"] - d["dx"] * k)
        self.push_undo()
        L = self.project.settings["legend"]
        L["waterfall_dx"] = round(new_dx * 2) / 2
        L["waterfall_dy"] = round((d["oy"] + d["dy"] * k) * 2) / 2
        self.changed(tree=False)
        self.set_status(f"Labels moved: X offset {L['waterfall_dx']:g} pt, Y offset "
                        f"{L['waterfall_dy']:g} pt (Text & legend tab).  Ctrl+Z to undo.")

    def on_motion(self, event):
        if self._pdrag is not None:
            self._point_drag_motion(event)
            return
        if self._label_drag is not None:
            self._label_drag_motion(event)
            return
        if self._drag:
            d = self._drag
            x, y = d["ax"].transData.inverted().transform((event.x, event.y))
            if not (np.isfinite(x) and np.isfinite(y)):
                return
            d["dx"] = x - d["x0"] if d["mode"] in ("x", "xy") else 0.0
            d["dy"] = y - d["y0"] if d["mode"] in ("y", "xy") else 0.0
            self._shift_artists(d["arts"], d["dx"], d["dy"])
            self.canvas.draw_idle()
            ds = self.project.get(d["id"])
            self.set_status(f"Moving '{ds.label}':  dX = {d['dx']:+.6g}   dY = {d['dy']:+.6g}")
            return
        if self.toolbar.mode:
            return
        pm = self.points_mode()
        labels = getattr(self.result, "labels", None) if self.result else None
        if pm == "kill":
            cursor = self.skull
        elif pm == "move":
            cursor = MOVE_CURSORS[self.move_dir_var.get()]
        elif labels and any(t.contains(event)[0] for t in labels):
            cursor = "fleur"
        elif self.project.settings["view"]["drag_mode"] == "off":
            cursor = ""
        else:
            now = time.monotonic()
            if now - self._hover_t < 0.06:
                return
            self._hover_t = now
            over = event.inaxes is not None and self.pick_curve(event.x, event.y) is not None
            cursor = "hand2" if over else ""
        if str(self.cw.cget("cursor")) != cursor:
            self.cw.configure(cursor=cursor)

    def on_release(self, event):
        if self._pdrag is not None:
            self._finish_point_drag()
            return
        if self._label_drag is not None:
            self._label_drag_end()
            return
        if self._legend_press is not None:
            before, self._legend_press = self._legend_press, None
            self.root.after(20, lambda: self._legend_moved(before))
            return
        if not self._drag:
            return
        d, self._drag = self._drag, None
        self.cw.configure(cursor="")
        if d["dx"] == 0 and d["dy"] == 0:
            for a, orig in d["arts"]:
                a.set_transform(orig)
            self.canvas.draw_idle()
            return
        ds = self.project.get(d["id"])
        self.push_undo()
        ox, oy = float(ds.style["x_offset"]), float(ds.style["y_offset"])
        self._add_offset(ds, d["dx"], d["dy"])
        kids = self.project.children(ds.id) if d.get("alone") else []
        if kids:              # a curve moved on its own: the lines nested under it stay
            ddx, ddy = float(ds.style["x_offset"]) - ox, float(ds.style["y_offset"]) - oy
            ys = float(ds.style["y_scale"])
            for k in kids:
                st = k.style
                st["x_offset"] = float(f"{float(st['x_offset']) - ddx:.10g}")
                if ys != 0 and np.isfinite(ys):
                    st["y_offset"] = float(f"{float(st['y_offset']) - ddy / ys:.10g}")
        self.changed()
        self.set_status(f"'{ds.label}' moved: X offset {ds.style['x_offset']:.6g}, "
                        f"Y offset {ds.style['y_offset']:.6g}  (Ctrl+Z to undo)")

    def _quantum(self, ax=None):
        """Size of one screen pixel in data units, rounded down to a power of 10."""
        ax = ax or self.result.ax
        inv = ax.transData.inverted()
        c = ax.transAxes.transform((0.5, 0.5))
        p0, p1 = inv.transform(c), inv.transform(c + 1.0)
        out = []
        for v in np.abs(p1 - p0):
            out.append(10.0 ** np.floor(np.log10(v)) if np.isfinite(v) and v > 0 else None)
        return out

    def _add_offset(self, ds, dx, dy):
        qx, qy = self._quantum()
        for key, delta, q in (("x_offset", dx, qx), ("y_offset", dy, qy)):
            if delta == 0:
                continue
            v = float(ds.style[key]) + delta
            if q:
                v = round(v / q) * q
            ds.style[key] = float(f"{v:.10g}")

    def _legend_moved(self, before):
        leg = self.result.legend if self.result else None
        if leg is None:
            return
        bb = leg.get_window_extent()
        if np.allclose(bb.bounds, before, atol=0.5):
            return
        x0, y0 = self.result.main.transAxes.inverted().transform((bb.x0, bb.y0))
        self.push_undo()
        L = self.project.settings["legend"]
        L["loc"], L["x"], L["y"] = "custom", round(float(x0), 4), round(float(y0), 4)
        self.changed(tree=False)
        self.set_status("Legend moved (position: custom).")

    def nudge(self, kx, ky, big):
        mode = self.project.settings["view"]["drag_mode"]
        if mode == "off":
            self.set_status("Choose a drag mode (X, Y or XY) to move curves with the arrow keys.")
            return "break"
        if mode == "x":
            ky = 0
        if mode == "y":
            kx = 0
        ids = [d.id for d in self._arrange_targets(self.selected_ids())]
        if (kx == 0 and ky == 0) or not ids or self.result is None:
            return "break"
        n = 10 if big else 1
        ax = self.result.ax
        inv = ax.transData.inverted()
        c = ax.transAxes.transform((0.5, 0.5))
        p0 = inv.transform(c)
        p1 = inv.transform(c + np.array([kx * n, ky * n], dtype=float))
        dx, dy = (p1 - p0) * np.array([abs(kx), abs(ky)])
        self.push_undo("nudge")
        for i in ids:
            self._add_offset(self.project.get(i), dx, dy)
        self.changed()
        return "break"

    # ================================================================ data loading
    def load_data(self):
        paths = ask_open_files(self.root, "Load data", self._last_dir, DATA_TYPES)
        if paths:
            self._last_dir = os.path.dirname(paths[0])
            self.import_files(list(paths))

    def import_files(self, paths, ask=True):
        sources = [Source(os.path.basename(p), path=p) for p in paths]
        if ask:
            self._import_with_dialog(sources)
            return
        results, errors = [], []                 # automatic: default format and columns
        for s in sources:
            t = s.parse(dict(dataio.DEFAULT_FORMAT))
            if t is None:
                errors.append(f"{s.name}: {s.error}")
                continue
            x, y = (0, 1) if t.ncols >= 2 else (-1, 0)
            results.append(dict(source=s, table=t, x=x, y=y, err=-1, show=True, fmt=t.fmt))
        self._add_imported(results)
        if errors:
            messagebox.showwarning("Some files were not loaded", "\n".join(errors[:20]),
                                   parent=self.root)

    def _import_with_dialog(self, sources):
        dlg = ImportDialog(self.root, sources, fmt=self.last_fmt, columns=self.last_cols)
        if dlg.result:
            r = dlg.result[0]
            self.last_fmt = dict(r["fmt"])
            self.last_cols = (r["x"], [r["y"]], r["err"])
            self._add_imported(dlg.result)

    def paste_data(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            messagebox.showinfo("Paste", "The clipboard is empty.", parent=self.root)
            return
        n = sum(1 for d in self.project.datasets if d.meta.get("source") == "clipboard") + 1
        self._import_with_dialog([Source(f"pasted {n}", text=text)])

    def _add_imported(self, results):
        new = []
        for r in results:
            src, t = r["source"], r["table"]
            label = dataio.default_label(src.path) if src.path else src.name
            fmt = dict(r["fmt"], x=r["x"], y=r["y"], err=r["err"])
            cols = f"x={'row' if r['x'] < 0 else r['x'] + 1} y={r['y'] + 1}" + \
                   (f" err={r['err'] + 1}" if r["err"] >= 0 else "")
            new.append(Dataset(
                columns=list(t.data.T), titles=t.names, xcol=r["x"], ycol=r["y"], ecol=r["err"],
                style={"label": label, "visible": bool(r["show"])},
                meta={"source": os.path.abspath(src.path) if src.path else "clipboard",
                      "columns": cols, "format": fmt,
                      "loaded": time.strftime("%Y-%m-%d %H:%M:%S")}))
        if new:
            self.push_undo()
            for ds in new:
                self.project.add_dataset(ds)
            self.changed()
            self.tree.selection_set([str(d.id) for d in new])
            hidden = sum(1 for d in new if not d.style["visible"])
            self.set_status(f"Loaded {len(new)} dataset(s)"
                            + (f", {hidden} not drawn (tick them to draw)." if hidden else "."))

    def reload_selected(self):
        ids = self._need_selection()
        if not ids:
            return
        cm_ids = [i for i in ids if cmole.item_key(self.project.get(i))]
        if cm_ids:
            self.reload_curvemole(cm_ids)
            ids = [i for i in ids if i not in cm_ids]
            if not ids:
                return
        done, errors = [], []
        tables = {}
        for i in ids:
            ds = self.project.get(i)
            path = ds.meta.get("source") or ""
            if not os.path.isfile(path):
                errors.append(f"{ds.label}: no file to read ({path or 'typed in'})")
                continue
            fmt = dict(ds.meta.get("format") or {})
            try:
                tables[i] = dataio.read_file(path, {k: v for k, v in fmt.items()
                                                    if k in dataio.DEFAULT_FORMAT})
            except (OSError, ValueError) as exc:
                errors.append(f"{ds.label}: {exc}")
        if tables:
            self.push_undo()
            for i, t in tables.items():
                ds = self.project.get(i)
                ds.set_table(list(t.data.T), None, t.names, ds.xcol, ds.ycol, ds.ecol)
                done.append(ds.label)
            self.changed()
            self.set_status(f"Reloaded from file: {', '.join(done)}  (Ctrl+Z to undo).")
        if errors:
            messagebox.showwarning("Reload", "\n".join(errors[:20]), parent=self.root)

    # ================================================================ CurveMole
    def import_curvemole(self):
        path = ask_open_file(self.root, "Open a CurveMole project or analysis export",
                             self._last_dir, CURVEMOLE_TYPES)
        if path:
            self._last_dir = os.path.dirname(path)
            self.open_curvemole(path)

    def _curvemole_bundle(self, path):
        """Read a CurveMole project / export; None (after telling why) if impossible."""
        command = None
        while True:
            self.set_status("Reading the CurveMole analysis..." if not
                            path.lower().endswith(".fitproj") else
                            "CurveMole is exporting the project (this can take a few seconds)...")
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            try:
                return cmole.open_source(path, command)
            except cmole.NeedCurveMole:
                if not messagebox.askyesno(
                        "CurveMole", "A CurveMole project (.fitproj) is opened through CurveMole "
                        "itself, which was not found on this computer.\n\n"
                        "Do you want to show where CurveMole is (the curvemole command or the "
                        "CurveMole AppImage)?\n\nWithout CurveMole: in CurveMole choose File "
                        "\u203a Export analysis bundle, then open the manifest.json of the "
                        "exported folder (or the folder zipped).", parent=self.root):
                    return None
                prog = ask_open_file(self.root, "Where is CurveMole?", os.path.expanduser("~"),
                                     [("CurveMole program", "*")])
                if not prog:
                    return None
                command = cmole._program_command(prog)
                try:
                    cmole.save_program(prog)
                except OSError:
                    pass
            except (cmole.CurveMoleError, OSError, UnicodeDecodeError) as exc:
                messagebox.showerror("CurveMole", str(exc), parent=self.root)
                return None
            finally:
                self.root.config(cursor="")
                self.set_status("")

    def open_curvemole(self, path):
        bundle = self._curvemole_bundle(path)
        if bundle is not None:
            return CurveMoleDialog(self, bundle, self._add_curvemole)
        return None

    def _add_curvemole(self, bundle, selection, options):
        groups = cmole.import_curves(bundle, selection, options)
        if not groups:
            return
        self.push_undo()
        P = self.project
        for parent, kids in groups:
            P.add_dataset(parent, assign_color=False, relink=False)
            for k in kids:
                k.parent = parent.id
                P.add_dataset(k, assign_color=False, relink=False)
        P.relink()
        if options.get("labels"):
            c = bundle.curve(groups[0][0].meta["curvemole"]["curve_id"])
            if c is not None:
                P.settings["xlabel"]["text"] = cmole.axis_label(c.x_label, c.x_unit) or "x"
                P.settings["ylabel"]["text"] = cmole.axis_label(c.y_label, c.y_unit) or "y"
        self.changed()
        self.tree.selection_set([str(p.id) for p, _ in groups])
        self.tabs.sync()
        n = sum(1 + len(k) for _, k in groups)
        self.set_status(f"From CurveMole '{bundle.project}': {len(groups)} curve(s), {n} "
                        "dataset(s); the fit functions are nested under their curve.  "
                        "Ctrl+Z to undo.")

    def reload_curvemole(self, ids=None):
        """Read the CurveMole analysis again (e.g. after a new fit) and update the
        values of the imported curves and functions, keeping their style."""
        ids = ids or self.selected_ids()
        P = self.project
        parents = []
        for i in ids:
            ds = P.get(i)
            if ds is None or not cmole.item_key(ds):
                continue
            top = P.top(ds)
            if cmole.item_key(top) and top not in parents:
                parents.append(top)
        if not parents:
            messagebox.showinfo("Reload from CurveMole", "Select in the list a curve imported "
                                "from CurveMole (or one of its functions).", parent=self.root)
            return
        by_source = {}
        for top in parents:
            by_source.setdefault(top.meta["curvemole"].get("source", ""), []).append(top)
        report, changed = [], False
        for source, tops in by_source.items():
            if not source or not os.path.exists(source):
                report.append(f"{os.path.basename(source) or '?'}: not found any more")
                continue
            bundle = self._curvemole_bundle(source)
            if bundle is None:
                continue
            if not changed:
                self.push_undo()
                changed = True
            for top in tops:
                report.extend(self._refresh_group(bundle, top))
        if changed:
            self.changed()
            self.tabs.sync()
        self.set_status("Reloaded from CurveMole: values updated, styles kept.  Ctrl+Z to undo."
                        if changed else "Nothing reloaded.")
        if report:
            messagebox.showinfo("Reload from CurveMole", "\n".join(report[:20]),
                                parent=self.root)

    def _refresh_group(self, bundle, top):
        P = self.project
        rec = top.meta["curvemole"]
        curve = bundle.curve(rec.get("curve_id"))
        if curve is None:
            return [f"'{top.label}': the curve is no longer in the CurveMole project"]
        opts = dict(cmole.DEFAULT_OPTIONS, **(rec.get("options") or {}))
        group = [top] + P.children(top.id)
        have = {cmole.item_key(d)[1]: d for d in group if cmole.item_key(d)}
        multi = any(d.label.startswith(f"{curve.name}: ") for d in group[1:])
        notes, nc = [], 0
        for key, role, comp, label, drawn in cmole.items(curve):
            new = cmole.build(bundle, curve, key, opts, multi, top.style.get("color"),
                              comp_index=nc)
            if role == "component" and not comp.is_background:
                nc += 1
            old = have.pop(key, None)
            if old is None:
                if key == "data":
                    continue
                new.parent = top.id
                new.style["visible"] = drawn
                P.add_dataset(new, assign_color=False, relink=False)
                notes.append(f"'{curve.name}': new item '{new.label}' added")
                continue
            excluded = old.excluded
            if key in ("data", "residual"):        # CurveMole's masks + points deleted here
                excluded = set(new.excluded) | (set(old.excluded) if old.nrows == new.nrows
                                                else set())
            elif old.nrows != new.nrows:
                excluded = ()
            old.set_table(new.columns, new.names, new.titles, new.xcol, new.ycol, new.ecol,
                          excluded)
            if key == "fit":                    # "Fit" / "Model (outdated)" follows the state
                for lab in ("Fit", "Model (not fitted)", "Model (outdated)"):
                    if old.style["label"].endswith(lab):
                        old.style["label"] = old.style["label"][:-len(lab)] + curve.model_label()
            keep = old.meta["curvemole"].get("options") if key == "data" else None
            old.meta = new.meta
            if keep:
                old.meta["curvemole"]["options"] = keep
        for key, d in have.items():
            notes.append(f"'{d.label}': no longer in the CurveMole project (left as it is)")
        P.relink()
        return notes

    # ================================================================ files
    def confirm_discard(self):
        if not self.modified:
            return True
        ans = messagebox.askyesnocancel("Unsaved changes",
                                        "Save the current project first?", parent=self.root)
        if ans is None:
            return False
        return self.save_project() if ans else True

    def _set_project(self, project, path):
        for d in list(self.open_dialogs):
            d.close()
        self.project = project
        self.path = path
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.modified = False
        self._pdrag = None
        self.view_override = None
        self.points_var.set("off")
        self._sync_view_vars()
        self._update_title()
        self.refresh_tree()
        self.redraw()
        self.tabs.sync()
        self.refresh_panels()

    def new_project(self):
        if self.confirm_discard():
            p = Project()
            self._apply_default_style(p)
            self._set_project(p, None)

    def open_project(self, path=None, ask=True):
        if ask and not self.confirm_discard():
            return
        if not path:
            path = ask_open_file(self.root, "Open project", self._last_dir, PROJECT_TYPES)
        if not path:
            return
        try:
            project, warnings = projectio.load_project(path)
        except Exception as exc:
            messagebox.showerror("Open project", f"Cannot read {path}:\n{exc}", parent=self.root)
            return
        self._last_dir = os.path.dirname(os.path.abspath(path))
        self._set_project(project, os.path.abspath(path))
        self.set_status(f"Opened {path}: {len(project.datasets)} dataset(s).")
        if warnings:
            messagebox.showwarning("Open project", "\n".join(warnings[:20]), parent=self.root)

    def save_project(self, save_as=False):
        self.tabs.flush()
        path = self.path
        if save_as or not path:
            path = ask_save_file(
                self.root, "Save project", self._last_dir,
                os.path.basename(self.path) if self.path else "project.sam", ".sam",
                PROJECT_TYPES)
            if not path:
                return False
        try:
            projectio.save_project(self.project, path)
        except Exception as exc:
            messagebox.showerror("Save project", f"Cannot write {path}:\n{exc}", parent=self.root)
            return False
        self.path = os.path.abspath(path)
        self._last_dir = os.path.dirname(self.path)
        self.modified = False
        self._update_title()
        self.set_status(f"Saved {self.path}")
        return True

    def export_now(self):
        if self.export_dialog is not None and not self.export_dialog.apply():
            return
        fmt = self.project.settings["export"]["format"]
        base = os.path.splitext(os.path.basename(self.path))[0] if self.path else "figure"
        path = ask_save_file(self.export_dialog or self.root, "Export figure", self._last_dir,
                             f"{base}.{fmt}", "." + fmt,
                             [(fmt.upper(), "*." + fmt), ("All files", "*")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        supported = Figure().canvas.get_supported_filetypes()
        if ext in supported:
            fmt = ext                      # the extension typed decides the format
        elif ext:
            messagebox.showerror(
                "Export", f"'.{ext}' is not an image format samplot can write.\n"
                "Use one of: " + ", ".join("." + e for e in sorted(supported)), parent=self.root)
            return
        else:
            path += "." + fmt
        try:
            export_figure(self.project, path, fmt)
        except Exception as exc:
            if not isinstance(exc, (ValueError, OSError)):
                traceback.print_exc()
            messagebox.showerror("Export", f"Export failed:\n{exc}", parent=self.root)
            return
        self._last_dir = os.path.dirname(os.path.abspath(path))
        self.set_status(f"Exported {path}" + (
            "   (with the ranges of the Axes tab, not the temporary zoom: Home shows them)"
            if self.view_override else ""))

    # ---- styles
    @staticmethod
    def _style_only(settings):
        out = {}
        for sec in D.STYLE_SECTIONS:
            if sec in settings:
                out[sec] = {k: v for k, v in settings[sec].items() if (sec, k) not in NOT_STYLE}
        return out

    def _apply_default_style(self, project):
        if os.path.exists(STYLE_FILE):
            try:
                settings, _ = projectio.load_style(STYLE_FILE)
                merge_settings(project.settings, self._style_only(settings))
                schema.sanitize_settings(project.settings)
            except Exception:
                traceback.print_exc()

    def save_default_style(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            p = Project(self._style_only(self.project.settings))
            projectio.save_project(p, STYLE_FILE, include_data=False,
                                   sections=D.STYLE_SECTIONS)
        except Exception as exc:
            messagebox.showerror("Save style", str(exc), parent=self.root)
            return
        self.set_status(f"Style saved as default for new projects ({STYLE_FILE}).")

    def import_style(self):
        path = ask_open_file(self.root, "Import style from project", self._last_dir,
                             PROJECT_TYPES)
        if not path:
            return
        try:
            settings, _ = projectio.load_style(path)
        except Exception as exc:
            messagebox.showerror("Import style", str(exc), parent=self.root)
            return
        style = self._style_only(settings)
        if not style:
            messagebox.showerror("Import style", f"{os.path.basename(path)} contains no samplot "
                                 "graph settings.", parent=self.root)
            return
        self.push_undo()
        merge_settings(self.project.settings, style)
        warnings = schema.sanitize_settings(self.project.settings)
        self.changed(tree=False)
        if warnings:
            messagebox.showwarning("Import style", "\n".join(warnings[:20]), parent=self.root)

    def reset_style(self):
        self.push_undo()
        for sec in D.STYLE_SECTIONS:
            for k, v in D.DEFAULT_SETTINGS[sec].items():
                if (sec, k) not in NOT_STYLE:
                    self.project.settings[sec][k] = copy.deepcopy(v)
        self.changed(tree=False)

    # ---- window layout (sizes chosen by the user are remembered)
    def _restore_layout(self):
        L = {}
        try:
            with open(LAYOUT_FILE, encoding="utf-8") as fh:
                L = json.load(fh)
            if not isinstance(L, dict):
                L = {}
        except (OSError, ValueError):
            pass
        geo = self._fit_geometry(L.get("geometry"))
        if geo:
            self.root.geometry(geo)
        side = L.get("side_width", SIDE_WIDTH)
        lst = L.get("list_height", LIST_HEIGHT)
        tab = L.get("tab")

        def apply(tries=0, last=None):
            r = self.root
            r.update_idletasks()
            w, h = self.main_pw.winfo_width(), self.main_pw.winfo_height()
            # wait for the window to get its real, stable size: before that Tk
            # reports provisional ones and the panels would be squeezed
            if (not r.winfo_ismapped() or (w, h) != last or w < 600 or h < 300) and tries < 40:
                r.after(100, apply, tries + 1, (w, h))
                return
            if isinstance(side, int) and not isinstance(side, bool):
                self._set_sash(self.main_pw, min(max(side, 220), max(220, w - 250)))
            if isinstance(lst, int) and not isinstance(lst, bool):
                self._set_sash(self.side, min(max(lst, 60), max(60, h - 200)))
            if tab in self.tabs.tabs_by_name and tab != DM_TAB:
                self.tabs.select(tab)
        self.root.after(100, apply)

    def _fit_geometry(self, geo):
        """A saved window geometry, made to fit the present screen (it may be
        smaller than the one the file was written on)."""
        m = re.fullmatch(r"(\d{1,6})x(\d{1,6})(?:\+(-?\d{1,6})\+(-?\d{1,6}))?",
                         geo if isinstance(geo, str) else "")
        if not m:
            return None
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w = min(max(int(m[1]), 640), sw)
        h = min(max(int(m[2]), 420), sh)
        if m[3] is None:
            return f"{w}x{h}"
        x = min(max(int(m[3]), 0), max(0, sw - w))
        y = min(max(int(m[4]), 0), max(0, sh - h))
        return f"{w}x{h}+{x}+{y}"

    def save_layout(self):
        try:
            L = {"geometry": self.root.winfo_geometry(), "tab": self.tabs.current()}
            if str(self.side) in self.main_pw.panes():
                L["side_width"] = int(self.main_pw.sashpos(0))
            if str(self.left) in self.side.panes() and len(self.side.panes()) > 1:
                L["list_height"] = int(self.side.sashpos(0))
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(LAYOUT_FILE, "w", encoding="utf-8") as fh:
                json.dump(L, fh)
        except (OSError, tk.TclError, ValueError):
            pass

    def quit(self):
        if self.confirm_discard():
            self.save_layout()
            self.root.destroy()


def _seg_dist(A, B, p):
    """Distance from point p to each segment A[i]-B[i] (arrays of shape (n, 2))."""
    AB = B - A
    AP = p - A
    L2 = (AB ** 2).sum(axis=1)
    t = np.where(L2 > 0, (AP * AB).sum(axis=1) / np.where(L2 > 0, L2, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    proj = A + t[:, None] * AB
    return np.hypot(proj[:, 0] - p[0], proj[:, 1] - p[1])


def set_window_icon(root):
    """Use the samplot icon for the main window (and its dialogs)."""
    try:
        imgs = [tk.PhotoImage(master=root, file=icon_path(size)) for size in (256, 64, 32)]
        root.iconphoto(True, *imgs)
        root._samplot_icons = imgs          # keep a reference
    except (tk.TclError, OSError):
        pass


def main(argv=None):
    import argparse
    import sys
    from . import desktop
    parser = argparse.ArgumentParser(
        prog="samplot",
        description="samplot - interactive XY data plotting with publication-quality export.")
    parser.add_argument("files", nargs="*",
                        help="data files to load, or one project file (.sam)")
    parser.add_argument("--version", action="version", version=f"samplot {D.VERSION}")
    parser.add_argument("--install-desktop", action="store_true",
                        help="add samplot to the desktop application menu (Linux)")
    parser.add_argument("--uninstall-desktop", action="store_true",
                        help="remove the desktop menu entry")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.install_desktop:
        desktop.install()
        return
    if args.uninstall_desktop:
        desktop.uninstall()
        return
    root = tk.Tk(className="samplot")
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{min(1400, sw - 40)}x{min(900, sh - 90)}+20+20")
    root.minsize(640, 420)
    set_window_icon(root)
    App(root, args.files)
    root.mainloop()


__all__ = ["App", "main", "simpledialog"]
