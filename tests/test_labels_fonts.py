"""Waterfall labels (each legend label beside its curve) and the single font
used for the whole graph."""

import os

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from samplot import projectio, render  # noqa: E402
from samplot.model import Dataset, Project  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, os.pardir, "examples", "pressure_series.sam")


def waterfall(n=4, step=10.0):
    p = Project()
    x = np.linspace(0, 100, 201)
    for i in range(n):
        y = np.exp(-((x - 30 - 5 * i) / 4) ** 2) + 0.01 * i
        p.add_dataset(Dataset(columns=[x, y], titles=["x", "y"],
                              style={"label": f"curve {i}", "y_offset": step * i}))
    p.settings["legend"].update(show=True, waterfall=True)
    return p


def draw(p):
    fig = Figure(figsize=(6, 4), dpi=100)
    res = render.render(p, fig)
    fig.canvas.draw()
    return res


def anchors(res):
    return [t.anchor() for t in res.labels]


def test_labels_instead_of_the_legend():
    p = waterfall()
    p.datasets[2].style["in_legend"] = False         # not in the legend: no label
    p.datasets[3].style["visible"] = False           # not drawn: no label
    res = draw(p)
    assert res.legend is None
    assert [t.get_text() for t in res.labels] == ["curve 0", "curve 1"]
    p.settings["legend"]["waterfall"] = False
    res = draw(p)
    assert res.legend is not None and res.labels == []
    p.settings["legend"].update(waterfall=True, show=False)
    res = draw(p)
    assert res.legend is None and res.labels == []


def test_labels_follow_the_separation():
    p = waterfall()
    a = anchors(draw(p))
    assert all(v is not None for v in a)
    assert np.allclose(np.diff(a), 10.0, atol=0.02)   # spaced like the curves
    for i, ds in enumerate(p.datasets):
        ds.style["y_offset"] = 25.0 * i
    b = anchors(draw(p))
    assert np.allclose(np.diff(b), 25.0, atol=0.02)
    # a fixed distance from the graph, in points, whatever the separation
    res = draw(p)
    t = res.labels[1]
    ax = t.axes
    bb = t.get_window_extent()
    y_curve = ax.transData.transform((0, t.anchor()))[1]
    assert abs(bb.x1 - (ax.bbox.x1 - 4.0 * 100 / 72)) < 1.0    # default: ends 4 pt inside
    assert abs(0.5 * (bb.y0 + bb.y1) - y_curve - 7.0 * 100 / 72) < 1.0   # 7 pt above


def test_offsets_level_and_alignment():
    p = waterfall()
    L = p.settings["legend"]
    L.update(waterfall_dx=15.0, waterfall_dy=12.0)
    res = draw(p)
    t = res.labels[0]
    bb, ax = t.get_window_extent(), t.axes
    assert t.get_ha() == "right" and abs(bb.x1 - (ax.bbox.x1 - 15 * 100 / 72)) < 1.0
    y_curve = ax.transData.transform((0, t.anchor()))[1]
    assert abs(0.5 * (bb.y0 + bb.y1) - y_curve - 12 * 100 / 72) < 1.0
    L["waterfall_level"] = "max"
    res = draw(p)
    assert np.allclose(anchors(res), [1.0 + 10 * i + 0.01 * i for i in range(4)], atol=0.01)
    L["waterfall_level"] = "min"
    res = draw(p)
    assert np.allclose(anchors(res), [10 * i + 0.01 * i for i in range(4)], atol=0.01)


def test_always_inside_the_frame():
    p = waterfall()
    L = p.settings["legend"]
    for dx, dy in ((-50.0, 0.0), (0.0, 300.0), (4.0, -300.0)):
        L.update(waterfall_dx=dx, waterfall_dy=dy)
        res = draw(p)
        for t in res.labels:
            bb, ab = t.get_window_extent(), t.axes.bbox
            assert ab.x0 <= bb.x0 and bb.x1 <= ab.x1 + 0.5
            assert ab.y0 <= bb.y0 and bb.y1 <= ab.y1 + 0.5


def test_hidden_out_of_view_and_colour():
    p = waterfall()
    p.settings["yaxis"].update(min=-1.0, max=15.0)   # curves 2 and 3 are above the range
    p.settings["legend"]["color_by_line"] = True
    res = draw(p)
    a = anchors(res)
    assert a[0] is not None and a[1] is not None and a[2] is None and a[3] is None
    assert res.labels[1].get_color() == p.datasets[1].style["color"]
    p.settings["xaxis"].update(min=200.0, max=300.0)  # no curve there
    res = draw(p)
    assert all(v is None for v in anchors(res))


def test_broken_y_axis():
    p = waterfall()
    p.settings["broken"].update(y_on=True, y_break1_from=12.0, y_break1_to=18.0)
    res = draw(p)
    hosts = [t.axes for t in res.labels]
    right = [row[-1] for row in res.pieces]
    assert all(h in right for h in hosts)
    assert hosts[0] is res.pieces[-1][-1] and hosts[3] is res.pieces[0][-1]


def test_math_and_bad_math_in_labels():
    p = waterfall(2)
    p.datasets[0].style["label"] = r"$\Delta\nu$ (cm$^{-1}$)"
    p.datasets[1].style["label"] = "$\\frac{$"
    res = draw(p)
    assert len(res.labels) == 2 and not res.labels[1].get_parse_math()


def test_one_font_everywhere():
    p = waterfall(2)
    p.settings["xlabel"]["text"] = r"$\nu$ (cm$^{-1}$)"
    render.apply_rc(p.settings)
    rc = matplotlib.rcParams
    fam, note = render.resolve_font("Arial")
    assert rc["font.family"] == [fam] and rc["mathtext.fontset"] == "custom"
    assert rc["mathtext.rm"] == fam and rc["mathtext.it"] == fam + ":italic"
    assert rc["mathtext.default"] == "regular"         # math letters upright, as the text
    p.settings["fonts"]["math_italic"] = True
    render.apply_rc(p.settings)
    assert rc["mathtext.default"] == "it"
    res = draw(p)
    texts = [res.ax.xaxis.label] + res.labels + res.ax.get_xticklabels()
    assert {t.get_fontfamily()[0] for t in texts} == {fam}


def test_font_resolution():
    assert render.resolve_font("DejaVu Sans") == ("DejaVu Sans", None)
    fam, note = render.resolve_font("No Such Font 123")
    assert fam == "DejaVu Sans" and "not installed" in note
    fam, note = render.resolve_font("Arial")
    if note:                                           # Arial not installed here
        assert fam in render.FONT_TWINS["arial"] + ["DejaVu Sans"]


def test_old_fonts_migrated(tmp_path):
    text = open(EXAMPLE).read()
    text = text.replace("[fonts]\n", '[fonts]\nmathtext = "cm"\n', 1)
    text = text.replace("[title]\n", '[title]\nfamily = "Times New Roman"\n', 1)
    text = text.replace("[legend]\n", '[legend]\nfamily = ""\n', 1)
    path = tmp_path / "old.sam"
    path.write_text(text)
    prj, warnings = projectio.load_project(str(path))
    assert "family" not in prj.settings["title"] and "mathtext" not in prj.settings["fonts"]
    assert any("one font" in w and "Times New Roman" in w for w in warnings)
    assert not any("unknown setting" in w for w in warnings)


def test_saved_with_the_project(tmp_path):
    p = waterfall(2)
    p.settings["legend"].update(waterfall_dx=3.5, waterfall_dy=-7.0, waterfall_level="max")
    p.settings["fonts"].update(family="Liberation Sans", math_italic=True)
    path = str(tmp_path / "w.sam")
    projectio.save_project(p, path)
    q, warnings = projectio.load_project(path)
    assert not warnings
    L = q.settings["legend"]
    assert (L["waterfall"], L["waterfall_dx"], L["waterfall_dy"], L["waterfall_level"]) == \
        (True, 3.5, -7.0, "max")
    assert q.settings["fonts"]["family"] == "Liberation Sans" and q.settings["fonts"]["math_italic"]


def test_example_uses_labels(tmp_path):
    prj, warnings = projectio.load_project(EXAMPLE)
    assert prj.settings["legend"]["waterfall"]
    res = draw(prj)
    assert len(res.labels) == 7 and all(v is not None for v in anchors(res))
    out = str(tmp_path / "e.pdf")
    render.export_figure(prj, out, "pdf")
    assert os.path.getsize(out) > 1000


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_labels_with_bad_values(bad):
    p = waterfall(2)
    ds = p.datasets[0]
    p.datasets[0] = Dataset(columns=[ds.x, np.full(len(ds.x), bad)], titles=["x", "y"],
                            style=ds.style, ds_id=ds.id)
    res = draw(p)
    assert res.labels[0].anchor() is None and res.labels[1].anchor() is not None


def _font_with_pclt(tmp_path):
    """Liberation Sans with a PCLT table, as Arial and Times New Roman have."""
    ttlib = pytest.importorskip("fontTools.ttLib")
    import struct
    src = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    if not os.path.exists(src):
        pytest.skip("Liberation Sans not installed")
    f = ttlib.TTFont(src)
    t = ttlib.newTable("PCLT")
    t.data = struct.pack(">IIHHHHHH16s8s6sbbBB", 0x00010000, 0, 1139, 1062, 0, 4, 1467, 0,
                         b"PCLTTest        ", b"\xff" * 7 + b"\xfe", b"PCLTST", 0, 0, 0, 0)
    f["PCLT"] = t
    for rec in f["name"].names:
        if rec.nameID in (1, 4, 16):
            rec.string = "Samplot Pclt Test"
    path = str(tmp_path / "pclt.ttf")
    f.save(path)
    from matplotlib import font_manager
    font_manager.fontManager.addfont(path)
    return "Samplot Pclt Test"


@pytest.mark.parametrize("pclt", [False, True])
def test_superscript_where_latex_puts_it(tmp_path, pclt):
    """cm$^{-1}$: the exponent is raised about 0.37 em, as in LaTeX, also with
    fonts that have a PCLT table (Arial): older matplotlib put it twice as high."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import MathTextParser
    fam = _font_with_pclt(tmp_path) if pclt else render.resolve_font("Arial")[0]
    p = Project()
    p.settings["fonts"]["family"] = fam
    render.apply_rc(p.settings)
    g = MathTextParser("path").parse(r"cm$^{-1}$", dpi=72,
                                     prop=FontProperties(family=fam, size=12)).glyphs
    shift = (g[2][-1] - g[0][-1]) / 12.0
    assert 0.3 < shift < 0.45


def test_bold_categories():
    p = waterfall(3)
    S = p.settings
    S["title"]["text"] = "T"
    S["xlabel"]["text"] = "Values (cm$^{-1}$)"
    for sec in ("title", "xlabel", "ylabel", "xaxis", "yaxis"):
        S[sec]["bold"] = True
    res = draw(p)
    ax = res.ax
    assert ax.title.get_fontweight() in ("bold", 700)
    assert ax.xaxis.label.get_fontweight() in ("bold", 700)
    ax.set_xlim(-500, 500)                     # more ticks: they are bold too
    ax.figure.canvas.draw()
    labels = [t for t in ax.get_xticklabels() + ax.get_yticklabels() if t.get_text()]
    assert len(labels) > 5 and all(t.get_fontweight() in ("bold", 700) for t in labels)
    assert all(t.get_fontweight() in ("normal", 400) for t in res.labels)
    S["legend"]["bold"] = True
    res = draw(p)
    assert all(t.get_fontweight() in ("bold", 700) for t in res.labels)
    S["legend"]["waterfall"] = False
    res = draw(p)
    assert all(t.get_fontweight() in ("bold", 700) for t in res.legend.get_texts())
    S["xaxis"]["bold"] = False
    res = draw(p)
    assert all(t.get_fontweight() in ("normal", 400) for t in res.ax.get_xticklabels())


def test_old_weight_becomes_bold():
    S = {"title": {"weight": "bold"}, "xlabel": {"weight": "normal"},
         "ylabel": {"weight": "semibold"}}
    projectio.migrate_settings(S)
    assert S == {"title": {"bold": True}, "xlabel": {"bold": False}, "ylabel": {"bold": True}}
