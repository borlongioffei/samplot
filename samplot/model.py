# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""In-memory project: graph settings plus the list of datasets.

Offsets, scale factor and plot style are stored separately from the data,
and points deleted on the graph are only hidden, so they can always be
changed or undone.  Data typed in the dataset manager or calculated with
formulas replace whole columns (the formulas are kept with the dataset).
"""

import copy

import numpy as np

from . import defaults as D


def merge_settings(base, update):
    """Copy known keys of *update* (section -> key -> value) into *base*.

    Returns a list of "section.key" names that were not recognised."""
    unknown = []
    for sec, values in update.items():
        if sec not in base or not isinstance(values, dict):
            unknown.append(sec)
            continue
        for key, val in values.items():
            if key in base[sec]:
                base[sec][key] = val
            else:
                unknown.append(f"{sec}.{key}")
    return unknown


def column_name(k):
    """Spreadsheet-style column names: A..Z, AA, AB, ..."""
    name = ""
    k += 1
    while k:
        k, r = divmod(k - 1, 26)
        name = chr(65 + r) + name
    return name


def _ro(arr):
    a = np.array(arr, dtype=float)
    a.setflags(write=False)
    return a


class Dataset:
    """A table of columns (one imported file, or typed / calculated data)
    plus the choice of the X, Y and Y-error columns and the plot style.

    Columns are read-only numpy arrays: an edit replaces the array of that
    column, so undo snapshots can share the old arrays.  xcol = -1 means
    "row number"; ecol = -1 means no error column.  "excluded" lists rows
    deleted with the kill-data tool (they are hidden, not destroyed)."""

    def __init__(self, x=None, y=None, yerr=None, style=None, meta=None, ds_id=0,
                 excluded=(), columns=None, names=None, titles=None,
                 xcol=0, ycol=1, ecol=None, formulas=None, parent=None):
        self.id = ds_id
        # A dataset can be nested under another one (e.g. the fit functions of
        # a CurveMole curve under its data): it then moves and scales with it.
        self.parent = parent or None
        self._pobj = None                # the parent Dataset, set by Project.relink()
        self.style = D.default_style()
        if style:
            self.style.update(style)
        self.meta = dict(D.DEFAULT_META)
        if meta:
            self.meta.update(meta)
        if columns is None:
            columns = [x, y] + ([yerr] if yerr is not None else [])
            if ecol is None:
                ecol = 2 if yerr is not None else -1
        self.formulas = dict(formulas or {})
        self.set_table(columns, names, titles, xcol, ycol, -1 if ecol is None else ecol,
                       excluded)

    # ------------------------------------------------------------ table
    def set_table(self, columns, names=None, titles=None, xcol=0, ycol=1, ecol=-1,
                  excluded=()):
        cols = [np.asarray(c, dtype=float).ravel() for c in columns]
        if not cols:
            raise ValueError("a dataset needs at least one column")
        n = max(len(c) for c in cols)
        cols = [c if len(c) == n else np.concatenate([c, np.full(n - len(c), np.nan)])
                for c in cols]
        self.columns = [_ro(c) for c in cols]
        k = len(self.columns)
        names = list(names or [])
        self.names = []
        for i in range(k):                       # unique, non-empty column names
            nm = str(names[i]).strip() if i < len(names) and names[i] else ""
            if not nm or nm in self.names:
                j = i
                while column_name(j) in self.names or column_name(j) in names[i + 1:]:
                    j += 1
                nm = column_name(j)
            self.names.append(nm)
        titles = list(titles or [])
        self.titles = [str(titles[i]) if i < len(titles) and titles[i] is not None else ""
                       for i in range(k)]
        self.formulas = {nm: f for nm, f in self.formulas.items() if nm in self.names}
        self.xcol = int(xcol) if -1 <= int(xcol) < k else (0 if k > 1 else -1)
        self.ycol = int(ycol) if 0 <= int(ycol) < k else min(1, k - 1)
        self.ecol = int(ecol) if -1 <= int(ecol) < k else -1
        self.excluded = tuple(sorted({int(i) for i in excluded if 0 <= int(i) < n}))

    def set_data(self, x, y, yerr=None, excluded=()):
        self.set_table([x, y] + ([yerr] if yerr is not None else []), None, None,
                       0, 1, 2 if yerr is not None else -1, excluded)

    @property
    def ncols(self):
        return len(self.columns)

    @property
    def nrows(self):
        return len(self.columns[0])

    @property
    def npoints(self):
        return self.nrows

    @property
    def x(self):
        if self.xcol < 0:
            return _ro(np.arange(1, self.nrows + 1))
        return self.columns[self.xcol]

    @property
    def y(self):
        return self.columns[self.ycol]

    @property
    def yerr(self):
        return None if self.ecol < 0 else np.abs(self.columns[self.ecol])

    def column_index(self, key):
        """Index of a column given its name ("A") or its title; -1 if absent."""
        if key in self.names:
            return self.names.index(key)
        if key in self.titles and key:
            return self.titles.index(key)
        return -1

    def column_label(self, i):
        if i < 0:
            return "row number"
        t = self.titles[i]
        return f"{self.names[i]}: {t}" if t else self.names[i]

    # ------------------------------------------------------------ editing
    def set_cell(self, col, row, value):
        a = np.array(self.columns[col])
        a[row] = value
        self.columns[col] = _ro(a)

    def set_column(self, col, values, formula=None):
        self.columns[col] = _ro(np.broadcast_to(np.asarray(values, dtype=float),
                                                (self.nrows,)))
        if formula:
            self.formulas[self.names[col]] = formula
        else:
            self.formulas.pop(self.names[col], None)

    def add_column(self, values=None, title=""):
        used = set(self.names)
        k = 0
        while column_name(k) in used:
            k += 1
        self.columns.append(_ro(np.full(self.nrows, np.nan) if values is None else
                                np.broadcast_to(np.asarray(values, float), (self.nrows,))))
        self.names.append(column_name(k))
        self.titles.append(title)
        return len(self.columns) - 1

    def delete_column(self, col):
        if self.ncols <= 2:
            raise ValueError("a dataset keeps at least two columns")
        name = self.names[col]
        del self.columns[col], self.names[col], self.titles[col]
        self.formulas.pop(name, None)

        def fix(i, allow_none):
            if i == col:
                return -1 if allow_none else 0
            return i - 1 if i > col else i
        self.xcol = fix(self.xcol, True) if self.xcol >= 0 else -1
        self.ycol = fix(self.ycol, False)
        if self.ycol == self.xcol and self.ncols > 1:
            self.ycol = 1 if self.xcol == 0 else 0
        self.ecol = fix(self.ecol, True) if self.ecol >= 0 else -1

    def add_rows(self, k=1):
        self.columns = [_ro(np.concatenate([c, np.full(k, np.nan)])) for c in self.columns]

    def delete_rows(self, rows):
        rows = sorted({int(r) for r in rows if 0 <= int(r) < self.nrows})
        if not rows:
            return
        if len(rows) >= self.nrows:
            raise ValueError("a dataset keeps at least one row")
        self.columns = [_ro(np.delete(c, rows)) for c in self.columns]
        shift = np.searchsorted(rows, self.excluded) if self.excluded else []
        self.excluded = tuple(int(e - s) for e, s in zip(self.excluded, shift)
                              if e not in set(rows))

    # Arrays are immutable, so copies can share them (cheap undo snapshots).
    def clone(self, new_id=None):
        return Dataset(style=copy.deepcopy(self.style), meta=copy.deepcopy(self.meta),
                       ds_id=self.id if new_id is None else new_id, excluded=self.excluded,
                       columns=list(self.columns), names=list(self.names),
                       titles=list(self.titles), xcol=self.xcol, ycol=self.ycol,
                       ecol=self.ecol, formulas=dict(self.formulas), parent=self.parent)

    @property
    def label(self):
        return self.style["label"]

    def kept_index(self):
        """Indices of the points that are not deleted."""
        idx = np.arange(self.nrows)
        if self.excluded:
            idx = np.delete(idx, self.excluded)
        return idx

    def _kept(self, arr):
        return arr if not self.excluded else np.delete(arr, self.excluded)

    def transform(self):
        """(X offset, Y scale, Y offset) from the table to the graph.  A nested
        dataset adds its own offsets to the transformation of its parent."""
        s = self.style
        xo, ys, yo = float(s["x_offset"]), float(s["y_scale"]), float(s["y_offset"])
        p = self._pobj
        if p is not None and p is not self:
            ps = p.style
            pxo, pys, pyo = float(ps["x_offset"]), float(ps["y_scale"]), float(ps["y_offset"])
            return xo + pxo, ys * pys, yo * pys + pyo
        return xo, ys, yo

    def plot_x(self):
        return self._kept(self.x) + self.transform()[0]

    def plot_y(self):
        _, ys, yo = self.transform()
        return self._kept(self.y) * ys + yo

    def plot_yerr(self):
        if self.yerr is None:
            return None
        return self._kept(self.yerr) * abs(self.transform()[1])

    def y_at(self, xraw):
        """Raw y interpolated at raw x (used to place curve tags)."""
        x, y = self._kept(self.x), self._kept(self.y)
        order = np.argsort(x)
        xs, ys = x[order], y[order]
        good = np.isfinite(xs) & np.isfinite(ys)
        if not good.any():
            return 0.0
        return float(np.interp(xraw, xs[good], ys[good]))


class Project:
    def __init__(self, settings=None):
        self.settings = D.default_settings()
        if settings:
            merge_settings(self.settings, settings)
        self.datasets = []
        self._next_id = 1

    # ------------------------------------------------------------ datasets
    def new_id(self):
        i = self._next_id
        self._next_id += 1
        return i

    def add_dataset(self, ds, assign_color=True, relink=True):
        if not ds.id or self.get(ds.id) is not None:
            ds.id = self.new_id()
        else:
            self._next_id = max(self._next_id, ds.id + 1)
        if assign_color and not ds.style.get("color"):
            used = len(self.datasets)
            ds.style["color"] = D.PALETTE[used % len(D.PALETTE)]
        self.datasets.append(ds)
        if relink:
            self.relink()
        return ds

    def get(self, ds_id):
        for ds in self.datasets:
            if ds.id == ds_id:
                return ds
        return None

    def index(self, ds_id):
        for i, ds in enumerate(self.datasets):
            if ds.id == ds_id:
                return i
        return -1

    # ------------------------------------------------------------ groups
    def relink(self):
        """Check the nesting (one level: a dataset and the ones under it) and
        keep each group together in the list: parent first, then its children."""
        by_id = {d.id: d for d in self.datasets}
        for d in self.datasets:
            p = by_id.get(d.parent) if d.parent else None
            if p is not None and p.parent:            # no deeper nesting
                p = by_id.get(p.parent)
            if p is None or p is d:
                d.parent, d._pobj = None, None
            else:
                d.parent, d._pobj = p.id, p
        kids = {}
        for d in self.datasets:
            if d.parent:
                kids.setdefault(d.parent, []).append(d)
        order = []
        for d in self.datasets:
            if not d.parent:
                order.append(d)
                order.extend(kids.get(d.id, []))
        self.datasets = order

    def children(self, ds_id):
        return [d for d in self.datasets if d.parent == ds_id]

    def top(self, ds):
        """The dataset itself, or its parent if it is nested."""
        return self.get(ds.parent) if ds.parent and self.get(ds.parent) else ds

    @staticmethod
    def outermost(datasets):
        """The datasets of the list whose parent is not in the list too: they
        are the ones to move, so that a group moves once, as a whole."""
        ids = {d.id for d in datasets}
        return [d for d in datasets if not d.parent or d.parent not in ids]

    def remove(self, ids):
        ids = set(ids)
        self.datasets = [d for d in self.datasets if d.id not in ids and d.parent not in ids]
        self.relink()

    def move(self, ids, delta):
        """Move the datasets with the given ids up (delta<0) or down (delta>0).
        A group moves as a whole among the groups; a nested dataset moves among
        the other datasets of its group."""
        ids = set(ids)

        def shift(items, key):
            order = list(items)
            rng = range(len(order)) if delta < 0 else range(len(order) - 1, -1, -1)
            for _ in range(abs(delta)):
                for i in rng:
                    j = i + (1 if delta > 0 else -1)
                    if 0 <= j < len(order) and key(order[i]) in ids \
                            and key(order[j]) not in ids:
                        order[i], order[j] = order[j], order[i]
            return order

        tops = [d for d in self.datasets if not d.parent]
        tops = shift(tops, lambda d: d.id)
        out = []
        for t in tops:
            out.append(t)
            kids = [d for d in self.datasets if d.parent == t.id]
            out.extend(shift(kids, lambda d: d.id) if t.id not in ids else kids)
        self.datasets = out
        self.relink()

    def duplicate(self, ids):
        """Copies of the datasets; a group is copied with its nested datasets."""
        new = []
        for ds_id in ids:
            ds = self.get(ds_id)
            if ds is None or (ds.parent and ds.parent in ids):
                continue
            c = ds.clone(new_id=self.new_id())
            c.style["label"] = ds.style["label"] + " (copy)"
            block = [c]
            for k in self.children(ds.id):
                kc = k.clone(new_id=self.new_id())
                kc.parent = c.id
                block.append(kc)
            last = max([self.index(ds_id)] + [self.index(k.id) for k in self.children(ds_id)])
            self.datasets[last + 1:last + 1] = block
            new.append(c.id)
        self.relink()
        return new

    # ------------------------------------------------------------ undo
    def snapshot(self):
        return (copy.deepcopy(self.settings),
                [ds.clone() for ds in self.datasets],
                self._next_id)

    def restore(self, snap):
        settings, datasets, next_id = snap
        self.settings = copy.deepcopy(settings)
        self.datasets = [ds.clone() for ds in datasets]
        self._next_id = next_id
        self.relink()

    # ------------------------------------------------------------ style only
    def style_settings(self):
        return {s: copy.deepcopy(self.settings[s]) for s in D.STYLE_SECTIONS}
