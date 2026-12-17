"""CurveMole interoperability: reading CurveMole analysis exports (schema 3)
and the nested datasets they become.  The example export was written by
CurveMole 1.6.0 (examples/curvemole/raman_fits.zip)."""

import os
import shutil
import zipfile

import matplotlib
matplotlib.use("Agg")
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from samplot import curvemole as CM  # noqa: E402
from samplot import projectio, render  # noqa: E402
from samplot.model import Dataset, Project  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, os.pardir, "examples", "curvemole", "raman_fits.zip")


@pytest.fixture(scope="module")
def bundle():
    return CM.open_source(EXAMPLE)


@pytest.fixture
def folder(tmp_path):
    with zipfile.ZipFile(EXAMPLE) as z:
        z.extractall(tmp_path)
    return CM.find_manifest(str(tmp_path))


def everything(b, drawn=True):
    return {c.id: {key: drawn for key, *_ in CM.items(c)} for c in b.curves}


def test_read_the_example(bundle):
    b = bundle
    assert b.project == "Raman fits" and b.schema == 3 and not b.warnings
    assert [c.name for c in b.curves] == ["0.5 GPa", "4.0 GPa", "9.0 GPa"]
    c = b.curves[1]
    assert c.fit_current is True and c.state == "Fitted"
    assert len(c.obs["x"]) == 251 and np.count_nonzero(c.masked) == 2
    assert [k.name for k in c.components] == ["Background", "Band A", "Band B"]
    bg, a = c.components[0], c.components[1]
    assert bg.is_background and a.function == "Lorentzian"
    assert {p["name"] for p in a.params} == {"area", "center", "gamma"}
    assert any(d["quantity"] == "FWHM" for d in a.derived)
    assert c.grid is not None and len(c.grid["x"]) >= 650
    assert np.all(np.diff(c.grid["x"]) > 0)
    assert np.isfinite(a.grid_display).all()


def test_ways_to_open(folder, tmp_path):
    for p in (folder, os.path.join(folder, "manifest.json"),
              os.path.join(folder, "python", "curves.csv"), os.path.dirname(folder)):
        assert len(CM.open_source(p).curves) == 3
    with pytest.raises(CM.CurveMoleError):
        CM.open_source(str(tmp_path / "nothing_here.txt"))
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "data.txt").write_text("1 2\n3 4\n")
    with pytest.raises(CM.CurveMoleError):
        CM.open_source(str(plain / "data.txt"))


def test_fitproj_without_curvemole(tmp_path, monkeypatch):
    monkeypatch.setattr(CM, "find_curvemole", lambda: None)
    f = tmp_path / "x.fitproj"
    f.write_bytes(b"PK")
    with pytest.raises(CM.NeedCurveMole):
        CM.open_source(str(f))


def test_unsafe_zip_refused(tmp_path):
    z = tmp_path / "evil.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("../escape/manifest.json", "{}")
    with pytest.raises(CM.CurveMoleError):
        CM.open_source(str(z))
    assert not (tmp_path.parent / "escape").exists()


def test_optional_tables_may_be_missing(folder):
    for name in ("model_grid.csv", "model_grid_components.csv", "peaks.csv",
                 "fit_statistics.csv", "curves.csv"):
        os.remove(os.path.join(folder, "python", name))
    os.remove(os.path.join(folder, "fit_results.csv"))
    b = CM.read_bundle(folder)
    c = b.curves[0]
    assert len(b.curves) == 3 and c.grid is None and not c.components[0].params
    groups = CM.import_curves(b, everything(b))
    assert len(groups) == 3 and all(len(k) >= 4 for _, k in groups)


def test_not_an_export(tmp_path):
    (tmp_path / "manifest.json").write_text('{"schema_version": 3}')
    with pytest.raises(CM.CurveMoleError):
        CM.read_bundle(str(tmp_path))
    (tmp_path / "manifest.json").write_text("not json")
    with pytest.raises(CM.CurveMoleError):
        CM.read_bundle(str(tmp_path))


def test_datasets(bundle):
    groups = CM.import_curves(bundle, everything(bundle), {"dense": True, "hide_masked": True})
    data, kids = groups[1]
    roles = [k.meta["curvemole"]["role"] for k in kids]
    assert roles == ["fit", "band", "component", "component", "component", "masked",
                     "residual"]
    # the data: all the observation columns, the excluded points hidden
    assert data.titles[data.xcol] == "x" and data.titles[data.ycol] == "y"
    assert data.titles[data.ecol] == "sigma_y"
    assert len(data.excluded) == 2 and "masked" in data.titles
    fit = kids[0]
    assert fit.nrows >= 650 and np.all(np.diff(fit.x) > 0)          # dense grid
    band = kids[1]
    assert band.style["kind"] == "band" and band.yerr is not None
    assert np.allclose(band.y - band.yerr, band.columns[3], equal_nan=True)
    comp = kids[3]
    assert comp.meta["curvemole"]["component"] == "Band A"
    assert comp.meta["curvemole"]["parameters"][0]["name"] == "area"
    masked = kids[5]
    assert masked.nrows == 2 and masked.style["marker"] == "x"
    # several curves: one legend line per curve
    assert data.style["in_legend"] and not any(k.style["in_legend"] for k in kids)
    # only what was chosen, drawn as chosen
    sel = {bundle.curves[0].id: {"data": True, "fit": False}}
    (d, k), = CM.import_curves(bundle, sel)
    assert len(k) == 1 and not k[0].style["visible"]


def test_groups_in_a_project(bundle, tmp_path):
    p = Project()
    for parent, kids in CM.import_curves(bundle, everything(bundle)):
        p.add_dataset(parent, relink=False)
        for k in kids:
            k.parent = parent.id
            p.add_dataset(k, relink=False)
    p.relink()
    tops = [d for d in p.datasets if not d.parent]
    assert len(tops) == 3
    a = tops[0]
    fit = p.children(a.id)[0]
    y0 = fit.plot_y().copy()
    a.style.update(y_offset=100.0, y_scale=2.0)            # the group follows its data
    assert np.allclose(fit.plot_y(), y0 * 2 + 100, equal_nan=True)
    fit.style["y_offset"] = 5.0                            # its own offset adds
    assert np.allclose(fit.plot_y(), (y0 + 5) * 2 + 100, equal_nan=True)
    # save and read back: nesting, CurveMole records and order are kept
    path = tmp_path / "cm.sam"
    projectio.save_project(p, str(path))
    text = path.read_text()
    assert "parent = " in text and "curvemole = {" in text
    q, warnings = projectio.load_project(str(path))
    assert not warnings
    assert [d.label for d in q.datasets] == [d.label for d in p.datasets]
    assert [bool(d.parent) for d in q.datasets] == [bool(d.parent) for d in p.datasets]
    qa = q.datasets[0]
    assert q.children(qa.id)[0].meta["curvemole"]["role"] == "fit"
    assert np.allclose(q.children(qa.id)[0].plot_y(), fit.plot_y(), equal_nan=True)
    # moving, cloning and unloading act on whole groups
    n = len(p.datasets)
    p.move([tops[0].id], 1)
    assert p.datasets[0] is tops[1] and p.children(tops[0].id)[0].parent == tops[0].id
    new = p.duplicate([tops[2].id])
    assert len(p.datasets) == n + 1 + len(p.children(tops[2].id))
    assert len(p.children(new[0])) == len(p.children(tops[2].id))
    p.remove([tops[0].id])
    assert all(d.parent != tops[0].id for d in p.datasets) and p.get(tops[0].id) is None
    # drawing, including the confidence band
    for d in p.datasets:
        d.style["visible"] = True
    fig = Figure(figsize=(5, 4))
    render.render(p, fig)
    FigureCanvasAgg(fig).draw()


def test_broken_nesting_is_repaired():
    p = Project()
    a = p.add_dataset(Dataset([1, 2], [1, 2]))
    b = p.add_dataset(Dataset([1, 2], [3, 4], parent=a.id))
    c = p.add_dataset(Dataset([1, 2], [5, 6], parent=b.id))      # too deep: under a
    d = p.add_dataset(Dataset([1, 2], [7, 8], parent=999))       # missing parent
    p.relink()
    assert c.parent == a.id and d.parent is None and b.parent == a.id
    e = p.add_dataset(Dataset([1, 2], [1, 1]))
    e.parent = e.id                                             # itself
    p.relink()
    assert e.parent is None


def test_project_with_a_missing_parent(tmp_path):
    p = Project()
    a = p.add_dataset(Dataset([1, 2], [1, 2]))
    p.add_dataset(Dataset([1, 2], [3, 4], parent=a.id))
    text = projectio.project_to_text(p).replace(f"parent = {a.id}", "parent = 77")
    q, warnings = projectio.project_from_text(text)
    assert any("parent" in w for w in warnings) and all(not d.parent for d in q.datasets)


def test_curvemole_program_lookup(monkeypatch, tmp_path):
    monkeypatch.setenv("SAMPLOT_CURVEMOLE", "/opt/cm/CurveMole.AppImage --flag")
    assert CM.find_curvemole() == ["/opt/cm/CurveMole.AppImage", "--flag"]
    monkeypatch.delenv("SAMPLOT_CURVEMOLE")
    monkeypatch.setattr(CM, "CONFIG", str(tmp_path / "cm.json"))
    prog = tmp_path / "CurveMole.AppImage"
    prog.write_text("")
    CM.save_program(str(prog))
    assert CM.find_curvemole() == [str(prog)]


@pytest.mark.skipif(not shutil.which("curvemole") and not os.environ.get("SAMPLOT_CURVEMOLE"),
                    reason="CurveMole is not installed")
def test_fitproj_through_curvemole():
    b = CM.open_source(os.path.join(os.path.dirname(EXAMPLE), "raman_fits.fitproj"))
    assert [c.name for c in b.curves] == ["0.5 GPa", "4.0 GPa", "9.0 GPa"]


def test_thin_lines_by_default(bundle):
    """Every dataset starts as a 1 pt line, CurveMole ones too; the excluded
    points (crosses) are imported but not drawn at first."""
    from samplot.model import Dataset
    assert Dataset(columns=[[1, 2], [3, 4]]).style["kind"] == "line"
    assert Dataset(columns=[[1, 2], [3, 4]]).style["linewidth"] == 1.0
    curve = bundle.curves[1]
    drawn = {key: d for key, _, _, _, d in CM.items(curve)}
    assert drawn["masked"] is False and drawn["residual"] is False
    sel = {curve.id: {key: True for key in drawn}}
    (data, kids), = CM.import_curves(bundle, sel)
    for ds in [data] + kids:
        role = ds.meta["curvemole"]["role"]
        if role == "band":
            continue
        if role == "masked":
            assert ds.style["kind"] == "scatter"
            continue
        assert ds.style["kind"] == "line" and ds.style["linewidth"] == 1.0, role
