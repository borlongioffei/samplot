# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Plain-text project files.

Layout of a project file::

    # comment
    [samplot]
    format_version = 1

    [legend]                      <- one section per group of settings
    show = true
    loc = "upper right"
    size = 10.0

    [dataset]                     <- one per curve, in plotting order
    id = 3
    parent = 1                    <- nested under dataset 1 (e.g. a fit function)
    label = "sample at 5 GPa"
    kind = "line"
    y_offset = 1500.0
    curvemole = {...}             <- where a CurveMole curve or function comes from
    ...
    [data]                        <- the numbers of the dataset just above
    # x y [yerr]
    100.5 2034.0
    ...

Values are written in JSON notation: strings in double quotes, numbers,
true / false, and null meaning "automatic".  Unknown keys are ignored with a
warning, missing keys take their default value, so files stay readable by
newer versions of the program.
"""

import datetime
import json
import math
import re

import numpy as np

from . import defaults as D
from . import schema
from .model import Dataset, Project, merge_settings

HEADER = """\
# samplot project file - plain text, UTF-8.
# [section] headers are followed by 'key = value' lines. Values use JSON
# notation: "text", numbers, true/false, null (= automatic).
# Each [dataset] section is followed by a [data] block with its table: the
# columns listed in "column_names" (x_col / y_col / err_col say which are drawn;
# -1 = row number / none), unshifted.  "excluded" lists the 0-based rows
# deleted on the graph (they are not drawn); "formulas" the calculated columns.
# "parent" nests a dataset under the one with that "id": it then moves and
# scales with it (offsets add up).  "curvemole" records the CurveMole curve,
# function and fit parameters a dataset was imported from.
"""


TABLE_KEYS = ("id", "parent", "points", "excluded", "column_names", "column_titles", "x_col",
              "y_col", "err_col", "formulas")


def _strlist(v):
    return [str(x) for x in v] if isinstance(v, list) else None


def _fmt(value):
    return json.dumps(value, ensure_ascii=False)


def _write_section(out, name, values):
    out.append(f"[{name}]")
    for k, v in values.items():
        out.append(f"{k} = {_fmt(v)}")
    out.append("")


def project_to_text(project, include_data=True, sections=None):
    out = [HEADER]
    _write_section(out, "samplot", {
        "format_version": D.FORMAT_VERSION,
        "program_version": D.VERSION,
        "saved": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    for sec in (sections or project.settings.keys()):
        _write_section(out, sec, project.settings[sec])
    if include_data:
        for ds in project.datasets:
            values = {"id": ds.id}
            if ds.parent:
                values["parent"] = ds.parent
            values.update({"points": ds.npoints, "column_names": ds.names,
                      "column_titles": ds.titles, "x_col": ds.xcol, "y_col": ds.ycol,
                      "err_col": ds.ecol, "formulas": ds.formulas,
                      "excluded": list(ds.excluded)})
            values.update({k: v for k, v in ds.meta.items() if k != "curvemole" or v})
            values.update(ds.style)
            _write_section(out, "dataset", values)
            out.append("[data]")
            out.append("# " + " ".join(ds.names))
            table = np.column_stack(ds.columns).tolist()   # python floats -> exact repr
            out.extend(" ".join(repr(v) for v in row) for row in table)
            out.append("")
    return "\n".join(out) + "\n"


def save_project(project, path, include_data=True, sections=None):
    text = project_to_text(project, include_data, sections)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    import os
    os.replace(tmp, path)


def parse_project_text(text):
    """Return (settings_update, list of (values, rows), warnings)."""
    settings, datasets, warnings = {}, [], []
    section, current_values, rows = None, None, None

    def close_data():
        if current_values is not None:
            datasets.append((current_values, rows))

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            if name == "dataset":
                if section == "dataset":          # dataset without data
                    warnings.append(f"line {lineno}: dataset without [data] skipped")
                elif section == "data":
                    close_data()
                current_values, rows = {}, None
            elif name == "data":
                if section != "dataset":
                    warnings.append(f"line {lineno}: [data] without [dataset]")
                    current_values = None
                rows = []
            else:
                if section == "data":
                    close_data()
                current_values, rows = None, None
                settings.setdefault(name, {})
            section = name
            continue
        if section == "data":
            if rows is not None:
                try:
                    rows.append([float(t) for t in line.split()])
                except ValueError:
                    warnings.append(f"line {lineno}: not numeric, skipped")
            continue
        if "=" not in line:
            warnings.append(f"line {lineno}: ignored ({line[:40]})")
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        try:
            value = json.loads(val)
        except json.JSONDecodeError:
            value = val                           # tolerate unquoted text
        if section == "dataset":
            current_values[key] = value
        elif section is not None:
            settings[section][key] = value
    if section == "data":
        close_data()
    return settings, datasets, warnings


def _int(v, default):
    try:
        if isinstance(v, bool):
            raise TypeError
        return int(v)
    except (TypeError, ValueError, OverflowError):
        return default


def migrate_settings(settings):
    """Settings written by older samplot versions.  Returns notes for the user.

    - 0.5 and older: a font family for each text and a separate font set for
      math text.  Now one font is used for the whole graph: these keys are
      dropped (with a note if a text had a font of its own).  The weight of
      title and axis labels becomes "bold" (true / false).
    - 0.4 and older: a broken axis was given as 2 or 3 pieces (x_n, x1_min,
      x1_max, ...).  They become the axis range plus the breaks between the
      pieces."""
    notes = []
    fonts = settings.get("fonts")
    glob = fonts.get("family") if isinstance(fonts, dict) else None
    if isinstance(fonts, dict):
        fonts.pop("mathtext", None)
    own = set()
    for sec in ("title", "xlabel", "ylabel", "legend"):
        part = settings.get(sec)
        if isinstance(part, dict) and "family" in part:
            fam = part.pop("family")
            if isinstance(fam, str) and fam.strip() and fam.strip() != glob:
                own.add(fam.strip())
    if own:
        notes.append(f"one font is now used for the whole graph ({glob or 'default'}): "
                     f"the fonts of single texts ({', '.join(sorted(own))}) are not used")
    for sec in ("title", "xlabel", "ylabel"):          # weight (choice) -> bold (tick)
        part = settings.get(sec)
        if isinstance(part, dict) and "weight" in part:
            w = part.pop("weight")
            part.setdefault("bold", isinstance(w, str) and w.strip().lower() in
                            ("bold", "semibold", "demibold", "heavy", "black", "extra bold",
                             "ultrabold"))
    B = settings.get("broken")
    if not isinstance(B, dict):
        return notes

    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    for a in ("x", "y"):
        old = [k for k in list(B) if re.fullmatch(rf"{a}(_n|[123]_(min|max))", k)]
        if not old:
            continue
        vals = {k: B.pop(k) for k in old}
        n = vals.get(f"{a}_n", 2)
        n = int(n) if num(n) and int(n) in (2, 3) else 2
        pieces = []
        for k in range(1, n + 1):
            lo, hi = vals.get(f"{a}{k}_min"), vals.get(f"{a}{k}_max")
            if num(lo) and num(hi) and lo != hi:
                pieces.append((float(min(lo, hi)), float(max(lo, hi))))
        pieces.sort()
        if len(pieces) < 2:
            continue
        k = 0
        for (_, h0), (l1, _) in zip(pieces, pieces[1:]):
            if l1 > h0:
                k += 1
                B[f"{a}_break{k}_from"], B[f"{a}_break{k}_to"] = h0, l1
        if B.get(f"{a}_on") is True:
            axis = settings.setdefault(f"{a}axis", {})
            if isinstance(axis, dict):
                axis["min"], axis["max"] = pieces[0][0], pieces[-1][1]
            notes.append(f"broken {a.upper()} axis of an older samplot converted: range "
                         f"{pieces[0][0]:g} to {pieces[-1][1]:g}, {k} break(s)")
    return notes


def project_from_text(text):
    settings, datasets, warnings = parse_project_text(text)
    warnings.extend(migrate_settings(settings))
    known = set(D.DEFAULT_SETTINGS) | {"samplot", "xyplot"}
    if not datasets and not (set(settings) & known):
        raise ValueError("this is not a samplot project file (no known [section] found)")
    info = settings.pop("samplot", None) or settings.pop("xyplot", None) or {}
    settings.pop("xyplot", None)
    if _int(info.get("format_version", 1), 1) > D.FORMAT_VERSION:
        warnings.append("file written by a newer version; some settings may be ignored")
    project = Project()
    for sec in [s for s in settings if s not in project.settings]:
        warnings.append(f"unknown section [{sec}] ignored")
        settings.pop(sec)
    unknown = merge_settings(project.settings, settings)
    warnings.extend(f"unknown setting '{u}' ignored" for u in unknown)
    warnings.extend(schema.sanitize_settings(project.settings))
    id_map, parents = {}, []
    for n, (values, rows) in enumerate(datasets, 1):
        name = f"dataset {n} ('{values.get('label', '?')}')"
        if not rows:
            warnings.append(f"{name} has no data; skipped")
            continue
        counts = {}
        for r in rows:
            counts[len(r)] = counts.get(len(r), 0) + 1
        ncol = max(counts, key=lambda c: (counts[c], c))       # most common row length
        good = [r[:ncol] for r in rows if len(r) >= ncol]
        if ncol < 1:
            warnings.append(f"{name} has no columns; skipped")
            continue
        if len(good) != len(rows) or any(len(r) > ncol for r in rows):
            warnings.append(f"{name}: {len(rows) - len(good)} incomplete row(s) dropped; "
                            f"{ncol} columns kept")
        arr = np.array(good, dtype=float)
        style, meta = {}, {}
        for k, v in values.items():
            if k in D.DEFAULT_STYLE:
                style[k] = v
            elif k in D.DEFAULT_META:
                meta[k] = v
            elif k not in TABLE_KEYS:
                warnings.append(f"{name}: key '{k}' ignored")
        warnings.extend(schema.sanitize_style(style, name))
        for k in ("source", "columns", "loaded"):
            if k in meta and not isinstance(meta[k], str):
                meta[k] = str(meta[k])
        if "format" in meta and not isinstance(meta["format"], dict):
            meta["format"] = None
        if "curvemole" in meta and not isinstance(meta["curvemole"], dict):
            warnings.append(f"{name}: 'curvemole' must be a {{...}} record; ignored")
            meta["curvemole"] = None
        excluded = values.get("excluded") or []
        if not isinstance(excluded, list) or \
                not all(isinstance(i, int) and not isinstance(i, bool) for i in excluded):
            warnings.append(f"{name}: 'excluded' must be a list of row numbers; ignored")
            excluded = []
        if "x_col" in values:
            xcol = _int(values.get("x_col"), 0)
            ycol = _int(values.get("y_col"), 1)
            ecol = _int(values.get("err_col"), -1)
        elif ncol == 1:                     # one column: drawn against the row number
            xcol, ycol, ecol = -1, 0, -1
        else:                               # files of samplot 0.1: columns x y [yerr]
            xcol, ycol, ecol = 0, 1, (2 if ncol >= 3 else -1)
        formulas = values.get("formulas")
        formulas = {str(a): str(b) for a, b in formulas.items()} if isinstance(formulas, dict) else {}
        file_id = _int(values.get("id", 0), 0)
        ds = Dataset(style=style, meta=meta, ds_id=file_id,
                     excluded=excluded, columns=list(arr.T),
                     names=_strlist(values.get("column_names")),
                     titles=_strlist(values.get("column_titles")), xcol=xcol, ycol=ycol, ecol=ecol,
                     formulas=formulas)
        project.add_dataset(ds, assign_color=not style.get("color"), relink=False)
        if file_id and file_id not in id_map:
            id_map[file_id] = ds.id
        parents.append((ds, _int(values.get("parent", 0), 0)))
    for ds, file_parent in parents:         # ids may have been renumbered
        ds.parent = id_map.get(file_parent) if file_parent else None
        if file_parent and ds.parent is None:
            warnings.append(f"dataset '{ds.label}': its parent (id {file_parent}) is not in "
                            "the file; it is no longer nested")
    project.relink()
    return project, warnings


def _read(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if b"\x00" in raw[:4096]:
        raise ValueError("this is not a samplot project file (binary data)")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def load_project(path):
    return project_from_text(_read(path))


def load_style(path):
    """Read only the settings sections of a project/style file."""
    settings, _, warnings = parse_project_text(_read(path))
    warnings.extend(migrate_settings(settings))
    settings.pop("samplot", None)
    settings.pop("xyplot", None)       # files of the pre-release name
    return settings, warnings
