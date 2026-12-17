# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Import of CurveMole analyses (https://github.com/SebRoLENS/curvemole).

CurveMole fits the data; samplot draws them.  samplot reads CurveMole's
*analysis bundle*, export schema 3 (CurveMole 1.6 and later): the folder that
CurveMole writes with File > Export analysis bundle, or with

    curvemole export PROJECT.fitproj FOLDER --only tidy_table,model_grid,fit_results

A ``.fitproj`` project is turned into such a bundle by the CurveMole command
line, when CurveMole is installed (``curvemole`` command, AppImage, or the
program set with the SAMPLOT_CURVEMOLE environment variable).  A bundle can
also be given zipped, or by any file inside it (e.g. its manifest.json).

Tables read (all optional except the first two, as the export allows):
python/curves.csv, python/observations.csv, python/components.csv,
python/model_grid.csv, python/model_grid_components.csv, fit_results.csv,
python/peaks.csv, python/fit_statistics.csv.  They are joined on
(curve_id, point_index) and component_id, never on names or x values; the
components are drawn with their plot-ready ``display_value``.

Each curve becomes a samplot dataset (the experimental data), and the curves
of its model become datasets nested under it: the fit (total model), the
confidence band, every function of the model, the background, the points
excluded from the fit and the residuals.  This module has no GUI: the import
window is in cmimport.py.
"""

import csv
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import numpy as np

from .model import Dataset

SCHEMA = 3
EXPORT_ITEMS = "tidy_table,model_grid,fit_results"

# CurveMole's own figure colours, so that the graphs look the same
FIT_COLOR = "#248469"
BACKGROUND_COLOR = "#87969a"
MASKED_COLOR = "#93a0aa"
RESIDUAL_COLOR = "#555555"
COMPONENT_COLORS = ["#8466b2", "#cb8949", "#468eae", "#ba6e83", "#79964e"]
# data colours when CurveMole gives all the curves the same one: no green,
# that is the colour of the fit
DATA_COLORS = ["#1f77b4", "#d62728", "#9467bd", "#ff7f0e", "#17becf", "#8c564b",
               "#e377c2", "#000000", "#bcbd22", "#7f7f7f"]

# what each nested dataset is, in the order they are listed under the data
ROLES = {
    "data": "Data",
    "fit": "Fit",
    "band": "Confidence band",
    "background": "Background (total)",
    "component": "Function",
    "masked": "Excluded from fit",
    "residual": "Residual",
}

OBS_COLUMNS = ("x", "y", "sigma_y", "sigma_x", "error_y_minus", "error_y_plus", "weight",
               "model_y", "residual", "standardized_residual", "background",
               "model_y_standard_error", "model_y_lower", "model_y_upper",
               "x_original", "y_original", "point_index", "original_row_index")


class CurveMoleError(ValueError):
    """A file that is not a CurveMole export, or CurveMole could not convert it."""


# ------------------------------------------------------------------ small helpers
def _num(values):
    out = np.empty(len(values))
    for i, v in enumerate(values):
        try:
            out[i] = float(v) if v != "" else np.nan
        except (TypeError, ValueError):
            out[i] = np.nan
    return out


def _bool(v):
    s = str(v).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


def _float(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _strict_json(text):
    """CurveMole's JSON writes non-finite numbers as "Infinity" strings."""
    return json.loads(text)


def _table(path, delim):
    """{column: [text, ...]} of a CSV table, or None if the file is not there."""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh, delimiter=delim))
    if not rows:
        return {}
    head = [h.strip() for h in rows[0]]
    cols = {h: [] for h in head}
    for r in rows[1:]:
        if not r:
            continue
        for i, h in enumerate(head):
            cols[h].append(r[i] if i < len(r) else "")
    return cols


def _rows(cols, key, value):
    """Indices of the rows of a table where column key == value."""
    return [i for i, v in enumerate(cols.get(key, [])) if v == value]


def axis_label(label, unit):
    label = (label or "").strip()
    unit = (unit or "").strip()
    return f"{label} [{unit}]" if unit else label


# ------------------------------------------------------------------ the bundle
class Component:
    def __init__(self, cid):
        self.id = cid
        self.name = cid
        self.function_id = ""
        self.function = ""
        self.is_background = False
        self.composition = "add"
        self.display_order = 0
        self.display_label = ""
        self.value = self.display = None          # at the data points
        self.grid_value = self.grid_display = None
        self.params = []                          # [{name, value, se, low, high, fixed, unit, text}]
        self.derived = []                         # [{quantity, value, se}]

    @property
    def operand(self):
        return self.composition in ("multiply", "divide", "convolve")

    def parameters_text(self):
        parts = []
        for p in self.params:
            txt = p.get("text") or (f"{p['value']:.6g}" if p.get("value") is not None else "?")
            if p.get("unit"):
                txt += f" {p['unit']}"
            parts.append(f"{p['name']} = {txt}" + (" (fixed)" if p.get("fixed") else ""))
        for d in self.derived:
            if any(p["name"] == d["quantity"] for p in self.params) or d["value"] is None:
                continue
            se = f" \u00b1 {d['se']:.3g}" if d.get("se") is not None else ""
            parts.append(f"{d['quantity']} = {d['value']:.6g}{se}")
        return ", ".join(parts)


class Curve:
    def __init__(self, cid):
        self.id = cid
        self.name = cid
        self.series = ""
        self.state = ""
        self.fit_current = None
        self.fit_mode = ""
        self.x_label = "x"
        self.x_unit = ""
        self.y_label = "y"
        self.y_unit = ""
        self.colour = ""
        self.visible = True
        self.model_expression = ""
        self.confidence = None
        self.source = ""
        self.order = 0
        self.obs = {}               # column -> array, in point order
        self.grid = None            # dense model: x, model_y, background, ... (sorted x)
        self.components = []
        self.stats = {}

    @property
    def masked(self):
        m = self.obs.get("masked")
        return m if m is not None else np.zeros(len(self.obs.get("x", [])), dtype=bool)

    def has_model(self):
        y = self.obs.get("model_y")
        return y is not None and np.isfinite(y).any()

    def model_label(self):
        if self.fit_current:
            return "Fit"
        if (self.state or "").lower().startswith("not fitted") or self.state in ("", "Ready"):
            return "Model (not fitted)"
        return "Model (outdated)"

    def has_band(self):
        lo, hi = self.obs.get("model_y_lower"), self.obs.get("model_y_upper")
        return bool(self.fit_current) and lo is not None and hi is not None \
            and np.isfinite(lo).any() and np.isfinite(hi).any()

    def summary(self):
        n = len(self.obs.get("x", []))
        nm = int(np.count_nonzero(self.masked))
        bits = [self.state or "?", f"{n} points"]
        if nm:
            bits.append(f"{nm} excluded from the fit")
        if self.model_expression:
            bits.append(f"model: {self.model_expression}")
        return " \u00b7 ".join(bits)


class Bundle:
    def __init__(self):
        self.path = ""              # folder that was read
        self.origin = ""            # what the user opened (.fitproj, .zip, folder)
        self.project = ""
        self.app_version = ""
        self.exported_at = ""
        self.schema = None
        self.curves = []
        self.warnings = []

    @property
    def has_grid(self):
        return any(c.grid is not None for c in self.curves)

    def curve(self, cid):
        return next((c for c in self.curves if c.id == cid), None)


def find_manifest(path):
    """Folder of the bundle that contains path (the bundle folder, a folder
    holding just one bundle, its manifest.json or any file inside it), or None."""
    p = os.path.abspath(path)
    if os.path.isdir(p):
        if os.path.isfile(os.path.join(p, "manifest.json")):
            return p
        subs = glob.glob(os.path.join(p, "*", "manifest.json"))
        if len(subs) == 1:
            return os.path.dirname(subs[0])
    else:
        p = os.path.dirname(p)
    for _ in range(3):                  # a file inside the bundle (python/curves.csv, ...)
        if os.path.isfile(os.path.join(p, "manifest.json")):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return None


def read_bundle(folder):
    """Read an analysis bundle (a folder with manifest.json) into a Bundle."""
    b = Bundle()
    b.path = folder
    man_path = os.path.join(folder, "manifest.json")
    try:
        with open(man_path, encoding="utf-8-sig") as fh:
            man = _strict_json(fh.read())
    except (OSError, ValueError) as exc:
        raise CurveMoleError(f"cannot read the CurveMole manifest: {exc}") from None
    if not isinstance(man, dict):
        raise CurveMoleError("manifest.json is not a CurveMole manifest")
    b.schema = man.get("schema_version")
    b.project = str(man.get("project") or os.path.basename(folder))
    b.app_version = str(man.get("application_version") or "")
    b.exported_at = str(man.get("exported_at") or "")
    if isinstance(b.schema, int) and b.schema > SCHEMA:
        b.warnings.append(f"export schema {b.schema} is newer than the one samplot knows "
                          f"({SCHEMA}): some information may be missing")
    elif b.schema != SCHEMA:
        b.warnings.append(f"export schema {b.schema} (CurveMole 1.5 or older): the function "
                          "curves may be raw values; export again with CurveMole 1.6+")
    csv_info = man.get("csv") if isinstance(man.get("csv"), dict) else {}
    delim = csv_info.get("delimiter") or man.get("csv_delimiter") or ","
    py = os.path.join(folder, "python")

    obs = _table(os.path.join(py, "observations.csv"), delim)
    if not obs or "curve_id" not in obs:
        raise CurveMoleError("this CurveMole export has no python/observations.csv: export "
                             "again with the 'tidy table' (Data tables) item selected")
    curves_t = _table(os.path.join(py, "curves.csv"), delim) or {}
    comps_t = _table(os.path.join(py, "components.csv"), delim) or {}
    grid_t = _table(os.path.join(py, "model_grid.csv"), delim)
    gcomp_t = _table(os.path.join(py, "model_grid_components.csv"), delim)
    params_t = _table(os.path.join(folder, "fit_results.csv"), delim) or {}
    peaks_t = _table(os.path.join(py, "peaks.csv"), delim) or {}
    stats_t = _table(os.path.join(py, "fit_statistics.csv"), delim) or {}

    # the curves, in CurveMole's project order
    ids = list(dict.fromkeys(curves_t.get("curve_id", []) + obs["curve_id"]))
    for n, cid in enumerate(ids):
        c = Curve(cid)
        rows = _rows(curves_t, "curve_id", cid)
        if rows:
            r = rows[0]
            get = lambda k, d="": (curves_t.get(k) or [d] * (r + 1))[r]   # noqa: E731
            c.name = get("curve") or cid
            c.series = get("series")
            c.state = get("state")
            c.fit_current = _bool(get("fit_current"))
            c.fit_mode = get("fit_mode")
            c.x_label, c.x_unit = get("x_label", "x") or "x", get("x_unit")
            c.y_label, c.y_unit = get("y_label", "y") or "y", get("y_unit")
            c.colour = get("colour")
            c.visible = _bool(get("visible")) is not False
            c.model_expression = get("model_expression")
            c.confidence = _float(get("error_confidence_level"))
            c.source = get("source")
            try:
                c.order = int(get("project_index") or n)
            except ValueError:
                c.order = n
        else:
            c.order = n
        # observations, sorted by point_index
        idx = _rows(obs, "curve_id", cid)
        pi = _num([obs.get("point_index", [""] * len(obs["curve_id"]))[i] for i in idx])
        if np.isfinite(pi).all():
            idx = [i for _, i in sorted(zip(pi, idx))]
        for k in OBS_COLUMNS:
            if k in obs:
                arr = _num([obs[k][i] for i in idx])
                if np.isfinite(arr).any():
                    c.obs[k] = arr
        if "masked" in obs:
            c.obs["masked"] = np.array([_bool(obs["masked"][i]) is True for i in idx])
        if "x" not in c.obs or "y" not in c.obs:
            b.warnings.append(f"curve '{c.name}': no x / y values; skipped")
            continue
        pos = {}                      # point_index -> position, to join the components
        if "point_index" in obs:
            for j, i in enumerate(idx):
                pos[obs["point_index"][i]] = j
        # dense model grid
        gpos = None
        if grid_t and "curve_id" in grid_t and "grid_index" in grid_t:
            gidx = _rows(grid_t, "curve_id", cid)
            if gidx:
                gi = _num([grid_t["grid_index"][i] for i in gidx])
                gidx = [i for _, i in sorted(zip(gi, gidx))]
                c.grid = {k: _num([grid_t[k][i] for i in gidx])
                          for k in ("x", "model_y", "background", "model_y_standard_error",
                                    "model_y_lower", "model_y_upper") if k in grid_t}
                if "x" not in c.grid or "model_y" not in c.grid \
                        or not np.isfinite(c.grid["model_y"]).any():
                    c.grid = None
                else:
                    gpos = {grid_t["grid_index"][i]: j for j, i in enumerate(gidx)}
        # components (the functions of the model)
        npts = len(c.obs["x"])
        crow = _rows(comps_t, "curve_id", cid)
        ccol = lambda k: comps_t.get(k) or [""] * len(comps_t.get("curve_id", []))  # noqa: E731
        for comp_id in dict.fromkeys(comps_t["component_id"][i] for i in crow):
            comp = Component(comp_id)
            rows = [i for i in crow if comps_t["component_id"][i] == comp_id]
            r0 = rows[0]
            comp.name = ccol("component")[r0] or comp_id
            comp.function_id = ccol("function_id")[r0]
            comp.is_background = _bool(ccol("is_background")[r0]) is True
            comp.composition = ccol("composition")[r0] or "add"
            comp.display_order = int(_float(ccol("display_order")[r0]) or 0)
            comp.display_label = ccol("display_label")[r0] or comp.name
            comp.value = np.full(npts, np.nan)
            comp.display = np.full(npts, np.nan)
            vals = ccol("value")
            disps = comps_t.get("display_value") or vals          # schema 2: raw values
            pidx = ccol("point_index")
            for i in rows:
                j = pos.get(pidx[i])
                if j is not None:
                    comp.value[j] = _num([vals[i]])[0]
                    comp.display[j] = _num([disps[i]])[0]
            if gpos is not None and gcomp_t and "component_id" in gcomp_t:
                gcol = lambda k: gcomp_t.get(k) or [""] * len(gcomp_t["component_id"])  # noqa
                grows = [i for i in _rows(gcomp_t, "curve_id", cid)
                         if gcomp_t["component_id"][i] == comp_id]
                if grows:
                    n = len(c.grid["x"])
                    gv, gd = np.full(n, np.nan), np.full(n, np.nan)
                    gvals, gidxs = gcol("value"), gcol("grid_index")
                    gdisps = gcomp_t.get("display_value") or gvals
                    for i in grows:
                        j = gpos.get(gidxs[i])
                        if j is not None:
                            gv[j] = _num([gvals[i]])[0]
                            gd[j] = _num([gdisps[i]])[0]
                    comp.grid_value, comp.grid_display = gv, gd
            # fit parameters and derived quantities (area, FWHM, ...)
            pcol = lambda k: params_t.get(k) or [""] * len(params_t.get("component_id", []))  # noqa
            for i in _rows(params_t, "component_id", comp_id):
                if params_t.get("curve_id") and params_t["curve_id"][i] != cid:
                    continue
                comp.function = comp.function or pcol("function")[i]
                comp.params.append({
                    "name": pcol("parameter")[i], "value": _float(pcol("value")[i]),
                    "se": _float(pcol("standard_error")[i]),
                    "low": _float(pcol("confidence_interval_low")[i]),
                    "high": _float(pcol("confidence_interval_high")[i]),
                    "fixed": _bool(pcol("fixed")[i]) is True, "unit": pcol("unit")[i],
                    "text": pcol("human_readable")[i]})
            kcol = lambda k: peaks_t.get(k) or [""] * len(peaks_t.get("component_id", []))  # noqa
            for i in _rows(peaks_t, "component_id", comp_id):
                if peaks_t.get("curve_id") and peaks_t["curve_id"][i] != cid:
                    continue
                comp.derived.append({"quantity": kcol("quantity")[i],
                                     "value": _float(kcol("value")[i]),
                                     "se": _float(kcol("standard_error")[i])})
            c.components.append(comp)
        c.components.sort(key=lambda k: k.display_order)
        for i in _rows(stats_t, "curve_id", cid):
            scope = stats_t.get("scope", [""] * (i + 1))[i]
            if scope in ("recorded fit", "last fit") or not c.stats:
                v = _float(stats_t.get("value", [""] * (i + 1))[i])
                if v is not None:
                    c.stats[stats_t["statistic"][i]] = v
        b.curves.append(c)
    b.curves.sort(key=lambda k: k.order)
    if not b.curves:
        raise CurveMoleError("no curve with x / y data in this CurveMole export")
    return b


# ------------------------------------------------------------------ CurveMole itself
CONFIG = os.path.join(os.path.expanduser("~"), ".config", "samplot", "curvemole.json")


def saved_program():
    try:
        with open(CONFIG, encoding="utf-8") as fh:
            v = json.load(fh).get("program")
        return v if isinstance(v, str) and v else None
    except (OSError, ValueError, AttributeError):
        return None


def save_program(path):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as fh:
        json.dump({"program": path}, fh)


def _program_command(prog):
    """Command list for a CurveMole program given as a path or a command."""
    if prog.endswith(".py") and os.path.isfile(prog):
        return [sys.executable, prog]
    return [prog]


def find_curvemole():
    """Command (list) that runs the CurveMole command line, or None."""
    env = os.environ.get("SAMPLOT_CURVEMOLE")
    if env:
        return env.split()
    prog = saved_program()
    if prog and (os.path.isfile(prog) or shutil.which(prog)):
        return _program_command(prog)
    exe = shutil.which("curvemole")
    if exe:
        return [exe]
    try:
        import importlib.util
        if importlib.util.find_spec("curvemole") is not None:
            return [sys.executable, "-m", "curvemole"]
    except (ImportError, ValueError):
        pass
    home = os.path.expanduser("~")
    for folder in ("Applications", "bin", ".local/bin", "Downloads", "software", "Desktop"):
        hits = sorted(glob.glob(os.path.join(home, folder, "CurveMole*.AppImage")))
        if hits:
            return [hits[-1]]
    return None


def export_fitproj(fitproj, command, folder, timeout=600):
    """Write the analysis bundle of a .fitproj with the CurveMole command line."""
    cmd = list(command) + ["export", os.path.abspath(fitproj), folder, "--only", EXPORT_ITEMS,
                           "--force"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                             stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise CurveMoleError(f"CurveMole was not found: {command[0]}") from None
    except subprocess.TimeoutExpired:
        raise CurveMoleError("CurveMole took too long to export the project") from None
    except OSError as exc:
        raise CurveMoleError(f"CurveMole could not be started: {exc}") from None
    if res.returncode != 0 or not os.path.isfile(os.path.join(folder, "manifest.json")):
        msg = (res.stderr or res.stdout or "").strip().splitlines()
        raise CurveMoleError("CurveMole could not export the project"
                             + (":\n" + "\n".join(msg[-6:]) if msg else ""))


def open_source(path, command=None):
    """Bundle from what the user chose: a .fitproj (needs CurveMole), a zipped
    bundle, a bundle folder or a file inside it."""
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise CurveMoleError(f"{path} does not exist")
    low = path.lower()
    tmp = None
    try:
        if low.endswith(".fitproj"):
            command = command or find_curvemole()
            if not command:
                raise NeedCurveMole(path)
            tmp = tempfile.mkdtemp(prefix="samplot-curvemole-")
            folder = os.path.join(tmp, "bundle")
            export_fitproj(path, command, folder)
        elif low.endswith(".zip"):
            tmp = tempfile.mkdtemp(prefix="samplot-curvemole-")
            try:
                with zipfile.ZipFile(path) as z:
                    for m in z.namelist():
                        target = os.path.realpath(os.path.join(tmp, m))
                        if not target.startswith(os.path.realpath(tmp) + os.sep):
                            raise CurveMoleError("unsafe file names in the zip archive")
                    z.extractall(tmp)
            except zipfile.BadZipFile:
                raise CurveMoleError("this .zip file is damaged") from None
            folder = find_manifest(tmp)
            if folder is None:
                raise CurveMoleError("there is no CurveMole export (manifest.json) in this .zip")
        else:
            folder = find_manifest(path)
            if folder is None:
                raise CurveMoleError(
                    "this is not a CurveMole project (.fitproj) or export: choose the .fitproj, "
                    "or the manifest.json of the folder written by CurveMole's "
                    "File \u203a Export analysis bundle")
        b = read_bundle(folder)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    b.origin = path
    if tmp:
        b.path = ""
    return b


class NeedCurveMole(CurveMoleError):
    def __init__(self, path):
        super().__init__("a .fitproj project is converted by CurveMole, which was not found")
        self.path = path


# ------------------------------------------------------------------ samplot datasets
DEFAULT_OPTIONS = {"dense": True, "colours": True, "labels": True, "hide_masked": True}


def items(curve):
    """What can be imported from a curve: [(key, role, component or None, label,
    drawn by default), ...]; key is unique within the curve."""
    out = [("data", "data", None, "Data", curve.visible)]
    if curve.has_model():
        out.append(("fit", "fit", None, curve.model_label(), curve.visible))
        if curve.has_band():
            pct = f"{curve.confidence * 100:g} % " if curve.confidence else ""
            out.append(("band", "band", None, f"{pct}confidence band", False))
        bg = [k for k in curve.components if k.is_background]
        if len(bg) > 1 and "background" in curve.obs:
            out.append(("background", "background", None, "Background (total)", True))
        for k in curve.components:
            lab = k.display_label or k.name
            if k.function and k.function.lower() not in lab.lower():
                lab = f"{lab} ({k.function})"
            out.append((f"component:{k.id}", "component", k, lab, not k.operand))
    if np.count_nonzero(curve.masked):
        out.append(("masked", "masked", None, "Excluded from fit", False))
    if "residual" in curve.obs:
        out.append(("residual", "residual", None, "Residual (data - fit)", False))
    return out


def _sorted(x, *ys):
    o = np.argsort(x, kind="stable")
    return [x[o]] + [y[o] if y is not None else None for y in ys]


def _record(bundle, curve, role, comp=None):
    r = {"source": bundle.origin or bundle.path, "project": bundle.project,
         "curvemole_version": bundle.app_version, "exported": bundle.exported_at,
         "curve_id": curve.id, "curve": curve.name, "series": curve.series, "role": role,
         "state": curve.state, "fit_current": curve.fit_current,
         "x_label": curve.x_label, "x_unit": curve.x_unit,
         "y_label": curve.y_label, "y_unit": curve.y_unit}
    if role in ("data", "fit"):
        r["model"] = curve.model_expression
    if role == "fit" and curve.stats:
        r["statistics"] = {k: curve.stats[k] for k in list(curve.stats)[:30]}
    if comp is not None:
        r.update(component_id=comp.id, component=comp.name, function_id=comp.function_id,
                 function=comp.function, composition=comp.composition,
                 is_background=comp.is_background, display_label=comp.display_label,
                 parameters=comp.params, derived=comp.derived)
    return r


def _ds(columns, titles, ycol, style, meta, ecol=-1, excluded=()):
    return Dataset(columns=columns, titles=titles, xcol=0, ycol=ycol, ecol=ecol,
                   style=style, meta=meta, excluded=excluded)


def build(bundle, curve, key, options, multi=False, data_color=None, comp_index=0):
    """The samplot dataset of one importable item of a curve."""
    opts = dict(DEFAULT_OPTIONS, **(options or {}))
    role = key.split(":")[0]
    comp = None
    if role == "component":
        comp = next(k for k in curve.components if k.id == key.split(":", 1)[1])
    o = curve.obs
    x = o["x"]
    masked = curve.masked
    rec = _record(bundle, curve, role, comp)
    meta = {"source": bundle.origin or bundle.path, "loaded": time.strftime("%Y-%m-%d %H:%M:%S"),
            "columns": f"CurveMole: {curve.name} / {ROLES.get(role, role)}", "curvemole": rec}
    prefix = f"{curve.name}: " if multi else ""
    grid = curve.grid if opts["dense"] else None
    style = {"visible": True}
    data_color = data_color or "#1f77b4"

    if role == "data":
        names = [k for k in OBS_COLUMNS if k in o]
        cols = [o[k] for k in names] + [masked.astype(float)]
        names.append("masked")
        ecol = names.index("sigma_y") if "sigma_y" in names else -1
        style.update(label=curve.name, kind="line", linewidth=1.0, color=data_color,
                     show_errors=False, zorder=2.0)
        exc = np.flatnonzero(masked) if opts["hide_masked"] else ()
        return _ds(cols, names, names.index("y"), style, meta, ecol, exc)
    if role == "masked":
        sel = np.flatnonzero(masked)
        # isolated points: crosses (a line would join them across the curve);
        # imported but not drawn at first
        style.update(label=prefix + "Excluded from fit", kind="scatter", marker="x",
                     markersize=5.0, color=MASKED_COLOR, zorder=2.1)
        return _ds([x[sel], o["y"][sel]], ["x", "y"], 1, style, meta)
    if role == "residual":
        cols, names = [x, o["residual"]], ["x", "residual"]
        if "standardized_residual" in o:
            cols.append(o["standardized_residual"])
            names.append("standardized_residual")
        style.update(label=prefix + "Residual (data - fit)", kind="line", linewidth=1.0,
                     color=RESIDUAL_COLOR, in_legend=False, zorder=2.0)
        return _ds(cols, names, 1, style, meta, excluded=np.flatnonzero(masked))
    if role in ("fit", "band", "background"):
        if grid is not None:
            src = grid
            gx = grid["x"]
        else:
            src = {k: o.get(k) for k in ("model_y", "background", "model_y_standard_error",
                                         "model_y_lower", "model_y_upper")}
            gx = x
        cols_in = [src.get(k) for k in ("model_y", "background", "model_y_standard_error",
                                        "model_y_lower", "model_y_upper")]
        sx, my, bg, se, lo, hi = _sorted(gx, *cols_in)
        if role == "fit":
            names, cols = ["x", "model_y"], [sx, my]
            for nm, v in (("model_y_lower", lo), ("model_y_upper", hi),
                          ("model_y_standard_error", se)):
                if v is not None and np.isfinite(v).any():
                    names.append(nm)
                    cols.append(v)
            style.update(label=prefix + curve.model_label(), kind="line", color=FIT_COLOR,
                         linewidth=1.0, zorder=3.0)
            return _ds(cols, names, 1, style, meta)
        if role == "band":
            half = (hi - lo) / 2
            mid = (hi + lo) / 2
            style.update(label=prefix + "Confidence band", kind="band", color=FIT_COLOR,
                         fill_alpha=0.25, linestyle="None", linewidth=0.0, in_legend=False,
                         zorder=1.0)
            return _ds([sx, mid, half, lo, hi], ["x", "center", "half_width", "model_y_lower",
                                                 "model_y_upper"], 1, style, meta, ecol=2)
        style.update(label=prefix + "Background", kind="line", color=BACKGROUND_COLOR,
                     linestyle=":", linewidth=1.0, zorder=2.5)
        return _ds([sx, bg], ["x", "background"], 1, style, meta)
    # a function of the model
    if grid is not None and comp.grid_display is not None and np.isfinite(comp.grid_display).any():
        sx, disp, val = _sorted(grid["x"], comp.grid_display, comp.grid_value)
    else:
        sx, disp, val = _sorted(x, comp.display, comp.value)
    label = comp.display_label or comp.name
    if comp.is_background:
        color, ls = BACKGROUND_COLOR, ":"
    else:
        color, ls = COMPONENT_COLORS[comp_index % len(COMPONENT_COLORS)], "--"
    style.update(label=prefix + label, kind="line", color=color, linestyle=ls,
                 linewidth=1.0, zorder=2.5, visible=not comp.operand,
                 in_legend=not comp.operand)
    return _ds([sx, disp, val], ["x", "display_value", "value"], 1, style, meta)


def import_curves(bundle, selection, options=None):
    """Datasets to add: [(parent Dataset, [nested Datasets]), ...].

    selection: {curve_id: {item key: drawn (bool)}}; the "data" key must be
    there for a curve to be imported (the other items are nested under it)."""
    opts = dict(DEFAULT_OPTIONS, **(options or {}))
    chosen = [c for c in bundle.curves if "data" in selection.get(c.id, {})]
    multi = len(chosen) > 1
    colours = [c.colour for c in chosen]
    use_cm = opts["colours"] and (len(set(colours)) == len(colours) or len(chosen) == 1)
    groups = []
    for n, c in enumerate(chosen):
        pick = selection[c.id]
        dc = c.colour if (use_cm and c.colour) else DATA_COLORS[n % len(DATA_COLORS)]
        parent = build(bundle, c, "data", opts, multi, dc)
        parent.style["visible"] = bool(pick["data"])
        parent.meta["curvemole"]["options"] = {k: opts[k] for k in ("dense", "hide_masked")}
        kids = []
        nc = 0
        for key, role, comp, _, _ in items(c):
            if key == "data" or key not in pick:
                continue
            ds = build(bundle, c, key, opts, multi, dc, comp_index=nc)
            if role == "component" and not comp.is_background:
                nc += 1
            ds.style["visible"] = bool(pick[key])
            if multi:                        # one legend line per curve, not per function
                ds.style["in_legend"] = False
            kids.append(ds)
        groups.append((parent, kids))
    return groups


def item_key(ds):
    """(curve_id, item key) of a dataset imported from CurveMole, or None."""
    r = ds.meta.get("curvemole") if isinstance(ds.meta, dict) else None
    if not isinstance(r, dict) or not r.get("curve_id"):
        return None
    role = r.get("role", "data")
    return r["curve_id"], (f"component:{r.get('component_id')}" if role == "component" else role)


def describe(ds):
    """Readable description of where a dataset comes from in CurveMole."""
    r = ds.meta.get("curvemole") if isinstance(ds.meta, dict) else None
    if not isinstance(r, dict):
        return ""
    role = r.get("role", "data")
    lines = [f"CurveMole: {r.get('project', '')} \u2192 {r.get('curve', '')}"]
    state = r.get("state") or "?"
    if r.get("fit_current") is False and state == "Fitted":
        state += " (outdated)"
    if role == "data":
        lines.append(f"Data \u00b7 {state}" + (f" \u00b7 model: {r['model']}"
                                               if r.get("model") else ""))
    elif role == "component":
        fn = r.get("function") or r.get("function_id") or ""
        kind = " \u00b7 background" if r.get("is_background") else ""
        if r.get("composition") not in (None, "", "add"):
            kind += f" \u00b7 {r['composition']}"
        lines.append(f"{r.get('component', '')} ({fn}){kind}")
        comp = Component(r.get("component_id", ""))
        comp.params = r.get("parameters") or []
        comp.derived = r.get("derived") or []
        txt = comp.parameters_text()
        if txt:
            lines.append(txt)
    elif role == "fit":
        lines.append(f"{ROLES['fit']} \u00b7 {state}")
        st = r.get("statistics") or {}
        bits = [f"{k} = {st[k]:.6g}" for k in ("R_squared", "reduced_chi_square", "RMSE")
                if isinstance(st.get(k), (int, float))]
        if bits:
            lines.append(", ".join(bits))
    else:
        lines.append(ROLES.get(role, role))
    return "\n".join(lines)
