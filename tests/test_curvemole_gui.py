"""The datasets imported from CurveMole in the window: nested list, ticks,
dragging a group, saving and reloading.  Needs a display (xvfb-run)."""

import os
import time

import numpy as np
import pytest

tk = pytest.importorskip("tkinter")

pytestmark = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display")

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, os.pardir, "examples", "curvemole", "raman_fits.zip")


@pytest.fixture
def app(tmp_path, monkeypatch):
    from samplot import app as A
    monkeypatch.setattr(A, "LAYOUT_FILE", str(tmp_path / "layout.json"))
    monkeypatch.setattr(A, "STYLE_FILE", str(tmp_path / "default_style.sam"))
    root = tk.Tk(className="samplot")
    root.geometry("1200x760+0+0")
    a = A.App(root, [])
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


def imported(app):
    dlg = app.open_curvemole(EXAMPLE)
    settle(app)
    assert dlg is not None and len(dlg.state_) == 22
    dlg.do_import()
    settle(app)
    return [d for d in app.project.datasets if not d.parent]


def test_import_window_and_nested_list(app):
    tops = imported(app)
    assert [d.label for d in tops] == ["0.5 GPa", "4.0 GPa", "9.0 GPa"]
    S = app.project.settings
    assert S["xlabel"]["text"] == "Raman shift (cm-1)"
    kids = app.project.children(tops[0].id)
    for k in kids:                                       # indented under its curve
        assert app.tree.parent(str(k.id)) == str(tops[0].id)
    assert app.tree.item(str(kids[0].id), "text") == "Fit"
    app.tree.selection_set(str(kids[3].id))
    settle(app)
    assert "Band A" in app.cm_info.get() and "center" in app.cm_info.get()


def test_ticks_act_on_the_group(app):
    tops = imported(app)
    a = tops[0]
    group = [a] + app.project.children(a.id)
    shown = [d.style["visible"] for d in group]
    bbox = app.tree.bbox(str(a.id), "vis")
    x, y = bbox[0] + bbox[2] // 2, bbox[1] + bbox[3] // 2
    app.tree.event_generate("<Button-1>", x=x, y=y, time=1000)
    settle(app)
    assert not any(d.style["visible"] for d in group)    # the whole group
    app.undo()
    settle(app)
    a = app.project.get(a.id)
    app.tree.event_generate("<Button-1>", x=x, y=y, state=0x0004,  # Ctrl: only the data
                            time=9000)                              # (not a double click)
    settle(app)
    group = [a] + app.project.children(a.id)
    assert not group[0].style["visible"]
    assert [d.style["visible"] for d in group[1:]] == shown[1:]


def test_drag_moves_the_group(app):
    tops = imported(app)
    app.tree.selection_set([str(d.id) for d in tops])
    app.apply_separation()                              # the groups apart
    settle(app)
    a = app.project.get(tops[2].id)
    off = a.style["y_offset"]
    fit = app.project.children(a.id)[0]
    app.drag_var.set("y")
    settle(app)
    x, y = fit.plot_x(), fit.plot_y()
    k = len(x) // 2
    X, Y = app.result.ax.transData.transform((x[k], y[k]))
    r = app.fig.bbox.width / app.cw.winfo_width()
    tx, ty = int(round(X / r)), int(round(app.cw.winfo_height() - Y / r))
    app.cw.event_generate("<Motion>", x=tx, y=ty)
    app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty)
    for j in range(1, 5):
        app.cw.event_generate("<B1-Motion>", x=tx, y=ty - 10 * j)
        settle(app, 1)
    app.cw.event_generate("<ButtonRelease-1>", x=tx, y=ty - 40)
    settle(app)
    a, fit = app.project.get(a.id), app.project.get(fit.id)
    assert a.style["y_offset"] > off and fit.style["y_offset"] == 0   # the data moved, with its fit


def test_saved_and_reloaded(app, tmp_path):
    tops = imported(app)
    kid = app.project.children(tops[0].id)[2]
    kid.style["color"] = "#ff00ff"                      # a style chosen in samplot
    path = str(tmp_path / "cm.sam")
    app.path = path
    app.save_project()
    app.open_project(path, ask=False)
    settle(app)
    tops = [d for d in app.project.datasets if not d.parent]
    kid = app.project.children(tops[0].id)[2]
    assert kid.style["color"] == "#ff00ff" and kid.meta["curvemole"]["role"] == "component"
    assert app.tree.parent(str(kid.id)) == str(tops[0].id)
    n = len(app.project.datasets)
    app.tree.selection_set(str(tops[0].id))
    app.reload_curvemole()
    settle(app)
    kid = app.project.children(tops[0].id)[2]
    assert kid.style["color"] == "#ff00ff" and len(app.project.datasets) == n


def drag_line(app, ds, dy_px, ctrl=False):
    """Drag the curve of ds vertically from one of its points."""
    x, y = ds.plot_x(), ds.plot_y()
    ok = np.flatnonzero(np.isfinite(x) & np.isfinite(y))
    k = ok[len(ok) // 3]
    X, Y = app.result.ax.transData.transform((x[k], y[k]))
    r = app.fig.bbox.width / app.cw.winfo_width()
    tx, ty = int(round(X / r)), int(round(app.cw.winfo_height() - Y / r))
    state = 4 if ctrl else 0                            # 4 = Control held
    app.cw.event_generate("<Motion>", x=tx, y=ty)
    app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty, state=state)
    for j in range(1, 5):
        app.cw.event_generate("<B1-Motion>", x=tx, y=ty - dy_px * j // 4, state=state | 0x100)
        settle(app, 1)
    app.cw.event_generate("<ButtonRelease-1>", x=tx, y=ty - dy_px, state=state | 0x100)
    settle(app)


def test_single_functions_move_on_their_own(app):
    tops = imported(app)
    curve = app.project.get(tops[1].id)
    comp = [k for k in app.project.children(curve.id)
            if k.meta["curvemole"]["role"] == "component"][1]
    comp.style["y_offset"] = -150.0                    # apart from the other lines
    app.changed()
    app.drag_var.set("y")
    settle(app)

    def offsets():
        return (app.project.get(curve.id).style["y_offset"],
                app.project.get(comp.id).style["y_offset"])

    c0, f0 = offsets()
    drag_line(app, app.project.get(comp.id), 30)        # default: the whole group
    c1, f1 = offsets()
    assert c1 > c0 and f1 == f0
    app.undo()
    settle(app)
    drag_line(app, app.project.get(comp.id), 30, ctrl=True)   # Ctrl: only the function
    c1, f1 = offsets()
    assert c1 == c0 and f1 > f0
    app.undo()
    settle(app)
    app.local["nested_alone"] = True                    # the tick of the Arrange tab
    drag_line(app, app.project.get(comp.id), 30)
    c1, f1 = offsets()
    assert c1 == c0 and f1 > f0
    app.undo()
    settle(app)
    drag_line(app, app.project.get(comp.id), 30, ctrl=True)   # Ctrl: the group again
    c1, f1 = offsets()
    assert c1 > c0 and f1 == f0
    app.undo()
    settle(app)
    # the curve itself on its own: the lines nested under it stay where they are
    kids = app.project.children(curve.id)
    for d in app.project.datasets:                     # only that curve under the mouse
        d.style["visible"] = d.id == curve.id
    app.changed()
    settle(app)
    before = {k.id: app.project.get(k.id).plot_y().copy() for k in kids}
    drag_line(app, app.project.get(curve.id), 30)
    assert app.project.get(curve.id).style["y_offset"] > c0
    for k in kids:
        assert np.allclose(app.project.get(k.id).plot_y(), before[k.id], equal_nan=True)
