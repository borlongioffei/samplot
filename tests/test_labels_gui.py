"""Waterfall labels in the window: dragged with the mouse, they follow a
dragged curve.  Needs a display (xvfb-run)."""

import os
import time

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
        time.sleep(0.02)


def to_widget(app, X, Y):
    r = app.fig.bbox.width / app.cw.winfo_width()
    return int(round(X / r)), int(round(app.cw.winfo_height() - Y / r))


def drag(app, start, steps):
    tx, ty = start
    app.cw.event_generate("<Motion>", x=tx, y=ty)
    app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty)
    for sx, sy in steps:
        app.cw.event_generate("<B1-Motion>", x=tx + sx, y=ty + sy)
        settle(app, 1)
    app.cw.event_generate("<ButtonRelease-1>", x=tx + steps[-1][0], y=ty + steps[-1][1])
    settle(app)


def test_drag_the_labels(app):
    L = app.project.settings["legend"]
    assert L["waterfall"] and len(app.result.labels) == 7
    dx0, dy0 = L["waterfall_dx"], L["waterfall_dy"]
    t = app.result.labels[3]
    bb = t.get_window_extent()
    start = to_widget(app, 0.5 * (bb.x0 + bb.x1), 0.5 * (bb.y0 + bb.y1))
    drag(app, start, [(0, -4 * j) for j in range(1, 6)])
    assert L["waterfall_dy"] > dy0 and L["waterfall_dx"] == dx0
    assert len(app.result.labels) == 7
    app.undo()
    settle(app)
    L = app.project.settings["legend"]
    assert (L["waterfall_dx"], L["waterfall_dy"]) == (dx0, dy0)
    # dragged to the left: further from the right edge
    t = app.result.labels[3]
    bb = t.get_window_extent()
    start = to_widget(app, 0.5 * (bb.x0 + bb.x1), 0.5 * (bb.y0 + bb.y1))
    drag(app, start, [(-6 * j, 0) for j in range(1, 6)])
    assert app.project.settings["legend"]["waterfall_dx"] > dx0
    # dragged far to the right: they stop at the frame, inside
    app.undo()
    settle(app)
    t = app.result.labels[3]
    bb = t.get_window_extent()
    start = to_widget(app, 0.5 * (bb.x0 + bb.x1), 0.5 * (bb.y0 + bb.y1))
    drag(app, start, [(40 * j, 0) for j in range(1, 6)])
    assert app.project.settings["legend"]["waterfall_dx"] == 0.0
    for t in app.result.labels:
        assert t.get_window_extent().x1 <= t.axes.bbox.x1 + 0.5


def test_labels_follow_a_dragged_curve(app):
    ds = [d for d in app.project.datasets if d.label == "6.8 GPa"][0]
    t = [t for t in app.result.labels if t.get_text() == "6.8 GPa"][0]
    before = t.anchor()
    app.drag_var.set("y")
    settle(app)
    x, y = ds.plot_x(), ds.plot_y()
    k = len(x) // 3
    start = to_widget(app, *app.result.ax.transData.transform((x[k], y[k])))
    drag(app, start, [(0, -8 * j) for j in range(1, 5)])
    ds = app.project.get(ds.id)
    t = [t for t in app.result.labels if t.get_text() == "6.8 GPa"][0]
    assert ds.style["y_offset"] > 2200.0
    assert abs((t.anchor() - before) - (ds.style["y_offset"] - 2200.0)) < 1.0


def test_tab_fields(app):
    app.show_tab("Text & legend")
    settle(app)
    tab = app.tabs.tabs_by_name["Text & legend"]
    keys = set(getattr(tab, "fields", {}) or {})
    if keys:
        assert {"legend.waterfall", "legend.waterfall_dx", "legend.waterfall_dy",
                "legend.waterfall_level"} <= keys
