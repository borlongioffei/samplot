# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Generic property dialogs built from a list of field descriptions.

A dialog is described by pages -> groups -> fields.  Each field has a key
("legend.size" for graph settings, "linewidth" for a dataset style), a label
and a kind.  The dialog only applies the fields the user actually changed,
so one dialog can edit several datasets at once and several dialogs can be
open together without overwriting each other.
"""

import tkinter as tk
from tkinter import messagebox, ttk

import matplotlib.colors as mcolors
from matplotlib import font_manager


class Field:
    """kind: str, float, optfloat, int, bool, choice, color, optcolor, font.
    icons="marker" shows a choice list of markers with a picture of each."""

    def __init__(self, key, label, kind="str", choices=None, hint="", width=None,
                 minv=None, maxv=None, span=1, icons=None):
        self.key, self.label, self.kind = key, label, kind
        self.icons = icons
        self.span = span        # grid columns taken by the input widget (tool tabs)
        self.choices = choices or []
        self.hint, self.width = hint, width
        self.minv, self.maxv = minv, maxv


_FONTS = None


def font_families():
    global _FONTS
    if _FONTS is None:
        try:
            names = set(font_manager.get_font_names())
        except AttributeError:                      # matplotlib < 3.6
            names = {f.name for f in font_manager.fontManager.ttflist}
        _FONTS = ["", "sans-serif", "serif", "monospace"] + sorted(names, key=str.lower)
    return _FONTS


def fmt_number(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    return f"{float(v):.10g}"


class FieldWidget:
    """Label + input widget for one Field, placed in a grid.

    compact=True (tool tabs): no hint, check boxes carry their own text.
    on_commit(fieldwidget) is called when the user confirms a value
    (Return, leaving the field, choosing from a list, ticking a box)."""

    def __init__(self, parent, field, row, col=0, compact=False, on_commit=None):
        self.f = field
        self.on_commit = on_commit
        self._setting = False
        k = field.kind
        pad = (4, 2) if compact else (6, 4)
        if not (compact and k == "bool"):
            ttk.Label(parent, text=field.label).grid(row=row, column=col, sticky="w",
                                                     padx=pad, pady=1 if compact else 2)
        self.var = tk.StringVar()
        entry = None
        if k == "bool":
            self.bvar = tk.BooleanVar()
            w = ttk.Checkbutton(parent, variable=self.bvar,
                                text=field.label if compact else "")
            if on_commit:
                self.bvar.trace_add("write", lambda *a: self._commit())
        elif k == "choice" and field.icons == "marker":
            self.labels = [lab for _, lab in field.choices]
            from .colorpick import marker_icons
            self.icons = marker_icons(parent, [v for v, _ in field.choices])
            w = ttk.Menubutton(parent, textvariable=self.var, compound="left",
                               width=field.width or (14 if compact else 22))
            menu = tk.Menu(w, tearoff=False)
            for v, lab in field.choices:
                menu.add_radiobutton(label=lab, value=lab, variable=self.var,
                                     image=self.icons.get(v, ""), compound="left",
                                     command=self._commit)
            w["menu"] = menu
            self.var.trace_add("write", lambda *a: self._update_icon())
        elif k == "choice":
            self.labels = [lab for _, lab in field.choices]
            w = ttk.Combobox(parent, textvariable=self.var, values=self.labels,
                             state="readonly", width=field.width or (14 if compact else 22))
            if on_commit:
                w.bind("<<ComboboxSelected>>", lambda e: self._commit())
        elif k == "font":
            w = ttk.Combobox(parent, textvariable=self.var, values=font_families(),
                             width=field.width or (16 if compact else 22))
            entry = w
            if on_commit:
                w.bind("<<ComboboxSelected>>", lambda e: self._commit())
        elif k in ("color", "optcolor"):
            w = ttk.Frame(parent)
            entry = ttk.Entry(w, textvariable=self.var, width=field.width or (9 if compact else 14))
            entry.pack(side="left")
            self.swatch = tk.Label(w, width=2 if compact else 3, relief="groove", bd=2,
                                   cursor="hand2")
            self.swatch.pack(side="left", padx=3)
            self.swatch.bind("<Button-1>", self._pick_color)
            self.var.trace_add("write", lambda *a: self._update_swatch())
        else:
            w = ttk.Entry(parent, textvariable=self.var,
                          width=field.width or ((22 if k == "str" else 8) if compact
                                                else (30 if k == "str" else 12)))
            entry = w
        if entry is not None and on_commit:
            for seq in ("<Return>", "<KP_Enter>", "<FocusOut>"):
                entry.bind(seq, lambda e: self._commit(), add="+")
        self.entry = entry
        span = 2 if (compact and k == "bool") else (field.span if compact else 1)
        w.grid(row=row, column=col + (0 if span == 2 else 1), columnspan=span, sticky="w",
               padx=2, pady=1 if compact else 2)
        self.widget = w
        if field.hint and not compact:
            ttk.Label(parent, text=field.hint, foreground="#777").grid(
                row=row, column=col + 2, sticky="w", padx=4)

    def _commit(self):
        if self.on_commit is not None and not self._setting:
            self.on_commit(self)

    def has_focus(self):
        try:
            foc = self.widget.focus_get()
        except (KeyError, tk.TclError):
            return False
        return foc is not None and (foc == self.widget or foc == self.entry)

    # --- colour helpers
    def _update_swatch(self):
        s = self.var.get().strip()
        try:
            self.swatch.configure(bg=mcolors.to_hex(s) if s else "#f0f0f0",
                                  text="" if s else "\u2013")
        except ValueError:
            self.swatch.configure(bg="#f0f0f0", text="?")

    def _pick_color(self, _event=None):
        from .colorpick import ColorPicker
        ColorPicker(self.swatch, initial=self.var.get(), on_pick=self._color_picked,
                    allow_none=self.f.kind == "optcolor",
                    title=f"Colour - {self.f.label}" if self.f.label else "Colour")

    def _color_picked(self, code):
        try:
            self.var.set(code)
        except tk.TclError:                 # the field was closed meanwhile
            return
        self._commit()

    def _update_icon(self):
        lab = self.var.get()
        v = next((v for v, lb in self.f.choices if lb == lab), None)
        try:
            self.widget.configure(image=self.icons.get(v, "") if v is not None else "")
        except (AttributeError, tk.TclError):
            pass

    # --- value access
    def get_str(self):
        if self.f.kind == "bool":
            return str(bool(self.bvar.get()))
        return self.var.get().strip()

    def set(self, value):
        self._setting = True
        try:
            self._set(value)
        finally:
            self._setting = False

    def _set(self, value):
        k = self.f.kind
        if k == "bool":
            self.bvar.set(bool(value))
        elif k == "choice":
            lab = next((lab for v, lab in self.f.choices if v == value or str(v) == str(value)),
                       str(value))
            self.var.set(lab)
        elif k in ("float", "optfloat", "int"):
            self.var.set(fmt_number(value))
        else:
            self.var.set("" if value is None else str(value))

    def parse(self):
        """Value typed in the widget; ValueError (with a readable message) if invalid."""
        from . import schema
        k, s, label = self.f.kind, self.get_str(), self.f.label
        if k == "bool":
            return bool(self.bvar.get())
        if k == "choice":
            for v, lab in self.f.choices:
                if lab == s:
                    return v
            raise ValueError(f"{label}: choose a value from the list")
        if k in ("float", "optfloat", "int"):
            if s == "" and k == "optfloat":
                return None
            try:
                if k == "int":
                    v = float(s.replace(",", "."))
                    if not v.is_integer():
                        raise ValueError
                    v = int(v)
                else:
                    v = float(s.replace(",", "."))
            except (ValueError, OverflowError):
                kind = "a whole number" if k == "int" else "a number"
                raise ValueError(f"{label}: '{s}' is not {kind}") from None
            return schema.check(self.f, v, self.f.key)
        return schema.check(self.f, s, self.f.key)


class PropertyForm(ttk.Frame):
    """pages: list of (page_title, columns, [(group_title, [Field, ...]), ...])"""

    def __init__(self, master, pages):
        super().__init__(master)
        self.widgets = {}
        self.page_index = {}
        self.page_keys = []
        if len(pages) > 1:
            self.nb = ttk.Notebook(self)
            self.nb.pack(fill="both", expand=True)
        else:
            self.nb = None
        for i, (title, ncols, groups) in enumerate(pages):
            page = ttk.Frame(self.nb if self.nb else self, padding=6)
            if self.nb:
                self.nb.add(page, text=title)
            else:
                page.pack(fill="both", expand=True)
            self.page_index[title] = i
            self.page_keys.append([f.key for _, fields in groups for f in fields])
            for g, (gtitle, fields) in enumerate(groups):
                lf = ttk.LabelFrame(page, text=gtitle, padding=4)
                lf.grid(row=g // ncols, column=g % ncols, sticky="nsew", padx=4, pady=4)
                for r, f in enumerate(fields):
                    self.widgets[f.key] = FieldWidget(lf, f, r)

    def current_keys(self):
        if self.nb is None:
            return self.page_keys[0]
        return self.page_keys[self.nb.index(self.nb.select())]

    def show_page(self, title):
        if self.nb is not None and title in self.page_index:
            self.nb.select(self.page_index[title])


class PropertyDialog(tk.Toplevel):
    """Non-modal dialog with Defaults / Apply / OK / Close buttons.

    getter(key) -> current value; applier(dict key->value) -> bool.
    If only_changed is False every field is passed to the applier (used by
    "action" dialogs such as Waterfall)."""

    def __init__(self, app, title, pages, getter, applier, header=None,
                 defaults=None, only_changed=True, extra_buttons=(), ok_text="OK",
                 apply_text="Apply"):
        super().__init__(app.root)
        self.app = app
        self.title(title)
        self.transient(app.root)
        self.getter, self.applier = getter, applier
        self.defaults, self.only_changed = defaults, only_changed
        if header:
            self.header = ttk.Label(self, text=header, padding=(8, 6), wraplength=640,
                                    justify="left")
            self.header.pack(fill="x")
        self.form = PropertyForm(self, pages)
        self.form.pack(fill="both", expand=True, padx=4, pady=4)
        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        if defaults is not None:
            ttk.Button(bar, text="Defaults", command=self.load_defaults).pack(side="left")
        for text, cmd in extra_buttons:
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=4)
        ttk.Button(bar, text="Close", command=self.close).pack(side="right")
        ttk.Button(bar, text=ok_text, command=self.ok).pack(side="right", padx=4)
        ttk.Button(bar, text=apply_text, command=self.apply).pack(side="right")
        self.bind("<Return>", lambda e: self.apply())
        self.bind("<KP_Enter>", lambda e: self.apply())
        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.initial = {}
        self.reload()
        app.register_dialog(self)

    def reload(self):
        for key, w in self.form.widgets.items():
            w.set(self.getter(key))
            self.initial[key] = w.get_str()

    def sync(self):
        """Refresh untouched fields from the model (after undo, drag, ...)."""
        for key, w in self.form.widgets.items():
            if w.get_str() == self.initial[key]:
                w.set(self.getter(key))
                self.initial[key] = w.get_str()

    def load_defaults(self):
        """Put default values in the fields of the visible page (not applied yet)."""
        for key in self.form.current_keys():
            self.form.widgets[key].set(self.defaults(key))

    def collect(self):
        out = {}
        for key, w in self.form.widgets.items():
            if not self.only_changed or w.get_str() != self.initial[key]:
                out[key] = w.parse()
        return out

    def apply(self):
        try:
            changes = self.collect()
        except ValueError as e:
            messagebox.showerror("Invalid value", str(e), parent=self)
            return False
        if not changes and self.only_changed:
            return True
        if self.applier(changes):
            if self.only_changed:
                for key in changes:
                    w = self.form.widgets[key]
                    w.set(self.getter(key))
                    self.initial[key] = w.get_str()
            return True
        return False

    def ok(self):
        if self.apply():
            self.close()

    def close(self):
        self.app.unregister_dialog(self)
        self.destroy()
