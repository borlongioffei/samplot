"""Window layout: the graph must not move when the tool tab changes, the
table lives in its own window and the sizes chosen by the user are kept.
Needs a display (run under xvfb-run on a headless machine)."""

import json
import os

import pytest

tk = pytest.importorskip("tkinter")

pytestmark = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs a display")

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, os.pardir, "examples", "pressure_series.sam")


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    from samplot import app as A
    monkeypatch.setattr(A, "LAYOUT_FILE", str(tmp_path / "layout.json"))
    monkeypatch.setattr(A, "STYLE_FILE", str(tmp_path / "default_style.sam"))
    made = []

    def make(args=()):
        root = tk.Tk(className="samplot")
        root.geometry("1200x760+0+0")
        app = A.App(root, list(args))
        made.append(root)
        for _ in range(5):
            root.update()
        root.after(200)
        root.update()
        return app, A
    yield make
    for root in made:
        try:
            root.destroy()
        except tk.TclError:
            pass


def settle(root, n=4):
    for _ in range(n):
        root.update_idletasks()
        root.update()


def test_graph_does_not_move_between_tabs(make_app):
    app, A = make_app([EXAMPLE])
    settle(app.root)
    places = set()
    for name in app.tabs.tabs_by_name:
        app.tabs.select(name)
        settle(app.root)
        places.add((app.cw.winfo_rootx(), app.cw.winfo_rooty(),
                    app.cw.winfo_width(), app.cw.winfo_height()))
    assert len(places) == 1, places


def test_table_window(make_app):
    app, A = make_app([EXAMPLE])
    app.tree.selection_set(str(app.project.datasets[0].id))
    settle(app.root)
    assert not app.sheet_shown
    before = (app.cw.winfo_rootx(), app.cw.winfo_rooty())
    app.show_tab(A.DM_TAB)
    settle(app.root)
    assert app.sheet_shown and app.table.winfo_viewable()
    assert len(app.sheet.tree.get_children()) == app.project.datasets[0].nrows
    assert (app.cw.winfo_rootx(), app.cw.winfo_rooty()) == before
    app.table.hide()
    settle(app.root)
    assert not app.sheet_shown
    app.show_tab(A.DM_TAB)          # already the current tab: the window comes back
    settle(app.root)
    assert app.sheet_shown


def test_toggles(make_app):
    app, A = make_app([EXAMPLE])
    w0 = app.view.winfo_width()
    app.toggle_tabs()
    settle(app.root)
    assert app.view.winfo_width() > w0
    app.show_tab("Axes")            # brings the side panel back
    settle(app.root)
    assert str(app.side) in app.main_pw.panes()
    app.toggle_list()
    app.toggle_list()
    settle(app.root)
    assert str(app.left) in app.side.panes()


def test_layout_is_remembered(make_app):
    app, A = make_app([EXAMPLE])
    app.main_pw.sashpos(0, 450)
    app.tabs.select("Broken axis")
    settle(app.root)
    app.save_layout()
    saved = json.load(open(A.LAYOUT_FILE))
    assert saved["tab"] == "Broken axis" and abs(saved["side_width"] - 450) <= 2
    app.modified = False
    app.root.destroy()
    app2, _ = make_app([])
    settle(app2.root)
    app2.root.after(300)
    settle(app2.root, 8)
    assert app2.tabs.current() == "Broken axis"
    assert abs(app2.main_pw.sashpos(0) - 450) <= 2


@pytest.mark.parametrize("content", ["garbage", "[1, 2]", "null",
                                     '{"geometry": "huge", "side_width": "x", "tab": 5}',
                                     '{"side_width": -500, "list_height": 99999, "tab": "nope"}',
                                     '{"geometry": "100000x100000+0+0"}'])
def test_broken_layout_file(make_app, content):
    from samplot import app as A
    with open(A.LAYOUT_FILE, "w") as fh:
        fh.write(content)
    app, _ = make_app([])
    settle(app.root)
    app.root.after(300)
    settle(app.root, 8)
    assert app.tabs.current() in app.tabs.tabs_by_name
    assert app.view.winfo_width() > 100


def test_fit_geometry(make_app):
    app, _ = make_app([])
    sw, sh = app.root.winfo_screenwidth(), app.root.winfo_screenheight()
    assert app._fit_geometry("800x600+10+20") == "800x600+10+20"
    assert app._fit_geometry("100000x100000+0+0") == f"{sw}x{sh}+0+0"
    assert app._fit_geometry("800x600+-5000+99999") == f"800x600+0+{sh - 600}"
    assert app._fit_geometry("10x10") == "640x420"
    for bad in (None, 5, "", "huge", "800x600+1", "1e9x5"):
        assert app._fit_geometry(bad) is None
