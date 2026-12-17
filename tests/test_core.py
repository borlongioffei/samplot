# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""Tests that need no display: parsing, project files, rendering, export."""
import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from samplot import dataio, projectio, render  # noqa: E402
from samplot import defaults as D  # noqa: E402
from samplot.model import Dataset, Project  # noqa: E402


@pytest.mark.parametrize("text, ncols, first", [
    ("# c\nx\ty\n1\t2\n3\t4\n", 2, [1, 2]),
    ("a;b;c\n1,5;2,5;0,1\n3,5;4,5;0,2\n", 3, [1.5, 2.5, 0.1]),
    ("header line\n1 2\n3 4\n5 6\n", 2, [1, 2]),
    ("x,y\n1.0,2e3\n2.0,1.0D+03\n", 2, [1, 2000]),
])
def test_parse(text, ncols, first):
    t = dataio.parse_text(text)
    assert t.ncols == ncols
    assert np.allclose(t.data[0], first)


def make_project():
    p = Project()
    x = np.linspace(1, 100, 200)
    y = np.sin(x / 7) * 10 + 20
    for kind, _ in D.KINDS:
        p.add_dataset(Dataset(x, y, np.full_like(y, 0.5),
                              style={"kind": kind, "label": kind, "tag": kind}))
    p.datasets[2].style.update(x_offset=1.5, y_offset=-3.25, y_scale=0.5)
    p.settings["xlabel"]["text"] = r"Raman shift (cm$^{-1}$)"
    return p


def test_project_roundtrip():
    p = make_project()
    q, warnings = projectio.project_from_text(projectio.project_to_text(p))
    assert not warnings
    assert q.settings == p.settings
    for a, b in zip(p.datasets, q.datasets):
        assert np.array_equal(a.x, b.x) and np.array_equal(a.y, b.y)
        assert np.array_equal(a.yerr, b.yerr)
        assert a.style == b.style


@pytest.mark.parametrize("scale", ["linear", "log", "symlog"])
@pytest.mark.parametrize("layout", ["tight", "constrained", "manual"])
def test_render(scale, layout):
    p = make_project()
    p.settings["xaxis"]["scale"] = scale
    p.settings["figure"]["layout"] = layout
    p.settings["legend"]["loc"] = "outside right"
    fig = Figure()
    res = render.render(p, fig)
    FigureCanvasAgg(fig).draw()
    assert len(res.artists) == len(p.datasets)


def test_pdf_export_size_and_fonts(tmp_path):
    p = make_project()
    p.settings["figure"].update(width_cm=8.5, height_cm=6.0)
    out = tmp_path / "f.pdf"
    render.export_figure(p, str(out), "pdf")
    data = out.read_bytes()
    assert b"/FontFile2" in data              # embedded TrueType, no Type 3
    assert b"/Type3" not in data
    box = [float(v) for v in data.split(b"/MediaBox [")[1].split(b"]")[0].split()]
    assert abs(box[2] - 8.5 / 2.54 * 72) < 0.01 and abs(box[3] - 6.0 / 2.54 * 72) < 0.01


# ---------------------------------------------------------------- 0.2 features
from samplot.sheet import evaluate  # noqa: E402


def test_parse_options_and_status():
    text = "instrument X\n# x;y\n1;2,5\n3;4,5\n9 9 9\n"
    t = dataio.parse_text(text, {"sep": "semicolon", "decimal": "comma"})
    assert t.nrows == 2 and np.allclose(t.data[1], [3, 4.5])
    assert t.status == ["text", "header", "data", "data", "text"]
    assert t.names == ["x", "y"]
    t = dataio.parse_text(text, {"sep": "semicolon", "decimal": "comma", "skip": 3})
    assert t.nrows == 1 and t.status[:3] == ["skipped"] * 3
    with pytest.raises(ValueError):
        dataio.parse_text(text, {"sep": "comma", "decimal": "comma"})


def test_dataset_table_editing():
    ds = Dataset(columns=[np.arange(5.0), np.arange(5.0) ** 2], titles=["t", "v"])
    assert ds.names == ["A", "B"] and ds.xcol == 0 and ds.ycol == 1
    k = ds.add_column(ds.columns[1] * 2, "w")
    assert ds.names[k] == "C" and np.allclose(ds.columns[k], [0, 2, 8, 18, 32])
    ds.ycol = k
    ds.excluded = (1, 3)
    ds.delete_rows([0, 1])
    assert ds.nrows == 3 and ds.excluded == (1,)            # row 3 -> 1, row 1 deleted
    ds.delete_column(0)                                    # the X column
    assert ds.xcol == -1 and ds.names == ["B", "C"] and ds.ycol == 1
    old = ds.columns[0]
    c = ds.clone()
    c.set_cell(0, 0, 99.0)
    assert ds.columns[0][0] != 99.0 and old is ds.columns[0]  # copies share, edits do not


def test_formulas():
    ds = Dataset(columns=[np.array([1.0, 2.0, 4.0]), np.array([1.0, 4.0, 16.0])],
                 titles=["x", "signal"])
    assert np.allclose(evaluate(ds, 'sqrt(col("B"))'), [1, 2, 4])
    assert np.allclose(evaluate(ds, 'col("signal") / max(B) + i'), [1.0625, 2.25, 4])
    assert np.allclose(evaluate(ds, "m = mean(A)\nA - m"), [-4 / 3, -1 / 3, 5 / 3])
    assert np.allclose(evaluate(ds, "3"), [3, 3, 3])
    d = evaluate(ds, "diff(A)")
    assert np.allclose(d[:2], [1, 2]) and np.isnan(d[2])
    with pytest.raises(NameError):
        evaluate(ds, 'col("nope")')


def test_project_roundtrip_tables():
    p = Project()
    ds = Dataset(columns=[np.arange(4.0), np.arange(4.0) * 3, np.ones(4)],
                 titles=["a", "b", ""], xcol=0, ycol=2, ecol=1, excluded=[2])
    ds.formulas["C"] = "ones(n)"
    ds.meta["columns"] = "x=1 y=3"
    p.add_dataset(ds)
    q, warnings = projectio.project_from_text(projectio.project_to_text(p))
    d = q.datasets[0]
    assert not warnings
    assert d.names == ["A", "B", "C"] and d.titles == ["a", "b", ""]
    assert (d.xcol, d.ycol, d.ecol) == (0, 2, 1) and d.excluded == (2,)
    assert d.formulas == {"C": "ones(n)"} and d.meta["columns"] == "x=1 y=3"
    assert all(np.array_equal(a, b) for a, b in zip(ds.columns, d.columns))


@pytest.mark.parametrize("xb, yb", [(True, False), (False, True), (True, True)])
def test_broken_axes(xb, yb):
    p = make_project()
    B = p.settings["broken"]
    B.update(x_on=xb, x_break1_from=40.0, x_break1_to=60.0,
             y_on=yb, y_break1_from=20.0, y_break1_to=25.0, mark="double")
    fig = Figure(figsize=(4, 3))
    res = render.render(p, fig, highlight=[p.datasets[0].id])
    FigureCanvasAgg(fig).draw()
    assert res.broken and len(res.axes) == (2 if xb else 1) * (2 if yb else 1)
    assert res.legend is not None


def test_breaks_make_pieces():
    p = make_project()
    p.settings["xaxis"].update(min=0.0, max=100.0)
    B = p.settings["broken"]
    B.update(x_on=True, x_break1_from=70.0, x_break1_to=80.0,       # given in any order
             x_break2_from=20.0, x_break2_to=10.0, x_break3_from=45.0, x_break3_to=50.0)
    assert render.segments(p, "x") == [(0.0, 10.0), (20.0, 45.0), (50.0, 70.0), (80.0, 100.0)]
    fig = Figure(figsize=(6, 3))
    res = render.render(p, fig)
    FigureCanvasAgg(fig).draw()
    assert len(res.axes) == 4 and res.axes[0].get_xlim() == (0.0, 10.0)
    # reversed axis: the pieces go from high to low, left to right
    p.settings["xaxis"]["invert"] = True
    res = render.render(p, fig)
    assert res.axes[0].get_xlim() == (100.0, 80.0) and res.axes[-1].get_xlim() == (10.0, 0.0)
    # overlapping breaks become one; breaks outside the range are noted
    B.update(x_break1_from=10.0, x_break1_to=30.0, x_break2_from=25.0, x_break2_to=40.0,
             x_break3_from=150.0, x_break3_to=160.0)
    notes = []
    assert render.segments(p, "x", notes) == [(0.0, 10.0), (40.0, 100.0)]
    assert any("outside" in n for n in notes)
    # incomplete or empty: not broken, with a note
    B.update(x_break1_from=10.0, x_break1_to=None, x_break2_from=None, x_break2_to=None,
             x_break3_from=None, x_break3_to=None)
    notes = []
    assert render.segments(p, "x", notes) is None and notes


def test_breaks_with_automatic_range():
    p = make_project()                       # x from 1 to 100 (+ offset 1.5), no range set
    B = p.settings["broken"]
    B.update(x_on=True, x_break1_from=40.0, x_break1_to=60.0)
    segs = render.segments(p, "x")
    assert len(segs) == 2 and segs[0][1] == 40.0 and segs[1][0] == 60.0
    assert segs[0][0] < 1.0 and segs[1][1] > 101.5          # data range plus the margin


def test_old_broken_axis_is_converted():
    text = """[samplot]
format_version = 2
[xaxis]
min = null
max = null
[broken]
x_on = true
x_n = 3
x1_min = 150.0
x1_max = 640.0
x2_min = 950.0
x2_max = 1100.0
x3_min = 1200.0
x3_max = 1290.0
y_on = false
y_n = 2
y1_min = null
y1_max = null
[dataset]
label = "a"
[data]
150 1
1290 2
"""
    q, warnings = projectio.project_from_text(text)
    B, X = q.settings["broken"], q.settings["xaxis"]
    assert (X["min"], X["max"]) == (150.0, 1290.0)
    assert (B["x_break1_from"], B["x_break1_to"]) == (640.0, 950.0)
    assert (B["x_break2_from"], B["x_break2_to"]) == (1100.0, 1200.0)
    assert B["x_break3_from"] is None and B["y_on"] is False
    assert not any("unknown" in w for w in warnings)
    assert render.segments(q, "x") == [(150.0, 640.0), (950.0, 1100.0), (1200.0, 1290.0)]


# ---------------------------------------------------------------- robustness
BAD_PROJECT = """[samplot]
format_version = 2
[figure]
width_cm = "wide"
layout = "diagonal"
facecolor = "notacolor"
[legend]
size = 1e9
ncols = 2.5
[view]
zoom = 99
[dataset]
label = 12
kind = "bars"
linewidth = -3
excluded = [1, "two"]
x_col = 9
[data]
1 2 3
4 5
6 7 8
"""


def test_damaged_project_is_repaired():
    p, warnings = projectio.project_from_text(BAD_PROJECT)
    S, ds = p.settings, p.datasets[0]
    assert S["figure"]["width_cm"] == D.DEFAULT_SETTINGS["figure"]["width_cm"]
    assert S["figure"]["layout"] == "tight" and S["legend"]["size"] == 10.0
    assert S["legend"]["ncols"] == 1 and S["view"]["zoom"] == "fit"
    assert ds.style["kind"] == "line" and ds.style["label"] == "12"
    assert ds.style["linewidth"] == D.DEFAULT_STYLE["linewidth"] and ds.excluded == ()
    assert ds.ncols == 3 and ds.nrows == 2 and ds.xcol == 0     # incomplete row dropped
    assert len(warnings) >= 8
    with pytest.raises(ValueError):
        projectio.project_from_text("1 2\n3 4\n")


def test_one_column_dataset_roundtrip():
    p = Project()
    p.add_dataset(Dataset(columns=[np.array([3.0, 1.0, 2.0])], xcol=-1, ycol=0))
    q, w = projectio.project_from_text(projectio.project_to_text(p))
    assert not w and q.datasets[0].ncols == 1 and q.datasets[0].xcol == -1


def test_drawing_survives_bad_input():
    p = make_project()
    p.settings["title"]["text"] = r"$\frac{a$"
    p.settings["legend"]["title"] = "$x^{$"
    p.datasets[0].style.update(label=r"$\nosuchcommand$", tag="$$$", x_offset=1e12)
    p.settings["figure"].update(layout="manual", left=0.9, right=0.1)
    big = Dataset(columns=[np.array([1.0, 2.0, 3.0]), np.array([1.0, np.inf, 1e308])])
    p.add_dataset(big)
    fig = Figure()
    res = render.render(p, fig)
    FigureCanvasAgg(fig).draw()
    assert any("math" in n for n in res.notes) and any("margins" in n for n in res.notes)


def test_formula_results_checked():
    ds = Dataset(columns=[np.arange(4.0), np.arange(4.0)])
    for bad in ("[[1, 2], [3, 4]]", "sqrt(-1 + 0j)", '"text"', '__import__("os")', "x = 1"):
        with pytest.raises(Exception):
            evaluate(ds, bad)


def test_input_validation():
    from samplot import schema
    f = schema.field_for("figure.width_cm")
    assert schema.check(f, 8.5, "figure.width_cm") == 8.5
    for bad in (0.0, 500.0, float("nan"), float("inf"), "8"):
        with pytest.raises(ValueError):
            schema.check(f, bad, "figure.width_cm")
    with pytest.raises(ValueError):
        schema.check(schema.field_for("ds.linewidth"), 1e9, "ds.linewidth")


def test_tags_outside_the_range_are_hidden():
    """Zooming in must not leave tags floating beside the graph or break the margins."""
    import warnings
    p = Project()
    x = np.linspace(100, 1000, 500)
    for k in range(4):
        p.add_dataset(Dataset(x, np.exp(-((x - 500) / 20) ** 2) * 100 + 10,
                              style={"label": f"c{k}", "tag": f"curve {k}", "y_offset": 150.0 * k}))
    p.settings["xaxis"].update(min=400.0, max=600.0)
    p.settings["yaxis"].update(min=100.0, max=290.0)      # only curve 1 is in view
    fig = Figure()
    FigureCanvasAgg(fig)
    with warnings.catch_warnings():
        warnings.simplefilter("error")                    # no "tight layout not applied"
        res = render.render(p, fig)
        fig.canvas.draw()
    tags = [t for t in res.ax.texts if isinstance(t, render.SafeText)]
    assert len(tags) == 4
    assert [t._hidden() for t in tags] == [True, True, True, True]   # tags at x = 1000
    p.settings["xaxis"].update(min=None, max=None)
    res = render.render(p, fig)
    fig.canvas.draw()
    tags = [t for t in res.ax.texts if isinstance(t, render.SafeText)]
    assert [t._hidden() for t in tags] == [True, False, True, True]
