#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""Generate the example data, the example project and the README figures.

The spectra are SYNTHETIC (Lorentzian bands + noise): a fictitious sample
whose bands shift with pressure.  Run from the repository root:

    python3 tools/make_examples.py
"""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from samplot import dataio, projectio, render  # noqa: E402
from samplot.model import Dataset, Project  # noqa: E402

PRESSURES = [0.4, 3.1, 6.8, 10.5, 14.9, 19.7]          # GPa


def lorentz(x, c, w, a):
    return a / (1 + ((x - c) / w) ** 2)


def spectrum(p, rng):
    x = np.round(np.arange(150.0, 1300.0, 0.75), 2)
    y = 40 + 0.012 * x                                    # sloping background
    y += lorentz(x, 520 + 3.1 * p - 0.035 * p ** 2, 6 + 0.25 * p, 1000 - 18 * p)
    y += lorentz(x, 1002 + 2.2 * p, 9 + 0.3 * p, 520 - 6 * p)
    y += lorentz(x, 760 + 1.4 * p, 12, 170)
    y += lorentz(x, 300 + 4.0 * p, 10, 120 + 8 * p)       # a soft mode that grows
    y += rng.normal(0, 9, x.size)
    return x, np.round(y, 1)


def main():
    rng = np.random.default_rng(2026)
    data_dir = os.path.join(ROOT, "examples", "data")
    os.makedirs(data_dir, exist_ok=True)
    files = []
    for p in PRESSURES:
        x, y = spectrum(p, rng)
        path = os.path.join(data_dir, f"spectrum_{p:04.1f}GPa.txt")
        with open(path, "w") as fh:
            fh.write(f"# synthetic example spectrum, P = {p} GPa\n")
            fh.write("# shift(cm-1)\tintensity(counts)\n")
            for a, b in zip(x, y):
                fh.write(f"{a:.2f}\t{b:.1f}\n")
        files.append(path)

    prj = Project()
    S = prj.settings
    S["figure"].update(width_cm=8.5, height_cm=9.5, layout="tight", pad=0.4)
    S["fonts"].update(family="DejaVu Sans", mathtext="dejavusans")
    S["xlabel"].update(text="Raman shift (cm$^{-1}$)", size=9.0, pad=2.0)
    S["ylabel"].update(text="Intensity (arb. units)", size=9.0, pad=4.0)
    for a in ("xaxis", "yaxis"):
        S[a].update(labelsize=8.0, major_length=3.5, major_width=0.8,
                    minor_length=2.0, minor_width=0.6, direction="in", mirror=True)
    S["xaxis"].update(min=150.0, max=1290.0, major_step=200.0, minor="4")
    S["yaxis"].update(show_labels=False, minor="none", margin=0.03)
    S["frame"].update(linewidth=0.8)
    S["legend"].update(show=False)
    S["export"].update(dpi=600, meta_title="samplot example figure (synthetic data)",
                       meta_author="samplot")

    cmap = __import__("matplotlib").colormaps["plasma"]
    n = len(files)
    for i, (path, p) in enumerate(zip(files, PRESSURES)):
        t = dataio.read_file(path)
        ds = Dataset(columns=list(t.data.T), titles=t.names,
                     style={"label": f"{p} GPa", "linewidth": 1.0, "y_offset": 1100.0 * i,
                            "color": "#%02x%02x%02x" % tuple(
                                int(255 * c) for c in cmap(0.85 * i / (n - 1))[:3]),
                            "tag": f"{p} GPa", "tag_x": 1180.0, "tag_dy": 230.0,
                            "tag_size": 7.5, "tag_ha": "center"},
                     meta={"source": f"examples/data/{os.path.basename(path)}",
                           "columns": "x=1 y=2", "format": dict(dataio.DEFAULT_FORMAT,
                                                                 x=0, y=1, err=-1)})
        prj.add_dataset(ds)
    # reference band positions as sticks (a second plot type in the same graph)
    ref = Dataset(columns=[[300.0, 520.0, 760.0, 1002.0], [-400.0, -260.0, -560.0, -400.0]],
                  titles=["band position", "stick top"],
                  style={"label": "reference", "kind": "sticks", "color": "#555555",
                         "linewidth": 1.2, "baseline": -700.0, "y_offset": 0.0,
                         "tag": "ref.", "tag_x": 1180.0, "tag_dy": 50.0, "tag_size": 7.5,
                         "tag_ha": "center", "in_legend": False},
                  meta={"source": "typed in", "columns": ""})
    prj.add_dataset(ref)

    proj_path = os.path.join(ROOT, "examples", "pressure_series.sam")
    projectio.save_project(prj, proj_path)
    docs = os.path.join(ROOT, "docs")
    os.makedirs(docs, exist_ok=True)
    render.export_figure(prj, os.path.join(docs, "example.pdf"), "pdf")
    S["export"]["dpi"] = 300
    render.export_figure(prj, os.path.join(docs, "example.png"), "png")

    # The same data with a broken X axis (the 650-950 region left out)
    S["broken"].update(x_on=True, x_n=2, x1_min=150.0, x1_max=640.0,
                       x2_min=950.0, x2_max=1290.0, mark="double", gap=4.0)
    S["xaxis"].update(major_step=100.0, minor="2")
    for ds in prj.datasets:
        ds.style["tag_x"] = 1240.0
    S["export"]["dpi"] = 600
    broken_path = os.path.join(ROOT, "examples", "broken_axis.sam")
    projectio.save_project(prj, broken_path)
    S["export"]["dpi"] = 300
    render.export_figure(prj, os.path.join(docs, "example_broken.png"), "png")
    print("written:", proj_path, broken_path, "and the figures in docs/")


if __name__ == "__main__":
    main()
