# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Colour picker (common colours, colour wheel, colour code) and the small
pictures of the matplotlib markers shown in the marker lists."""

import base64
import colorsys
import io
import tkinter as tk
from tkinter import ttk

import matplotlib.colors as mcolors
import numpy as np

# Rows of ready-made colours: (title, [(colour, name), ...])
PALETTES = [
    ("Basic", [("#000000", "black"), ("#404040", "dark grey"), ("#808080", "grey"),
               ("#c0c0c0", "light grey"), ("#ffffff", "white"), ("#e00000", "red"),
               ("#008000", "green"), ("#0000e0", "blue"), ("#ff8c00", "orange"),
               ("#800080", "purple")]),
    ("matplotlib (tab10)", [(c, n) for n, c in zip(
        ("blue", "orange", "green", "red", "purple", "brown", "pink", "grey", "olive", "cyan"),
        ("#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2",
         "#7f7f7f", "#bcbd22", "#17becf"))]),
    ("Colour-blind safe (Okabe-Ito)", [("#000000", "black"), ("#e69f00", "orange"),
                                       ("#56b4e9", "sky blue"), ("#009e73", "bluish green"),
                                       ("#f0e442", "yellow"), ("#0072b2", "blue"),
                                       ("#d55e00", "vermilion"), ("#cc79a7", "reddish purple")]),
]
RECENT = []             # colours chosen in this session, newest first
MAX_RECENT = 10
WHEEL = 180             # diameter of the colour wheel, pixels


def to_hex(color):
    """'#rrggbb' of any matplotlib colour ('red', 'C0', 'tab:blue', '0.5', '#abc'),
    or None if it is not a colour."""
    try:
        return mcolors.to_hex(color.strip() if isinstance(color, str) else color)
    except (ValueError, TypeError, AttributeError):
        return None


def _photo(master, rgba):
    """tk.PhotoImage from an (h, w, 4) float array (Tk reads PNG with alpha)."""
    from matplotlib.image import imsave
    buf = io.BytesIO()
    imsave(buf, np.clip(rgba, 0, 1), format="png")
    return tk.PhotoImage(master=master, data=base64.b64encode(buf.getvalue()))


def remember(color):
    """Put a colour at the top of the recent ones."""
    h = to_hex(color)
    if h is None:
        return
    if h in RECENT:
        RECENT.remove(h)
    RECENT.insert(0, h)
    del RECENT[MAX_RECENT:]


class ColorPicker(tk.Toplevel):
    """Modal colour chooser.  on_pick(code) is called with the chosen colour
    (the code as typed, e.g. 'red' or '#1f77b4'; '' for "automatic")."""

    def __init__(self, master, initial="", on_pick=None, allow_none=False,
                 title="Choose a colour"):
        super().__init__(master)
        self.withdraw()
        self.title(title)
        self.transient(master.winfo_toplevel())
        self.resizable(False, False)
        self.on_pick = on_pick
        self.initial = (initial or "").strip()
        self.code = tk.StringVar(value=self.initial)
        self.value = tk.DoubleVar(value=100.0)
        self._wheel_v = None
        self._busy = False
        body = ttk.Frame(self, padding=8)
        body.pack(fill="both", expand=True)

        # ---- ready-made colours
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nw")
        rows = list(PALETTES)
        if RECENT:
            rows.append(("Recently used", [(c, c) for c in RECENT]))
        for title_, colors in rows:
            ttk.Label(left, text=title_).pack(anchor="w", pady=(4, 1))
            line = ttk.Frame(left)
            line.pack(anchor="w")
            for c, name in colors:
                self._swatch(line, c, name).pack(side="left", padx=1, pady=1)

        # ---- colour wheel and brightness
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="n", padx=(14, 0))
        ttk.Label(right, text="Colour wheel  (click or drag)").grid(row=0, column=0, columnspan=2,
                                                                    sticky="w")
        bg = ttk.Style(self).lookup("TFrame", "background") or "#dcdad5"
        self.wheel = tk.Canvas(right, width=WHEEL, height=WHEEL, highlightthickness=0,
                               background=bg, cursor="crosshair")
        self.wheel.grid(row=1, column=0, pady=2)
        self.wheel_img = None
        self.wheel_item = self.wheel.create_image(0, 0, anchor="nw")
        self.ring = self.wheel.create_oval(0, 0, 0, 0, outline="black", width=2)
        self.ring2 = self.wheel.create_oval(0, 0, 0, 0, outline="white", width=1)
        for seq in ("<Button-1>", "<B1-Motion>"):
            self.wheel.bind(seq, self._wheel_click)
        self.wheel.bind("<Double-Button-1>", lambda e: self.ok())
        sf = ttk.Frame(right)
        sf.grid(row=1, column=1, sticky="ns", padx=(6, 0))
        ttk.Label(sf, text="light").pack()
        self.scale = ttk.Scale(sf, from_=100, to=0, orient="vertical", variable=self.value,
                               command=lambda v: self._value_moved(), length=WHEEL - 40)
        self.scale.pack(fill="y", expand=True)
        ttk.Label(sf, text="dark").pack()

        # ---- code, preview, buttons
        low = ttk.Frame(body)
        low.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(low, text="Colour code").pack(side="left")
        self.entry = ttk.Entry(low, textvariable=self.code, width=16)
        self.entry.pack(side="left", padx=4)
        self.entry.bind("<KeyRelease>", lambda e: self._code_typed())
        self.preview_old = tk.Label(low, width=4, relief="groove", bd=2)
        self.preview_new = tk.Label(low, width=4, relief="groove", bd=2)
        ttk.Label(low, text="before").pack(side="left", padx=(10, 2))
        self.preview_old.pack(side="left")
        ttk.Label(low, text="now").pack(side="left", padx=(8, 2))
        self.preview_new.pack(side="left")
        self.msg = ttk.Label(body, foreground="#a00000",
                             text="Names (red, tab:blue, C0), #rrggbb codes or a grey level "
                                  "(0.5) are all accepted.")
        self.msg.grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.msg.configure(foreground="#555")
        bar = ttk.Frame(body)
        bar.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        if allow_none:
            ttk.Button(bar, text="Automatic (none)", command=self.automatic).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="OK", command=self.ok).pack(side="right", padx=4)
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<KP_Enter>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        h = to_hex(self.initial)
        self.preview_old.configure(bg=h or bg, text="" if h else "auto")
        if h:
            self._from_color(h, set_code=False)
        else:
            self._draw_wheel(1.0)
            self._show_new(None)
        self._place(master)
        self.deiconify()
        self.lift()
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.entry.focus_set()
        self.entry.select_range(0, "end")

    # ---- building blocks
    def _swatch(self, parent, color, name):
        w = tk.Label(parent, width=2, bg=color, relief="raised", bd=1, cursor="hand2")
        w.bind("<Button-1>", lambda e: self._from_color(color))
        w.bind("<Double-Button-1>", lambda e: (self._from_color(color), self.ok()))
        w.bind("<Enter>", lambda e: self.msg.configure(text=f"{name}   {color}", foreground="#555"))
        return w

    def _place(self, master):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        try:
            x, y = master.winfo_rootx(), master.winfo_rooty() + master.winfo_height() + 4
        except tk.TclError:
            x, y = 100, 100
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, min(x, sw - w - 8))
        y = max(0, min(y, sh - h - 40))
        self.geometry(f"+{x}+{y}")

    # ---- the wheel
    def _draw_wheel(self, v):
        if self._wheel_v is not None and abs(self._wheel_v - v) < 0.004:
            return
        self._wheel_v = v
        n = WHEEL
        c = (n - 1) / 2
        yy, xx = np.mgrid[0:n, 0:n]
        dx, dy = xx - c, c - yy
        r = np.hypot(dx, dy) / c
        hue = (np.degrees(np.arctan2(dy, dx)) % 360) / 360
        hsv = np.stack([hue, np.clip(r, 0, 1), np.full_like(r, v)], axis=-1)
        rgb = mcolors.hsv_to_rgb(hsv)
        alpha = np.clip((1.0 - r) * c + 0.5, 0, 1)[..., None]       # smooth edge
        self.wheel_img = _photo(self, np.concatenate([rgb, alpha], axis=-1))
        self.wheel.itemconfigure(self.wheel_item, image=self.wheel_img)

    def _put_ring(self, h, s):
        c = (WHEEL - 1) / 2
        ang = 2 * np.pi * h
        x, y = c + s * c * np.cos(ang), c - s * c * np.sin(ang)
        self.wheel.coords(self.ring, x - 6, y - 6, x + 6, y + 6)
        self.wheel.coords(self.ring2, x - 5, y - 5, x + 5, y + 5)

    def _wheel_click(self, event):
        c = (WHEEL - 1) / 2
        dx, dy = event.x - c, c - event.y
        s = min(1.0, float(np.hypot(dx, dy)) / c)
        h = float(np.degrees(np.arctan2(dy, dx)) % 360) / 360
        v = min(1.0, max(0.0, self.value.get() / 100))
        self._hsv = (h, s, v)
        self._put_ring(h, s)
        self._set_code(mcolors.to_hex(colorsys.hsv_to_rgb(h, s, v)))

    def _value_moved(self):
        if self._busy:
            return
        v = min(1.0, max(0.0, self.value.get() / 100))
        self._draw_wheel(v)
        h, s, _ = getattr(self, "_hsv", (0.0, 0.0, v))
        self._hsv = (h, s, v)
        self._set_code(mcolors.to_hex(colorsys.hsv_to_rgb(h, s, v)))

    # ---- colour from a swatch / the code field
    def _from_color(self, color, set_code=True):
        hx = to_hex(color)
        if hx is None:
            return
        h, s, v = colorsys.rgb_to_hsv(*mcolors.to_rgb(hx))
        self._hsv = (h, s, v)
        self._busy = True
        try:
            self.value.set(round(v * 100, 1))
        finally:
            self._busy = False
        self._draw_wheel(v)
        self._put_ring(h, s)
        if set_code:
            self._set_code(hx)
        else:
            self._show_new(hx)

    def _set_code(self, code):
        self.code.set(code)
        self._show_new(to_hex(code))

    def _code_typed(self):
        code = self.code.get().strip()
        hx = to_hex(code) if code else None
        self._show_new(hx)
        if hx:
            h, s, v = colorsys.rgb_to_hsv(*mcolors.to_rgb(hx))
            self._hsv = (h, s, v)
            self._busy = True
            try:
                self.value.set(round(v * 100, 1))
            finally:
                self._busy = False
            self._draw_wheel(v)
            self._put_ring(h, s)
            self.msg.configure(text=f"{code}  =  {hx}", foreground="#555")
        elif code:
            self.msg.configure(text=f"'{code}' is not a colour: use a name (red, tab:blue, C0), "
                                    "#rrggbb or a grey level (0.5).", foreground="#a00000")

    def _show_new(self, hx):
        if hx:
            self.preview_new.configure(bg=hx, text="")
        else:
            self.preview_new.configure(bg="#f0f0f0",
                                       text="?" if self.code.get().strip() else "auto")

    # ---- closing
    def ok(self):
        code = self.code.get().strip()
        if code and to_hex(code) is None:
            self.msg.configure(text=f"'{code}' is not a colour.", foreground="#a00000")
            self.bell()
            return
        self._finish(code)

    def automatic(self):
        self._finish("")

    def _finish(self, code):
        cb = self.on_pick
        self.destroy()
        if code:
            remember(code)
        if cb is not None:
            cb(code)


# ------------------------------------------------------------------ markers

def marker_icons(master, markers, size=18):
    """{marker: tk.PhotoImage} with a small picture of each matplotlib marker,
    drawn by matplotlib itself (so they look exactly like in the graph)."""
    root = master._root()                      # images belong to one Tk interpreter
    cache = root.__dict__.setdefault("_samplot_marker_icons", {})
    key = (tuple(markers), size)
    if key in cache:
        return cache[key]
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    n, dpi = len(markers), 72
    fig = Figure(figsize=(n * size / dpi, size / dpi), dpi=dpi)
    FigureCanvasAgg(fig)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_axis_off()
    ax.set_xlim(-0.5, n - 0.5)
    ax.set_ylim(-0.5, 0.5)
    for i, m in enumerate(markers):
        if m in ("None", "none", "", " "):
            continue
        ax.plot([i], [0], marker=m, markersize=size * 0.55, color="#2b4f76",
                markeredgecolor="#14283d", markeredgewidth=1.2, linestyle="None")
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba(), dtype=float) / 255.0
    strip = _photo(master, rgba)
    icons = {}
    for i, m in enumerate(markers):
        img = tk.PhotoImage(master=master, width=size, height=size)
        img.tk.call(img, "copy", strip, "-from", i * size, 0, (i + 1) * size, size)
        icons[m] = img
    icons["_strip"] = strip
    cache[key] = icons
    return icons
