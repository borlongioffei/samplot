# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Window that shows what a CurveMole analysis contains, before importing it:
every curve with its fit functions nested under it.  For each item you
choose whether it is imported and whether it is drawn."""

import os
import tkinter as tk
from tkinter import ttk

import numpy as np

from . import curvemole as CM

ON, OFF, DRAWN = "\u2611", "\u2610", "\u2713"


class CurveMoleDialog(tk.Toplevel):
    """on_import(bundle, selection, options) is called by the Import button;
    selection = {curve_id: {item key: drawn}}."""

    def __init__(self, app, bundle, on_import):
        super().__init__(app.root)
        self.app, self.bundle, self.on_import = app, bundle, on_import
        self.title(f"Import from CurveMole - {bundle.project}")
        self.transient(app.root)
        h = min(700, self.winfo_screenheight() - 80)
        self.geometry(f"980x{h}")
        self.minsize(720, 420)
        self.state_ = {}              # iid -> [imported, drawn]
        self.info = {}                # iid -> details text

        b = bundle
        head = ttk.Frame(self, padding=(8, 8, 8, 2))
        head.pack(fill="x")
        when = b.exported_at[:19].replace("T", " ")
        home = os.path.expanduser("~")
        where = b.origin
        if where.startswith(home + os.sep):
            where = "~" + where[len(home):]
        ttk.Label(head, text=b.project, font=("TkDefaultFont", 12, "bold")).pack(anchor="w")
        ttk.Label(head, foreground="#555", text=(
            f"CurveMole {b.app_version}  \u00b7  exported {when}  \u00b7  {len(b.curves)} curve(s)"
            f"\n{where}")).pack(anchor="w")
        if b.warnings:
            ttk.Label(head, foreground="#a05000", wraplength=940, justify="left",
                      text="\u26a0 " + "\n\u26a0 ".join(b.warnings)).pack(anchor="w", pady=(4, 0))
        ttk.Label(head, wraplength=940, justify="left", text=(
            "Each curve is imported as a dataset with its fit functions nested under it. "
            "Click \u2611 to import an item or not, \u2713 to draw it or not (hidden items "
            "stay in the project and can be shown later).")).pack(anchor="w", pady=(6, 0))

        # ---- buttons at the bottom first, so that they always stay visible
        bar = ttk.Frame(self, padding=8)
        bar.pack(side="bottom", fill="x")
        self.import_btn = ttk.Button(bar, text="Import", command=self.do_import)
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right")
        self.import_btn.pack(side="right", padx=4)
        for text, preset in (("Everything", "all"), ("Data and fits", "fits"),
                             ("Data only", "data"), ("Nothing", "none")):
            ttk.Button(bar, text=text, command=lambda p=preset: self.preset(p)).pack(
                side="left", padx=1)

        opts = ttk.LabelFrame(self, text="Options", padding=6)
        opts.pack(side="bottom", fill="x", padx=8)
        self.opt = {k: tk.BooleanVar(value=v) for k, v in CM.DEFAULT_OPTIONS.items()}
        if not b.has_grid:
            self.opt["dense"].set(False)
        labels = app.project.settings["xlabel"]["text"], app.project.settings["ylabel"]["text"]
        self.opt["labels"].set(not app.project.datasets or labels in (("x", "y"), ("", "")))
        for key, text in (("dense", "Smooth model curves (CurveMole's dense model grid)"),
                          ("colours", "Colours of the curves as in CurveMole"),
                          ("labels", "Axis labels from CurveMole"),
                          ("hide_masked", "Points excluded from the fit: hidden in the data, "
                                          "drawn apart as \u00d7")):
            cb = ttk.Checkbutton(opts, text=text, variable=self.opt[key])
            cb.pack(anchor="w")
            if key == "dense" and not b.has_grid:
                cb.state(["disabled"])

        body = ttk.PanedWindow(self, orient="vertical")
        body.pack(fill="both", expand=True, padx=8, pady=4)
        tf = ttk.Frame(body)
        body.add(tf, weight=4)
        self.tree = ttk.Treeview(tf, columns=("imp", "draw", "what"), show="tree headings",
                                 selectmode="browse")
        self.tree.heading("#0", text="Curve / function", anchor="w")
        self.tree.heading("imp", text="Import")
        self.tree.heading("draw", text="Drawn")
        self.tree.heading("what", text="Details", anchor="w")
        self.tree.column("#0", width=300, stretch=False)
        self.tree.column("imp", width=60, anchor="center", stretch=False)
        self.tree.column("draw", width=60, anchor="center", stretch=False)
        self.tree.column("what", width=520, stretch=True)
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.details = tk.Text(body, height=5, wrap="word", relief="flat",
                               background=self.cget("background"))
        body.add(self.details, weight=1)

        for c in b.curves:
            iid = f"{c.id}|data"
            self.tree.insert("", "end", iid=iid, text=c.name, open=True)
            self.state_[iid] = [True, c.visible]
            self.info[iid] = self._curve_info(c)
            self._show(iid, c.summary())
            for key, role, comp, label, drawn in CM.items(c):
                if key == "data":
                    continue
                kid = f"{c.id}|{key}"
                self.tree.insert(iid, "end", iid=kid, text=self._item_label(role, comp, label))
                self.state_[kid] = [True, drawn]
                what, info = self._item_info(c, role, comp)
                self.info[kid] = info
                self._show(kid, what)
        self.tree.bind("<Button-1>", self._click)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._select())
        self.tree.bind("<space>", lambda e: (self._toggle(self.tree.focus(), 0), "break")[1])
        self.bind("<Escape>", lambda e: self.destroy())
        first = self.tree.get_children()
        if first:
            self.tree.selection_set(first[0])
        self._count()
        self.grab_set()

    # ---- texts
    @staticmethod
    def _item_label(role, comp, label):
        if role != "component":
            return label
        name = comp.name
        if comp.function and comp.function.lower() != name.lower():
            name += f"  ({comp.function})"
        if comp.is_background:
            name += "  \u00b7 background"
        if comp.operand:
            name += f"  \u00b7 {comp.composition} operand"
        return name

    @staticmethod
    def _curve_info(c):
        lines = [f"{c.name}" + (f"   (series: {c.series})" if c.series else ""),
                 c.summary(),
                 f"X: {CM.axis_label(c.x_label, c.x_unit)}    Y: {CM.axis_label(c.y_label, c.y_unit)}"]
        if c.source:
            lines.append(f"Imported in CurveMole from: {c.source}")
        if c.stats:
            lines.append(", ".join(f"{k} = {c.stats[k]:.6g}" for k in
                                   ("R_squared", "reduced_chi_square", "RMSE", "AIC", "BIC")
                                   if k in c.stats))
        return "\n".join(lines)

    def _item_info(self, c, role, comp):
        if role == "component":
            lines = [f"{comp.name}: {comp.function or comp.function_id}, "
                     f"{comp.composition}" + (", background" if comp.is_background else "")]
            for p in comp.params:
                txt = p.get("text") or (f"{p['value']:.6g}" if p.get("value") is not None else "?")
                ci = ""
                if p.get("low") is not None and p.get("high") is not None:
                    ci = f"   (interval {p['low']:.6g} \u2026 {p['high']:.6g})"
                lines.append(f"   {p['name']} = {txt}{' ' + p['unit'] if p.get('unit') else ''}"
                             f"{'  fixed' if p.get('fixed') else ''}{ci}")
            for d in comp.derived:
                if d["value"] is not None and not any(p["name"] == d["quantity"]
                                                      for p in comp.params):
                    se = f" \u00b1 {d['se']:.3g}" if d.get("se") is not None else ""
                    lines.append(f"   {d['quantity']} = {d['value']:.6g}{se}  (derived)")
            if comp.operand:
                lines.append("A multiply / divide / convolve operand: its values are not on "
                             "the scale of the data, so it is not drawn by default.")
            return comp.parameters_text(), "\n".join(lines)
        if role == "fit":
            st = c.stats
            bits = [f"{k} = {st[k]:.4g}" for k in ("R_squared", "reduced_chi_square")
                    if k in st]
            where = "dense grid" if c.grid is not None else "data points"
            return ", ".join([c.model_expression] + bits), (
                f"{c.model_label()}: the total model {c.model_expression}, on the {where}.")
        if role == "band":
            return "model \u00b1 half width", (
                "Confidence band of the model (from CurveMole's recorded covariance), drawn as a "
                "filled band around the fit.")
        if role == "background":
            return "sum of the background functions", "Sum of the background-flagged functions."
        if role == "masked":
            n = int(np.count_nonzero(c.masked))
            return f"{n} point(s)", (f"{n} point(s) excluded from the fit in CurveMole (masks, "
                                     "fit ranges): drawn as grey \u00d7.")
        if role == "residual":
            return "data - fit", ("Residuals (data - fit) of the points used in the fit. Not "
                                  "drawn by default: show them and give them a Y offset to put "
                                  "them under the curve.")
        return "", ""

    # ---- state
    def _show(self, iid, what=None):
        imp, drawn = self.state_[iid]
        vals = [ON if imp else OFF, DRAWN if (imp and drawn) else ""]
        if what is None:
            what = self.tree.set(iid, "what")
        self.tree.item(iid, values=vals + [what])
        self.tree.item(iid, tags=() if imp else ("off",))
        self.tree.tag_configure("off", foreground="#999")

    def _toggle(self, iid, which):
        if not iid:
            return
        st = self.state_[iid]
        st[which] = not st[which]
        parent = self.tree.parent(iid)
        if which == 0:
            if not parent:                          # a curve: all its items follow
                for kid in self.tree.get_children(iid):
                    self.state_[kid][0] = st[0]
                    self._show(kid)
            elif st[0] and not self.state_[parent][0]:
                self.state_[parent][0] = True       # nested items need their curve
                self._show(parent)
        elif st[1] and not st[0]:
            st[0] = True
        self._show(iid)
        self._count()

    def _click(self, event):
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if iid and col in ("#1", "#2"):
            self._toggle(iid, 0 if col == "#1" else 1)
            self.tree.selection_set(iid)
            return "break"
        return None

    def _select(self):
        sel = self.tree.selection()
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        if sel:
            self.details.insert("1.0", self.info.get(sel[0], ""))
        self.details.configure(state="disabled")

    def preset(self, which):
        for iid, st in self.state_.items():
            key = iid.split("|", 1)[1]
            role = key.split(":")[0]
            if which == "all":
                st[0] = True
            elif which == "none":
                st[0] = False
            elif which == "data":
                st[0] = role == "data"
            else:
                st[0] = role in ("data", "fit", "component", "background", "masked")
            self._show(iid)
        self._count()

    def _count(self):
        n = sum(1 for st in self.state_.values() if st[0])
        self.import_btn.configure(text=f"Import {n} dataset(s)" if n else "Import",
                                  state="normal" if n else "disabled")

    def selection(self):
        out = {}
        for iid, (imp, drawn) in self.state_.items():
            cid, key = iid.split("|", 1)
            if imp:
                out.setdefault(cid, {})[key] = bool(drawn)
        return {cid: v for cid, v in out.items() if "data" in v}

    def do_import(self):
        sel = self.selection()
        if not sel:
            return
        opts = {k: v.get() for k, v in self.opt.items()}
        self.grab_release()
        self.destroy()
        self.on_import(self.bundle, sel, opts)
