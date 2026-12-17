# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Dataset manager: spreadsheet view of a dataset and column formulas.

DataSheet shows the columns of one dataset; double-click a cell to edit it
(Enter moves to the next row, Tab to the next column).  CalcDialog sets the
values of a column from a formula, QtiPlot style: col("A"), or simply A,
is a column; i is the row number (1..n); every numpy function is available.
"""

import ast
import tkinter as tk
from tkinter import ttk

import numpy as np

MAX_ROWS = 20000          # rows shown in the sheet (all rows are always used)

SAFE_BUILTINS = {"abs": abs, "min": min, "max": max, "len": len, "range": range,
                 "float": float, "int": int, "round": round, "sum": sum, "list": list,
                 "zip": zip, "enumerate": enumerate, "True": True, "False": False,
                 "None": None}

COMMON_FUNCS = ["sin", "cos", "tan", "arcsin", "arccos", "arctan", "arctan2", "sinh", "cosh",
                "tanh", "exp", "log", "log10", "log2", "sqrt", "abs", "power", "deg2rad",
                "rad2deg", "round", "floor", "ceil", "clip", "where", "mean", "std", "min",
                "max", "sum", "cumsum", "diff", "gradient", "convolve", "interp", "roll",
                "flip", "sort", "nan_to_num", "isnan", "nanmax", "nanmin", "nanmean",
                "polyfit", "polyval", "trapezoid" if hasattr(np, "trapezoid") else "trapz",
                "linspace", "full", "ones", "zeros"]


def _fmt(v):
    return "" if np.isnan(v) else f"{v:.10g}"


def namespace(ds):
    ns = {k: getattr(np, k) for k in dir(np) if not k.startswith("_")}
    ns["np"] = np
    cols = {}
    for k, name in enumerate(ds.names):
        arr = np.array(ds.columns[k], dtype=float)
        ns[name] = arr
        cols[name] = arr
        if ds.titles[k]:
            cols.setdefault(ds.titles[k], arr)

    def col(key):
        if isinstance(key, int):
            return np.array(ds.columns[key], dtype=float)
        if key in cols:
            return cols[key].copy()
        raise NameError(f"no column '{key}' (columns: {', '.join(ds.names)})")

    ns["col"] = col
    ns["n"] = ds.nrows
    ns["i"] = np.arange(1, ds.nrows + 1, dtype=float)
    return ns


def evaluate(ds, text):
    """Evaluate a formula (several lines allowed: the last one is the result)
    and return an array with one value per row."""
    text = text.strip()
    if not text:
        raise ValueError("type a formula, e.g.  col(\"B\") * 2")
    tree = ast.parse(text, mode="exec")
    if not tree.body or not isinstance(tree.body[-1], ast.Expr):
        raise ValueError("the last line must be an expression giving the column values")
    ns = namespace(ds)
    glb = {"__builtins__": SAFE_BUILTINS}
    with np.errstate(all="ignore"):
        if len(tree.body) > 1:
            exec(compile(ast.Module(tree.body[:-1], type_ignores=[]), "<formula>", "exec"),
                 glb, ns)
        res = eval(compile(ast.Expression(tree.body[-1].value), "<formula>", "eval"), glb, ns)
    if np.iscomplexobj(res):
        raise ValueError("the result is complex: use real(), imag() or abs()")
    try:
        arr = np.asarray(res, dtype=float)
    except (TypeError, ValueError):
        raise ValueError("the formula does not give numbers") from None
    n = ds.nrows
    if arr.ndim == 0:
        return np.full(n, float(arr))
    if arr.ndim > 1:
        raise ValueError(f"the result is a {'x'.join(map(str, arr.shape))} table, "
                         "not one column")
    if len(arr) == n:
        return arr
    if 0 < len(arr) < n:                    # e.g. diff(): pad with empty cells
        return np.concatenate([arr, np.full(n - len(arr), np.nan)])
    raise ValueError(f"the result has {len(arr)} values but the column has {n} rows")


class DataSheet(ttk.Frame):
    """Spreadsheet view of the dataset given to show()."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.ds_id = None
        self.sig = None
        self.sel_col = 0
        self.editor = None
        head = ttk.Frame(self)
        head.pack(fill="x")
        self.title = ttk.Label(head, text="", font=("TkDefaultFont", 10, "bold"))
        self.title.pack(side="left", padx=4)
        self.note = ttk.Label(head, text="", foreground="#666")
        self.note.pack(side="left", padx=6)
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(f, show="headings", selectmode="extended")
        ys = ttk.Scrollbar(f, orient="vertical", command=self.tree.yview)
        xs = ttk.Scrollbar(f, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        f.rowconfigure(0, weight=1)
        f.columnconfigure(0, weight=1)
        self.tree.tag_configure("deleted", foreground="#b0b0b0")
        self.tree.bind("<Double-1>", self._double)
        self.tree.bind("<F2>", lambda e: self.edit_current())
        self.tree.bind("<Return>", lambda e: self.edit_current())
        ttk.Label(self, text="Double-click a cell to edit (Enter: next row, Tab: next column, "
                             "Esc: cancel).  Click a column title to select the column.  "
                             "Grey rows were deleted on the graph.",
                  foreground="#666", wraplength=420, justify="left").pack(fill="x", padx=4)

    # ------------------------------------------------------------ display
    @staticmethod
    def signature(ds):
        if ds is None:
            return None
        return (ds.id, tuple(id(c) for c in ds.columns), tuple(ds.names), tuple(ds.titles),
                ds.xcol, ds.ycol, ds.ecol, ds.excluded, tuple(sorted(ds.formulas)))

    def show(self, ds, force=False):
        sig = self.signature(ds)
        if sig == self.sig and not force:
            return
        self.cancel_edit()
        self.sig = sig
        self.ds_id = None if ds is None else ds.id
        self.tree.delete(*self.tree.get_children())
        if ds is None:
            self.tree.configure(columns=())
            self.title.configure(text="No dataset selected")
            self.note.configure(text="select one in the list on the left")
            return
        self.sel_col = min(self.sel_col, ds.ncols - 1)
        cols = ["row"] + [f"c{k}" for k in range(ds.ncols)]
        self.tree.configure(columns=cols)
        self.tree.heading("row", text="#")
        self.tree.column("row", width=52, anchor="e", stretch=False)
        for k in range(ds.ncols):
            self.tree.heading(f"c{k}", text=self.heading(ds, k),
                              command=lambda k=k: self.select_column(k))
            self.tree.column(f"c{k}", width=110, anchor="e", stretch=False)
        n = min(ds.nrows, MAX_ROWS)
        data = np.column_stack(ds.columns[:]) if ds.ncols else np.zeros((0, 0))
        excl = set(ds.excluded)
        for r in range(n):
            self.tree.insert("", "end", iid=str(r), tags=("deleted",) if r in excl else (),
                             values=[r + 1] + [_fmt(v) for v in data[r]])
        self.title.configure(text=ds.label or "(no label)")
        more = f"   (showing the first {MAX_ROWS})" if ds.nrows > MAX_ROWS else ""
        self.note.configure(text=f"{ds.nrows} rows x {ds.ncols} columns{more}")

    def heading(self, ds, k):
        role = {ds.xcol: " [X]", ds.ycol: " [Y]"}.get(k, "")
        if k == ds.ecol:
            role = " [err]"
        mark = "▸ " if k == self.sel_col else ""
        f = " ƒ" if ds.names[k] in ds.formulas else ""
        t = f": {ds.titles[k]}" if ds.titles[k] else ""
        return f"{mark}{ds.names[k]}{t}{role}{f}"

    def select_column(self, k):
        ds = self.app.project.get(self.ds_id)
        if ds is None:
            return
        self.sel_col = k
        for j in range(ds.ncols):
            self.tree.heading(f"c{j}", text=self.heading(ds, j))
        self.app.sheet_column_selected(k)

    def set_cell_text(self, row, col, value):
        if self.tree.exists(str(row)):
            self.tree.set(str(row), f"c{col}", _fmt(value))

    def selected_rows(self):
        return [int(i) for i in self.tree.selection()]

    # ------------------------------------------------------------ editing
    def _double(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)        # "#1" is the row number
        k = int(col[1:]) - 2
        if iid and k >= 0:
            self.begin_edit(int(iid), k)

    def edit_current(self):
        sel = self.tree.selection()
        if sel:
            self.begin_edit(int(sel[0]), self.sel_col)
        return "break"

    def begin_edit(self, row, k):
        ds = self.app.project.get(self.ds_id)
        if (ds is None or not (0 <= k < ds.ncols) or not self.tree.exists(str(row))
                or f"c{k}" not in self.tree["columns"]):
            return
        self.cancel_edit()
        self.tree.see(str(row))
        self.update_idletasks()
        bbox = self.tree.bbox(str(row), f"c{k}")
        if not bbox:
            return
        x, y, w, h = bbox
        e = ttk.Entry(self.tree, justify="right")
        e.insert(0, self.tree.set(str(row), f"c{k}"))
        e.select_range(0, "end")
        e.place(x=x, y=y, width=w, height=h)
        e.focus_set()
        self.editor = (e, row, k)
        e.bind("<Return>", lambda ev: self._commit(1, 0))
        e.bind("<KP_Enter>", lambda ev: self._commit(1, 0))
        e.bind("<Tab>", lambda ev: self._commit(0, 1))
        e.bind("<Down>", lambda ev: self._commit(1, 0))
        e.bind("<Up>", lambda ev: self._commit(-1, 0))
        e.bind("<Escape>", lambda ev: self.cancel_edit())
        e.bind("<FocusOut>", lambda ev: self._commit(0, 0, move=False))

    def cancel_edit(self):
        if self.editor is not None:
            e = self.editor[0]
            self.editor = None
            e.destroy()
        return "break"

    def _commit(self, drow, dcol, move=True):
        if self.editor is None:
            return "break"
        e, row, k = self.editor
        text = e.get().strip().replace(",", ".")
        self.editor = None
        e.destroy()
        try:
            value = float(text) if text else float("nan")
            if np.isinf(value):
                raise ValueError
        except (ValueError, OverflowError):
            self.app.set_status(f"'{text}' is not a valid number; the cell was not changed "
                                "(leave it empty for no value).")
            return "break"
        self.app.sheet_set_cell(self.ds_id, k, row, value)
        if move:
            ds = self.app.project.get(self.ds_id)
            if ds is not None:
                r2, k2 = row + drow, k + dcol
                if k2 >= ds.ncols:
                    k2, r2 = 0, r2 + 1
                if 0 <= r2 < min(ds.nrows, MAX_ROWS) and self.tree.exists(str(r2)):
                    self.tree.selection_set(str(r2))
                    self.begin_edit(r2, k2)
        return "break"


class CalcDialog(tk.Toplevel):
    """Set column values from a formula."""

    def __init__(self, app, ds_id, target):
        super().__init__(app.root)
        self.app, self.ds_id = app, ds_id
        self.title("Set column values")
        self.transient(app.root)
        ds = app.project.get(ds_id)
        body = ttk.Frame(self, padding=8)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text="Column").grid(row=0, column=0, sticky="w")
        self.target = tk.StringVar()
        self.tcb = ttk.Combobox(body, textvariable=self.target, state="readonly", width=30)
        self.tcb.grid(row=0, column=1, columnspan=3, sticky="w", pady=2)
        ttk.Label(body, text="Rows from").grid(row=1, column=0, sticky="w")
        self.r0 = tk.StringVar(value="1")
        self.r1 = tk.StringVar(value=str(ds.nrows))
        ttk.Spinbox(body, from_=1, to=10 ** 9, textvariable=self.r0, width=8).grid(
            row=1, column=1, sticky="w", pady=2)
        ttk.Label(body, text="to").grid(row=1, column=2, sticky="e")
        ttk.Spinbox(body, from_=1, to=10 ** 9, textvariable=self.r1, width=8).grid(
            row=1, column=3, sticky="w", pady=2)

        ttk.Label(body, text="Insert function").grid(row=2, column=0, sticky="w")
        self.func = tk.StringVar(value="sin")
        ttk.Combobox(body, textvariable=self.func, values=COMMON_FUNCS, width=14).grid(
            row=2, column=1, sticky="w", pady=2)
        ttk.Button(body, text="Insert", command=self._ins_func).grid(row=2, column=2, sticky="w")
        ttk.Label(body, text="Insert column").grid(row=3, column=0, sticky="w")
        self.colv = tk.StringVar()
        self.ccb = ttk.Combobox(body, textvariable=self.colv, state="readonly", width=14)
        self.ccb.grid(row=3, column=1, sticky="w", pady=2)
        ttk.Button(body, text="Insert", command=self._ins_col).grid(row=3, column=2, sticky="w")

        ttk.Label(body, text="Formula").grid(row=4, column=0, sticky="nw", pady=(6, 0))
        self.text = tk.Text(body, width=58, height=6, font=("TkFixedFont", 10), wrap="word")
        self.text.grid(row=4, column=1, columnspan=4, sticky="nsew", pady=(6, 2))
        ttk.Label(body, foreground="#555", justify="left", wraplength=520, text=(
            'col("A") or simply A is column A (also col("title")); i = row number (1..n); '
            "n = number of rows; any numpy function (sin, log, sqrt, gradient, cumsum, "
            "where, convolve, polyval, ... and np.*).  Several lines are allowed: the last one "
            "gives the values, e.g.\n   m = max(B)\n   B / m")).grid(
            row=5, column=1, columnspan=4, sticky="w")
        self.result = ttk.Label(body, text="", wraplength=520, justify="left")
        self.result.grid(row=6, column=0, columnspan=5, sticky="w", pady=(6, 0))
        body.columnconfigure(4, weight=1)
        body.rowconfigure(4, weight=1)

        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="OK", command=self._ok).pack(side="right", padx=4)
        ttk.Button(bar, text="Apply", command=self.apply).pack(side="right")
        ttk.Button(bar, text="Preview", command=self.preview).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        self._fill(ds, target)

    def _fill(self, ds, target):
        labels = [ds.column_label(k) for k in range(ds.ncols)]
        self.tcb.configure(values=labels + ["(new column)"])
        self.target.set(labels[target] if 0 <= target < len(labels) else "(new column)")
        self.ccb.configure(values=ds.names)
        self.colv.set(ds.names[0])
        name = ds.names[target] if 0 <= target < ds.ncols else None
        if name in ds.formulas:
            self.text.insert("1.0", ds.formulas[name])

    def _ins_func(self):
        self.text.insert("insert", self.func.get().strip() + "(")
        self.text.focus_set()

    def _ins_col(self):
        self.text.insert("insert", f'col("{self.colv.get()}")')
        self.text.focus_set()

    def _target_index(self, ds):
        v = self.target.get()
        labels = [ds.column_label(k) for k in range(ds.ncols)]
        return labels.index(v) if v in labels else -1

    def _rows(self, n):
        try:
            r0, r1 = int(self.r0.get()), int(self.r1.get())
        except ValueError:
            raise ValueError("row numbers must be integers") from None
        r0, r1 = max(1, r0), min(n, r1)
        if r0 > r1:
            raise ValueError("empty row range")
        return r0, r1

    def compute(self):
        ds = self.app.project.get(self.ds_id)
        if ds is None:
            raise ValueError("the dataset no longer exists")
        values = evaluate(ds, self.text.get("1.0", "end"))
        return ds, values, self._rows(ds.nrows)

    def preview(self):
        try:
            _, values, (r0, r1) = self.compute()
        except Exception as exc:                    # show any formula error
            self.result.configure(text=f"✖ {type(exc).__name__}: {exc}", foreground="#b91c1c")
            return
        shown = ", ".join(_fmt(v) or "-" for v in values[r0 - 1:min(r1, r0 + 5)])
        self.result.configure(text=f"✔ rows {r0}-{r1}: {shown}"
                                   f"{' ...' if r1 - r0 > 5 else ''}", foreground="#15803d")

    def apply(self):
        try:
            ds, values, (r0, r1) = self.compute()
        except Exception as exc:
            self.result.configure(text=f"✖ {type(exc).__name__}: {exc}", foreground="#b91c1c")
            return False
        formula = self.text.get("1.0", "end").strip()
        k = self.app.sheet_calculate(self.ds_id, self._target_index(ds), values, r0, r1, formula)
        ds = self.app.project.get(self.ds_id)
        if ds is not None and k is not None:
            labels = [ds.column_label(j) for j in range(ds.ncols)]
            self.tcb.configure(values=labels + ["(new column)"])
            self.target.set(labels[k])
            self.ccb.configure(values=ds.names)
            self.result.configure(text=f"✔ column {ds.names[k]} set (rows {r0}-{r1}).",
                                  foreground="#15803d")
        return True

    def _ok(self):
        if self.apply():
            self.destroy()


class TableWindow(tk.Toplevel):
    """Separate window with the table of the selected dataset, so that the
    graph keeps its place and size.  Closing it only hides it."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.shown = False
        self.title("samplot - dataset table")
        self.transient(app.root)
        bar = ttk.Frame(self, padding=(4, 4, 4, 0))
        bar.pack(fill="x")
        ttk.Label(bar, text="Columns", width=8).pack(side="left")
        for text, cmd in (("Add", app.dm_add_column), ("Delete", app.dm_delete_column),
                          ("Calculate...", app.dm_calculate)):
            ttk.Button(bar, text=text, command=cmd, width=0).pack(side="left", padx=1)
        ttk.Button(bar, text="Close", command=self.hide, width=0).pack(side="right")
        bar = ttk.Frame(self, padding=(4, 2, 4, 0))
        bar.pack(fill="x")
        ttk.Label(bar, text="Rows", width=8).pack(side="left")
        for text, cmd in (("Add 1", lambda: app.dm_add_rows(1)),
                          ("Add 10", lambda: app.dm_add_rows(10)),
                          ("Delete selected", app.dm_delete_rows)):
            ttk.Button(bar, text=text, command=cmd, width=0).pack(side="left", padx=1)
        cols = ttk.Frame(self, padding=(4, 4, 4, 4))
        cols.pack(fill="x")
        ttk.Label(cols, text="Drawn", width=8).pack(side="left")
        for label, var, role in (("X", app.dm_x, "x"), ("Y", app.dm_y, "y"),
                                 ("err", app.dm_e, "e")):
            app._dm_combo(cols, label, var, role, width=10).pack(side="left", padx=(0, 4))
        self.sheet = DataSheet(self, app)
        self.sheet.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        self.protocol("WM_DELETE_WINDOW", self.hide)
        self.withdraw()

    def show(self):
        if not self.shown:
            r = self.app.root
            r.update_idletasks()
            w = max(440, self.winfo_reqwidth())
            x = r.winfo_rootx() + r.winfo_width() + 8
            if x + w > r.winfo_screenwidth():
                # no room beside the main window: cover its side panel rather
                # than the graph (the table window has the same column tools)
                x = max(0, r.winfo_rootx())
            self.geometry(f"{w}x{max(400, r.winfo_height() - 80)}+{x}+{max(0, r.winfo_rooty() + 40)}")
            self.deiconify()
            self.shown = True
        self.lift()

    def hide(self):
        self.sheet.cancel_edit()
        self.withdraw()
        self.shown = False
