"""Tab "Move data points": the mouse deletes or moves single points only while
the tab is open.  Colour picker and marker pictures.  Needs a display (run
under xvfb-run on a headless machine)."""

import os

import numpy as np
import pytest

tk = pytest.importorskip("tkinter")

pytestmark = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display")

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, os.pardir, "examples", "pressure_series.sam")


@pytest.fixture
def app(tmp_path, monkeypatch):
    from samplot import app as A
    monkeypatch.setattr(A, "LAYOUT_FILE", str(tmp_path / "layout.json"))
    monkeypatch.setattr(A, "STYLE_FILE", str(tmp_path / "default_style.sam"))
    root = tk.Tk(className="samplot")
    root.geometry("1200x760+0+0")
    a = A.App(root, [EXAMPLE])
    settle(a)
    yield a
    a.modified = False
    try:
        root.destroy()
    except tk.TclError:
        pass


def settle(app, n=5):
    for _ in range(n):
        app.root.update_idletasks()
        app.root.update()


def pixel(app, ds, row):
    """Canvas pixel of a raw row of a dataset."""
    k = list(ds.kept_index()).index(row)
    X, Y = app.result.ax.transData.transform((ds.plot_x()[k], ds.plot_y()[k]))
    r = app.fig.bbox.width / app.cw.winfo_width()
    return int(round(X / r)), int(round(app.cw.winfo_height() - Y / r))


def double_click(app, x, y):
    for _ in range(2):
        app.cw.event_generate("<ButtonPress-1>", x=x, y=y)
        app.cw.event_generate("<ButtonRelease-1>", x=x, y=y)
    settle(app)


def drag(app, x, y, dx, dy, steps=5):
    app.cw.event_generate("<ButtonPress-1>", x=x, y=y)
    for j in range(1, steps + 1):
        app.cw.event_generate("<B1-Motion>", x=x + dx * j // steps, y=y + dy * j // steps)
        settle(app, 1)
    app.cw.event_generate("<ButtonRelease-1>", x=x + dx, y=y + dy)
    settle(app)


def select(app, label):
    ds = [d for d in app.project.datasets if d.label == label][0]
    app.tree.selection_set(str(ds.id))
    settle(app)
    return ds.id


def test_delete_only_in_its_tab(app):
    from samplot.app import POINTS_TAB
    i = select(app, "3.1 GPa")
    app.points_var.set("kill")
    settle(app)
    assert app.tabs.current() == POINTS_TAB            # choosing Delete opens the tab
    app.show_tab("Axes")
    settle(app)
    assert app.points_mode() == "off"
    double_click(app, *pixel(app, app.project.get(i), 300))
    assert app.project.get(i).excluded == ()
    app.show_tab(POINTS_TAB)
    settle(app)
    double_click(app, *pixel(app, app.project.get(i), 300))
    assert app.project.get(i).excluded == (300,)


@pytest.mark.parametrize("how", ["y", "x", "xy"])
def test_move_point(app, how):
    from samplot.app import POINTS_TAB
    i = select(app, "3.1 GPa")
    app.show_tab(POINTS_TAB)
    app.points_var.set("move")
    app.move_dir_var.set(how)
    settle(app)
    ds = app.project.get(i)
    xs, ys = ds.x.copy(), ds.y.copy()
    drag(app, *pixel(app, ds, 400), 20, -30)
    ds = app.project.get(i)
    # the dots are denser than the pixels: the one grabbed is 400 or a neighbour
    rows = np.flatnonzero((ds.x != xs) | (ds.y != ys))
    assert len(rows) == 1 and abs(rows[0] - 400) <= 2   # only that point moved
    r = rows[0]
    assert (ds.x[r] != xs[r]) == (how in ("x", "xy"))
    assert (ds.y[r] != ys[r]) == (how in ("y", "xy"))
    app.undo()
    settle(app)
    ds = app.project.get(i)
    assert np.array_equal(ds.y, ys) and np.array_equal(ds.x, xs)


def test_click_without_drag_changes_nothing(app):
    from samplot.app import POINTS_TAB
    i = select(app, "3.1 GPa")
    app.show_tab(POINTS_TAB)
    app.points_var.set("move")
    settle(app)
    before = app.project.get(i).y.copy()
    drag(app, *pixel(app, app.project.get(i), 500), 1, 0)
    assert np.array_equal(app.project.get(i).y, before)


def test_colour_codes_and_marker_pictures(app):
    from samplot.colorpick import marker_icons, remember, RECENT, to_hex
    from samplot import defaults as D
    assert to_hex("tab:blue") == "#1f77b4" and to_hex("C0") == "#1f77b4"
    assert to_hex("0.5") == "#808080" and to_hex("nonsense") is None and to_hex(None) is None
    remember("red")
    assert RECENT[0] == "#ff0000"
    icons = marker_icons(app.root, [m for m, _ in D.MARKERS])
    assert all(icons[m].width() == 18 for m, _ in D.MARKERS)
    fw = app.tabs.tabs_by_name["Curves"].fields["ds.marker"]
    assert fw.widget.winfo_class() == "TMenubutton"


def zoom(app, x0, x1):
    before = app.view_limits()
    for ax in app.result.axes:
        ax.set_xlim(x0, x1)
    app.view_changed(before)
    settle(app)


def test_home_goes_back_to_the_axes_tab_ranges(app):
    X = app.project.settings["xaxis"]
    assert (X["min"], X["max"]) == (150.0, 1290.0)          # set in the example project
    app.show_tab("Move data points")
    zoom(app, 400, 600)                                     # temporary: nothing saved
    assert (X["min"], X["max"]) == (150.0, 1290.0) and not app.modified
    app.redraw()
    assert tuple(app.result.ax.get_xlim()) == (400, 600)    # kept while working
    app.toolbar.home()
    settle(app)
    assert tuple(app.result.ax.get_xlim()) == (150.0, 1290.0)
    app.show_tab("Axes")                                    # here the zoom sets the ranges
    zoom(app, 300, 900)
    X = app.project.settings["xaxis"]
    assert (X["min"], X["max"]) == (300.0, 900.0)
    assert app.tabs.tabs_by_name["Axes"].fields["xaxis.min"].var.get() == "300"
    app.toolbar.home()
    settle(app)
    assert tuple(app.result.ax.get_xlim()) == (300.0, 900.0)
