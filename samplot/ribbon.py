# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Tool panel at the side of the graph.

A grid of tab buttons chooses which set of tools is shown below it; the
tools scroll if they do not fit.  The graph never moves when the tab changes.

Each tab is a column of groups; each group is a small grid of items:

* a forms.Field  -> label + input, applied as soon as it is confirmed
* Btn(text, command)
* Info(variable) -> a label showing a StringVar
* Custom(factory) -> any widget built by factory(parent)

Values are read and written through the owner (the App): owner.tab_get(key)
and owner.tab_commit(fieldwidget).
"""

import tkinter as tk
from tkinter import ttk

from .forms import Field, FieldWidget


class Btn:
    def __init__(self, text, command, width=None):
        self.text, self.command, self.width = text, command, width


class Info:
    """A note: fixed text (str) or a tk.StringVar that the program updates."""

    def __init__(self, var, width=None, span=4, color="#555555", wrap=None):
        self.var, self.width, self.span, self.color, self.wrap = var, width, span, color, wrap


class Custom:
    def __init__(self, factory, span=2):
        self.factory, self.span = factory, span


class ToolTab(ttk.Frame):
    def __init__(self, master, owner, groups):
        super().__init__(master, padding=(2, 2))
        self.owner = owner
        self.fields = {}
        for title, rows in groups:
            g = ttk.LabelFrame(self, text=title, padding=(4, 2))
            g.pack(side="top", fill="x", padx=2, pady=(0, 4))
            for r, items in enumerate(rows):
                col = 0
                for item in items:
                    col += self._place(g, item, r, col)

    def _place(self, parent, item, row, col):
        if isinstance(item, Field):
            fw = FieldWidget(parent, item, row, col, compact=True, on_commit=self.owner.tab_commit)
            fw.last = None
            self.fields[item.key] = fw
            return 2 if item.kind == "bool" else 1 + item.span
        if isinstance(item, Btn):
            b = ttk.Button(parent, text=item.text, width=item.width, style="Tool.TButton",
                           command=lambda c=item.command: (self.flush(), c()))
            b.grid(row=row, column=col, columnspan=2, sticky="ew", padx=2, pady=1)
            return 2
        if isinstance(item, Info):
            text = dict(text=item.var) if isinstance(item.var, str) else dict(textvariable=item.var)
            lab = ttk.Label(parent, foreground=item.color, width=item.width, justify="left",
                            wraplength=item.wrap or 0, **text)
            lab.samplot_var = item.var      # a StringVar nobody else keeps would be emptied
            lab.grid(row=row, column=col, columnspan=item.span, sticky="w", padx=4)
            return item.span
        if isinstance(item, Custom):
            w = item.factory(parent)
            w.grid(row=row, column=col, columnspan=item.span, sticky="w", padx=2, pady=1)
            return item.span
        raise TypeError(item)

    def sync(self, keys=None):
        """Show the current values (fields being edited are left alone)."""
        for key, fw in self.fields.items():
            if keys is not None and not any(key.startswith(k) for k in keys):
                continue
            if fw.has_focus() and fw.last is not None and fw.get_str() != fw.last:
                continue
            fw.set(self.owner.tab_get(key))
            fw.last = fw.get_str()

    def flush(self):
        """Apply fields typed in but not yet confirmed (before a button acts)."""
        for fw in list(self.fields.values()):
            if fw.last is not None and fw.get_str() != fw.last:
                self.owner.tab_commit(fw)


class ScrollFrame(ttk.Frame):
    """A frame whose content (self.inner) scrolls vertically."""

    def __init__(self, master):
        super().__init__(master)
        bg = ttk.Style(self).lookup("TFrame", "background") or "#dcdad5"
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=bg)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self._update())
        self.canvas.bind("<Configure>", lambda e: self._update())
        top = self.winfo_toplevel()
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            top.bind(seq, self._wheel, add="+")

    def _update(self):
        self.canvas.itemconfigure(self._win, width=self.canvas.winfo_width())
        self.canvas.configure(scrollregion=(0, 0, self.inner.winfo_reqwidth(),
                                            self.inner.winfo_reqheight()))

    def _wheel(self, event):
        w = self.winfo_containing(event.x_root, event.y_root)
        while w is not None and w is not self:
            w = w.master
        if w is None or self.inner.winfo_reqheight() <= self.canvas.winfo_height():
            return
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-2, "units")
        else:
            self.canvas.yview_scroll(2, "units")

    def to_top(self):
        self.canvas.yview_moveto(0)


class ToolTabs(ttk.Frame):
    """Grid of tab buttons + the tools of the chosen tab.  Emits the virtual
    event <<NotebookTabChanged>> when the tab changes."""

    def __init__(self, master, owner, columns=3):
        super().__init__(master)
        st = ttk.Style(master)
        st.configure("Tool.TButton", padding=(6, 0))
        st.configure("Tab.Toolbutton", padding=(2, 3), anchor="center", relief="raised",
                     borderwidth=1, background="#e8e6e1")
        st.map("Tab.Toolbutton", background=[("selected", "#3b6ea5"), ("active", "#c9d6e6")],
               foreground=[("selected", "white")], relief=[("selected", "sunken")])
        self.owner = owner
        self.columns = columns
        self.tabs_by_name = {}
        self.var = tk.StringVar()
        self.selector = ttk.Frame(self)
        self.selector.pack(side="top", fill="x", pady=(0, 4))
        for c in range(columns):
            self.selector.columnconfigure(c, weight=1, uniform="tab")
        ttk.Separator(self, orient="horizontal").pack(side="top", fill="x")
        self.scroll = ScrollFrame(self)
        self.scroll.pack(side="top", fill="both", expand=True)
        self._current = None

    def add_tab(self, title, groups):
        tab = ToolTab(self.scroll.inner, self.owner, groups)
        n = len(self.tabs_by_name)
        rb = ttk.Radiobutton(self.selector, text=title, value=title, variable=self.var,
                             style="Tab.Toolbutton", command=lambda t=title: self.select(t))
        rb.grid(row=n // self.columns, column=n % self.columns, sticky="ew", padx=1, pady=1)
        self.tabs_by_name[title] = tab
        if self._current is None:
            self.select(title)
        return tab

    def select(self, which):
        name = which if isinstance(which, str) else \
            next(k for k, v in self.tabs_by_name.items() if v is which)
        if name == self._current:
            return
        if self._current is not None:
            self.tabs_by_name[self._current].pack_forget()
        self._current = name
        self.var.set(name)
        self.tabs_by_name[name].pack(side="top", fill="x")
        self.scroll.to_top()
        self.event_generate("<<NotebookTabChanged>>")

    def current(self):
        return self._current

    def sync(self, keys=None):
        for tab in self.tabs_by_name.values():
            tab.sync(keys)

    def flush(self):
        for tab in self.tabs_by_name.values():
            tab.flush()


def radio_row(parent, var, choices):
    f = ttk.Frame(parent)
    for value, text in choices:
        ttk.Radiobutton(f, text=text, value=value, variable=var).pack(side="left", padx=2)
    return f


def toggle(parent, var, text):
    return ttk.Checkbutton(parent, text=text, variable=var)


def combo(parent, var, values, width=8):
    return ttk.Combobox(parent, textvariable=var, values=values, width=width, state="readonly")


__all__ = ["Btn", "Info", "Custom", "ToolTab", "ToolTabs", "ScrollFrame", "radio_row",
           "toggle", "combo", "tk"]
