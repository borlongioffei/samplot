# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Import dialog: preview the files and choose their format before loading.

The raw lines are shown coloured by how they will be read (data, column
names, comments, skipped, ignored), together with the parsed table and a
small plot, and everything updates as soon as a format option changes.
Each file has a tick: unticked files are loaded but not drawn.
"""

import os
import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from . import dataio
from .render import _finite

PREVIEW_LINES = 80
STATUS_COLORS = {
    dataio.DATA: ("data", "#000000"),
    dataio.HEADER: ("column names", "#1d4ed8"),
    dataio.COMMENT: ("comment", "#808080"),
    dataio.SKIPPED: ("skipped", "#a0a0a0"),
    dataio.TEXT: ("ignored text", "#c2410c"),
    dataio.IGNORED: ("ignored numbers", "#c2410c"),
}


class Source:
    def __init__(self, name, path=None, text=None):
        self.name, self.path = name, path
        self.show = True
        self._text = text
        self.error = None
        self.table = None        # last parse
        self.table_fmt = None    # format used for self.table

    def text(self):
        if self._text is None:
            self._text = dataio.read_text(self.path)
        return self._text

    def parse(self, fmt):
        if self.table is not None and self.table_fmt == fmt:
            return self.table
        self.table, self.error, self.table_fmt = None, None, dict(fmt)
        try:
            self.table = dataio.parse_text(self.text(), fmt)
        except (ValueError, OSError) as exc:
            self.error = str(exc)
        return self.table


class ImportDialog(tk.Toplevel):
    """sources: list of Source.  After closing, .result is None (cancelled)
    or a list of dicts with keys source, table, x, y, err, show, fmt
    (x = -1: row number; err = -1: none)."""

    def __init__(self, parent, sources, fmt=None, columns=None):
        super().__init__(parent)
        self.title("Load data - preview and format")
        self.transient(parent)
        self.sources = list(sources)
        self.result = None
        self.fmt = dict(dataio.DEFAULT_FORMAT, **(fmt or {}))
        self.cols = columns          # (x, [y], err) remembered between imports
        self.current = 0
        self._job = None
        self._check_job = None
        self.names = []

        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        self._build_columns(top)        # packed from the right: never clipped
        self._build_format(top)
        self._build_files(top)

        bar = ttk.Frame(self, padding=6)           # packed first: always visible
        bar.pack(side="bottom", fill="x")
        ttk.Label(bar, text="The format and the columns apply to all the files in the list.",
                  foreground="#666").pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right")
        self.load_btn = ttk.Button(bar, text="Load", command=self._ok)
        self.load_btn.pack(side="right", padx=4)

        bottom = ttk.Frame(self, padding=(6, 2))
        bottom.pack(side="bottom", fill="x")
        self.info = ttk.Label(bottom, text="", anchor="w")
        self.info.pack(fill="x")
        self.tview = ttk.Treeview(bottom, show="headings", height=5)
        self.tview.pack(fill="x", pady=(2, 0))

        mid = ttk.PanedWindow(self, orient="horizontal")
        mid.pack(fill="both", expand=True, padx=6)
        self._build_raw(mid)
        self._build_plot(mid)
        self.bind("<Escape>", lambda e: self.destroy())

        self.geometry("1180x740")
        self._refresh_files()
        self.select_file(0)
        self.grab_set()
        self.wait_window(self)

    # ------------------------------------------------------------ widgets
    def _build_files(self, parent):
        f = ttk.LabelFrame(parent, text="Files   (✓ = draw in the graph; unticked = load only)",
                           padding=4)
        f.pack(side="left", fill="both", expand=True)
        self.files = ttk.Treeview(f, columns=("show", "name", "state"), show="headings",
                                  height=6, selectmode="browse")
        for c, t, w in (("show", "✓", 30), ("name", "File", 220), ("state", "Result", 200)):
            self.files.heading(c, text=t)
            self.files.column(c, width=w, stretch=c != "show", anchor="center" if c == "show" else "w")
        self.files.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(f, orient="vertical", command=self.files.yview)
        sb.pack(side="left", fill="y")
        self.files.configure(yscrollcommand=sb.set)
        self.files.bind("<<TreeviewSelect>>", self._file_selected)
        self.files.bind("<Button-1>", self._files_click)
        b = ttk.Frame(f)
        b.pack(side="left", fill="y", padx=(4, 0))
        ttk.Button(b, text="Tick all", command=lambda: self._tick_all(True)).pack(fill="x")
        ttk.Button(b, text="Untick all", command=lambda: self._tick_all(False)).pack(fill="x", pady=2)
        ttk.Button(b, text="Remove from list", command=self._remove_file).pack(fill="x")

    def _build_format(self, parent):
        f = ttk.LabelFrame(parent, text="Format", padding=4)
        f.pack(side="right", fill="y", padx=6)
        self.v = {k: tk.StringVar(value=str(self.fmt[k])) for k in self.fmt}
        self._labels = {}

        def combo(row, label, key, choices, width=16):
            ttk.Label(f, text=label).grid(row=row, column=0, sticky="w", pady=1)
            labels = [lab for _, lab in choices]
            var = tk.StringVar(value=dict(choices).get(self.fmt[key], labels[0]))
            cb = ttk.Combobox(f, textvariable=var, values=labels, state="readonly", width=width)
            cb.grid(row=row, column=1, sticky="w", pady=1)
            self._labels[key] = (var, choices)
            var.trace_add("write", lambda *a: self._changed())
            return cb

        combo(0, "Separator", "sep", dataio.SEP_CHOICES)
        ttk.Label(f, text="  character").grid(row=0, column=2, sticky="w")
        ttk.Entry(f, textvariable=self.v["other"], width=4).grid(row=0, column=3, sticky="w")
        combo(1, "Decimal mark", "decimal", dataio.DECIMAL_CHOICES)
        ttk.Label(f, text="Skip first lines").grid(row=2, column=0, sticky="w", pady=1)
        ttk.Spinbox(f, from_=0, to=100000, textvariable=self.v["skip"], width=8,
                    command=self._changed).grid(row=2, column=1, sticky="w", pady=1)
        ttk.Label(f, text="Comment marks").grid(row=3, column=0, sticky="w", pady=1)
        ttk.Entry(f, textvariable=self.v["comments"], width=18).grid(row=3, column=1, columnspan=3,
                                                                    sticky="w", pady=1)
        combo(4, "Column names", "header", dataio.HEADER_CHOICES)
        ttk.Label(f, text="  line").grid(row=4, column=2, sticky="w")
        ttk.Spinbox(f, from_=1, to=100000, textvariable=self.v["header_line"], width=5,
                    command=self._changed).grid(row=4, column=3, sticky="w")
        for k in ("other", "skip", "comments", "header_line"):
            self.v[k].trace_add("write", lambda *a: self._changed())
        ttk.Button(f, text="Automatic", command=self._auto).grid(row=5, column=0, columnspan=4,
                                                                  sticky="w", pady=(4, 0))

    def _build_columns(self, parent):
        f = ttk.LabelFrame(parent, text="Columns", padding=4)
        f.pack(side="right", fill="y")
        ttk.Label(f, text="X").grid(row=0, column=0, sticky="w")
        self.xvar = tk.StringVar()
        self.xcb = ttk.Combobox(f, textvariable=self.xvar, state="readonly", width=22)
        self.xcb.grid(row=0, column=1, sticky="w", pady=1)
        ttk.Label(f, text="Y").grid(row=1, column=0, sticky="w")
        self.yvar = tk.StringVar()
        self.ycb = ttk.Combobox(f, textvariable=self.yvar, state="readonly", width=22)
        self.ycb.grid(row=1, column=1, sticky="w", pady=1)
        ttk.Label(f, text="Y error").grid(row=2, column=0, sticky="w")
        self.evar = tk.StringVar()
        self.ecb = ttk.Combobox(f, textvariable=self.evar, state="readonly", width=22)
        self.ecb.grid(row=2, column=1, sticky="w", pady=1)
        ttk.Label(f, text="Each file becomes one dataset with\nall its columns; X and Y can be\n"
                          "changed later in the Dataset manager.", foreground="#666",
                  justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        for v in (self.xvar, self.yvar, self.evar):
            v.trace_add("write", lambda *a: self._columns_changed())

    def _build_raw(self, parent):
        f = ttk.Frame(parent)
        parent.add(f, weight=3)
        head = ttk.Frame(f)
        head.pack(fill="x")
        self.raw_title = ttk.Label(head, text="", font=("TkDefaultFont", 9, "bold"))
        self.raw_title.pack(side="left")
        for st in (dataio.DATA, dataio.HEADER, dataio.COMMENT, dataio.SKIPPED, dataio.TEXT):
            name, color = STATUS_COLORS[st]
            ttk.Label(head, text=f"  ■ {name}", foreground=color).pack(side="left")
        ttk.Label(head, text="   ⇥ = tab", foreground="#666").pack(side="left")
        tf = ttk.Frame(f)
        tf.pack(fill="both", expand=True)
        self.raw = tk.Text(tf, height=12, wrap="none", font=("TkFixedFont", 9), padx=4)
        xs = ttk.Scrollbar(tf, orient="horizontal", command=self.raw.xview)
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.raw.yview)
        self.raw.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        self.raw.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        tf.rowconfigure(0, weight=1)
        tf.columnconfigure(0, weight=1)
        self.raw.tag_configure("num", foreground="#9ca3af")
        for st, (_, color) in STATUS_COLORS.items():
            self.raw.tag_configure(st, foreground=color)
        self.raw.tag_configure(dataio.HEADER, font=("TkFixedFont", 9, "bold"))
        self.raw.tag_configure(dataio.SKIPPED, overstrike=True)

    def _build_plot(self, parent):
        f = ttk.Frame(parent)
        parent.add(f, weight=2)
        self.pfig = Figure(figsize=(3.8, 2.6), dpi=80)
        self.pcanvas = FigureCanvasTkAgg(self.pfig, master=f)
        self.pcanvas.get_tk_widget().pack(fill="both", expand=True)

    # ------------------------------------------------------------ format
    def current_fmt(self):
        fmt = dict(self.fmt)
        for key, (var, choices) in self._labels.items():
            for value, label in choices:
                if label == var.get():
                    fmt[key] = value
        fmt["other"] = self.v["other"].get()[:1]
        fmt["comments"] = self.v["comments"].get()
        for key, default in (("skip", 0), ("header_line", 1)):
            try:
                fmt[key] = max(0, int(self.v[key].get()))
            except ValueError:
                fmt[key] = default
        return fmt

    def _auto(self):
        for key, (var, choices) in self._labels.items():
            var.set(dict(choices)[dataio.DEFAULT_FORMAT[key]])
        self.v["skip"].set("0")
        self.v["comments"].set(dataio.DEFAULT_FORMAT["comments"])

    def _changed(self):
        if self._job is not None:
            self.after_cancel(self._job)
        self._job = self.after(150, self._update)

    # ------------------------------------------------------------ files
    def _refresh_files(self):
        sel = self.files.selection()
        self.files.delete(*self.files.get_children())
        for i, s in enumerate(self.sources):
            self.files.insert("", "end", iid=str(i), values=(
                "✓" if s.show else "", s.name, self._state(s)))
        if sel and sel[0] in self.files.get_children():
            self.files.selection_set(sel)
        self.load_btn.configure(text=f"Load {len(self.sources)} file(s)"
                                if len(self.sources) != 1 else "Load")

    def _state(self, s):
        if s.table is None and s.error is None:
            return "..."
        if s.error:
            return "error: " + s.error
        bad = self._column_problem(s.table)
        if bad:
            return bad
        return f"OK  {s.table.nrows} rows x {s.table.ncols} columns"

    def _files_click(self, event):
        if self.files.identify_column(event.x) == "#1":
            iid = self.files.identify_row(event.y)
            if iid:
                s = self.sources[int(iid)]
                s.show = not s.show
                self.files.set(iid, "show", "✓" if s.show else "")
                return "break"
        return None

    def _tick_all(self, value):
        for s in self.sources:
            s.show = value
        self._refresh_files()

    def _remove_file(self):
        if len(self.sources) <= 1:
            return
        del self.sources[self.current]
        self.current = min(self.current, len(self.sources) - 1)
        self._refresh_files()
        self.select_file(self.current)

    def _file_selected(self, _event=None):
        sel = self.files.selection()
        if sel and int(sel[0]) != self.current:
            self.current = int(sel[0])
            self._update()

    def select_file(self, i):
        self.current = i
        self.files.selection_set(str(i))
        self._update()

    # ------------------------------------------------------------ columns
    def _set_columns(self, names):
        if names == self.names:
            return
        old_x, old_y, old_e = self._xcol(), self._ycols(), self._ecol()
        first = not self.names
        self.names = names
        labels = [f"{i + 1}: {n}" for i, n in enumerate(names)]
        self.xcb.configure(values=["row number"] + labels)
        self.ycb.configure(values=labels)
        self.ecb.configure(values=["none"] + labels)
        n = len(names)
        if first and self.cols is not None and max([self.cols[0]] + self.cols[1] + [self.cols[2]]) < n:
            x, ys, e = self.cols
        elif first:
            x, ys, e = (0, [1], -1) if n >= 2 else (-1, [0], -1)
            if n >= 3 and any(k in names[2].lower() for k in ("err", "sig", "std", "unc", "dev")):
                e = 2
        else:
            x = old_x if old_x < n else (0 if n >= 2 else -1)
            ys = [y for y in old_y if y < n] or ([1] if n >= 2 else [0])
            e = old_e if old_e < n else -1
        self.xvar.set("row number" if x < 0 else labels[x])
        self.yvar.set(labels[ys[0]])
        self.evar.set("none" if e < 0 else labels[e])

    def _xcol(self):
        v = self.xvar.get()
        return -1 if v in ("", "row number") else int(v.split(":")[0]) - 1

    def _ecol(self):
        v = self.evar.get()
        return -1 if v in ("", "none") else int(v.split(":")[0]) - 1

    def _ycols(self):
        v = self.yvar.get()
        return [] if not v else [int(v.split(":")[0]) - 1]

    def _column_problem(self, table):
        if not self._ycols():
            return "choose the Y column"
        need = max([self._xcol(), self._ecol()] + self._ycols())
        if need >= table.ncols:
            return f"error: only {table.ncols} columns"
        return None

    def _columns_changed(self):
        if self.names:
            self._draw_preview()
            self._refresh_files()

    # ------------------------------------------------------------ preview
    def _update(self):
        self._job = None
        if not self.sources:
            return
        fmt = self.current_fmt()
        src = self.sources[self.current]
        try:
            table = src.parse(fmt)
        except OSError as exc:
            src.error, table = str(exc), None
        self._show_raw(src)
        if table is not None:
            self._set_columns(table.names)
        self._draw_preview()
        self._refresh_files()
        self._check_others()

    def _show_raw(self, src):
        self.raw.configure(state="normal")
        self.raw.delete("1.0", "end")
        try:
            lines = src.text().splitlines()
        except (OSError, ValueError) as exc:
            lines = [f"cannot read the file: {exc}"]
        total = len(lines)
        status = src.table.status if src.table is not None else [None] * total
        for i, ln in enumerate(lines[:PREVIEW_LINES]):
            self.raw.insert("end", f"{i + 1:5d} │ ", "num")
            self.raw.insert("end", ln.replace("\t", " ⇥ ") + "\n", status[i] or "")
        if total > PREVIEW_LINES:
            self.raw.insert("end", f"      ... {total - PREVIEW_LINES} more lines\n", "num")
        self.raw.configure(state="disabled")
        where = src.path or src.name
        self.raw_title.configure(text=f"{os.path.basename(where)}: first lines ({total} in total)")

    def _draw_preview(self):
        src = self.sources[self.current]
        table = src.table
        for c in self.tview["columns"]:
            self.tview.heading(c, text="")
        self.tview.delete(*self.tview.get_children())
        self.pfig.clear()
        if table is None:
            self.info.configure(text=f"✖  {src.error}", foreground="#b91c1c")
            self.tview.configure(columns=())
            self._safe_draw()
            return
        problem = self._column_problem(table)
        if problem:
            self.info.configure(text=f"✖  {table.info}   -   {problem}", foreground="#b91c1c")
        else:
            self.info.configure(text=f"✔  {table.info}", foreground="#15803d")
        cols = list(range(table.ncols))
        self.tview.configure(columns=cols)
        for c in cols:
            self.tview.heading(c, text=f"{c + 1}: {table.names[c]}")
            self.tview.column(c, width=110, anchor="e")
        for row in table.data[:8]:
            self.tview.insert("", "end", values=[f"{v:.6g}" for v in row])
        if not problem:
            ax = self.pfig.add_subplot(111)
            xc = self._xcol()
            x = np.arange(1, table.nrows + 1) if xc < 0 else _finite(table.data[:, xc])
            for yc in self._ycols():
                ax.plot(x, _finite(table.data[:, yc]), lw=0.8, label=table.names[yc])
            if len(self._ycols()) > 1:
                ax.legend(fontsize=7)
            ax.tick_params(labelsize=7)
            ax.set_title(os.path.basename(src.path or src.name), fontsize=8)
            try:
                self.pfig.tight_layout()
            except Exception:
                pass
        self._safe_draw()

    def _safe_draw(self):
        """The preview is only a help: if matplotlib cannot draw it (absurd
        numbers), show an empty frame instead of failing."""
        try:
            self.pcanvas.draw()
        except Exception:
            self.pfig.clear()
            self.pcanvas.draw()

    def _check_others(self):
        """Parse the other files in the background to show their status."""
        if self._check_job is not None:
            self.after_cancel(self._check_job)
        fmt = self.current_fmt()
        pending = [s for s in self.sources if s.table_fmt != fmt]

        def step():
            self._check_job = None
            if not pending or not self.winfo_exists():
                return
            pending.pop(0).parse(fmt)
            self._refresh_files()
            self._check_job = self.after(1, step)

        self._check_job = self.after(1, step)

    # ------------------------------------------------------------ result
    def _ok(self):
        fmt = self.current_fmt()
        out, x, ys, e = [], self._xcol(), self._ycols(), self._ecol()
        if not ys:
            return
        for s in self.sources:
            table = s.parse(fmt)
            if table is None or self._column_problem(table):
                continue
            out.append(dict(source=s, table=table, x=x, y=ys[0], err=e, show=s.show, fmt=fmt))
        if not out:
            self.info.configure(text="✖  nothing can be loaded with these settings",
                                foreground="#b91c1c")
            return
        self.result = out
        self.destroy()
