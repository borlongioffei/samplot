# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Validation of every value a user can type or a project file can contain.

The dialogs' field lists say what kind of value each setting takes (number,
choice, colour, ...).  Here they are collected in one schema, with sensible
limits, and used both to reject bad input in the interface and to repair
hand-edited or damaged project files (bad values fall back to the default,
with a warning).
"""

import math

import matplotlib.colors as mcolors

from . import defaults as D

_SCHEMA = None


def limits(key):
    """(min, max) allowed for a numeric setting, by name; None = no limit."""
    name = key.split(".")[-1]
    if key in ("legend.x", "legend.y"):            # custom legend position (axes fraction)
        return -2.0, 3.0
    if name == "waterfall_dx":                     # waterfall labels, pt (inside the frame)
        return 0.0, 1000.0
    if name == "waterfall_dy":
        return -1000.0, 1000.0
    if name in ("markersize",):
        return 0.0, 200.0
    if name == "mark_size":
        return 0.0, 100.0
    if name.endswith("size"):                      # every font size
        return 1.0, 200.0
    if "width" in name and name not in ("width_cm",):
        return 0.0, 50.0
    if name.endswith("length") and name != "handlelength":
        return 0.0, 50.0
    if name in ("pad",) and key.startswith("figure"):
        return 0.0, 20.0
    if name == "pad":
        return -100.0, 200.0
    if name == "margin":
        return 0.0, 1.0
    if name == "zorder":
        return -1000.0, 1000.0
    if name == "markevery":
        return 1, 10 ** 7
    if name == "capsize":
        return 0.0, 50.0
    if name in ("handlelength", "labelspacing", "borderpad", "columnspacing", "markerscale"):
        return 0.0, 20.0
    if name == "pad_inches":
        return 0.0, 5.0
    if name == "kill_dot":
        return 1.0, 30.0
    return None, None


def _schema():
    global _SCHEMA
    if _SCHEMA is None:
        from . import dialogs
        from .forms import Field
        sch = {}
        for _, _, groups in dialogs.graph_pages() + dialogs.export_pages():
            for _, fields in groups:
                for f in fields:
                    sch[f.key] = f
        for _, _, groups in dialogs.dataset_pages():
            for _, fields in groups:
                for f in fields:
                    sch["ds." + f.key] = f
        sch["view.kill_dot"] = Field("view.kill_dot", "Dot size", "float")
        sch["view.kill_dim"] = Field("view.kill_dim", "Fade the other curves", "bool")
        sch["view.drag_mode"] = Field("view.drag_mode", "Drag mode", "choice", D.DRAG_MODES)
        _SCHEMA = sch
    return _SCHEMA


def field_for(key):
    """Field description of a key: "legend.size", "ds.linewidth" or "linewidth"."""
    if not key:
        return None
    if "." not in key:
        key = "ds." + key
    return _schema().get(key)


def check(field, value, key=None, strict_font=True):
    """Return the value if it is acceptable for the field, else raise ValueError."""
    k, label = field.kind, field.label or (key or field.key)
    if k == "bool":
        if not isinstance(value, bool):
            raise ValueError(f"{label}: must be true or false")
        return value
    if k in ("float", "optfloat", "int"):
        if value is None:
            if k == "optfloat":
                return None
            raise ValueError(f"{label}: a number is required")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label}: '{value}' is not a number")
        if not math.isfinite(value):
            raise ValueError(f"{label}: must be a finite number")
        if k == "int":
            if int(value) != value:
                raise ValueError(f"{label}: must be a whole number")
            value = int(value)
        lo, hi = field.minv, field.maxv
        ref = field_for(key or field.key)      # the same setting in the dialogs
        if ref is not None and ref is not field:
            lo = ref.minv if lo is None else (lo if ref.minv is None else max(lo, ref.minv))
            hi = ref.maxv if hi is None else (hi if ref.maxv is None else min(hi, ref.maxv))
        slo, shi = limits(key or field.key)
        lo = slo if lo is None else (lo if slo is None else max(lo, slo))
        hi = shi if hi is None else (hi if shi is None else min(hi, shi))
        if lo is not None and value < lo:
            raise ValueError(f"{label}: must be at least {lo:g}")
        if hi is not None and value > hi:
            raise ValueError(f"{label}: must be at most {hi:g}")
        return value
    if k == "choice":
        for v, _ in field.choices:
            if v == value or str(v) == str(value):
                return v
        raise ValueError(f"{label}: '{value}' is not one of the possible values")
    if k in ("color", "optcolor"):
        if value is None or value == "":
            if k == "optcolor":
                return None
            raise ValueError(f"{label}: a colour is required")
        if not isinstance(value, str) or not mcolors.is_color_like(value):
            raise ValueError(f"{label}: '{value}' is not a colour (use a name like 'red' "
                             "or a code like #1f77b4)")
        return value
    if k == "font":
        if not isinstance(value, str):
            raise ValueError(f"{label}: must be a font name")
        if value and strict_font:
            from .forms import font_families
            known = {f.lower(): f for f in font_families()}
            if value.lower() not in known:
                raise ValueError(f"{label}: font '{value}' is not installed")
            return known[value.lower()]
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)                  # e.g. label = 12 in a hand-edited file
    if not isinstance(value, str):
        raise ValueError(f"{label}: must be text")
    return value


def _fallback_check(default, value, label):
    """Type check for settings without a field description."""
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise ValueError(f"{label}: must be true or false")
    elif isinstance(default, (int, float)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError(f"{label}: must be a number")
    elif isinstance(default, str) and not isinstance(value, str):
        raise ValueError(f"{label}: must be text")
    return value


def sanitize_settings(settings):
    """Repair a settings dictionary in place; return a list of warnings."""
    warnings = []
    for sec, values in settings.items():
        for key, val in list(values.items()):
            full = f"{sec}.{key}"
            default = D.DEFAULT_SETTINGS[sec][key]
            try:
                if full == "view.zoom":
                    if val != "fit" and not (isinstance(val, (int, float))
                                             and not isinstance(val, bool)
                                             and math.isfinite(val) and 0.1 <= val <= 5):
                        raise ValueError("view.zoom: must be \"fit\" or a factor 0.1-5")
                    continue
                f = _schema().get(full)
                values[key] = check(f, val, full, strict_font=False) if f is not None \
                    else _fallback_check(default, val, full)
            except ValueError as exc:
                warnings.append(f"[{sec}] {exc}; default used")
                values[key] = default
    return warnings


def sanitize_style(style, name="dataset"):
    warnings = []
    for key, val in list(style.items()):
        f = _schema().get("ds." + key)
        try:
            style[key] = check(f, val, key) if f is not None \
                else _fallback_check(D.DEFAULT_STYLE[key], val, key)
        except ValueError as exc:
            if key == "color":
                style[key] = None          # the palette colour is assigned later
            else:
                style[key] = D.DEFAULT_STYLE[key]
            warnings.append(f"{name}: {exc}; default used")
    return warnings
