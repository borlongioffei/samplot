# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""Random "monkey" test of the samplot window: thousands of random user actions
(buttons, menus, tool-tab fields, dialogs, mouse, keyboard, table editing,
formulas, loading odd files and damaged projects) with random and often invalid
input.  Every exception is recorded; the exit code is 1 if any occurred.

Needs a display, e.g.:   xvfb-run python3 tools/monkey_test.py --steps 1500 --seed 3
"""
import os, sys, time, random, traceback, glob, warnings
warnings.simplefilter("ignore")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import argparse
_ap = argparse.ArgumentParser(description=__doc__)
_ap.add_argument("--steps", type=int, default=1500)
_ap.add_argument("--seed", type=int, default=1)
_args = _ap.parse_args()
SEED, N = _args.seed, _args.steps
import shutil, tempfile
import numpy as np
W = tempfile.mkdtemp(prefix="samplot-monkey-")
os.makedirs(os.path.join(W, 'files', 'adir'))
open(os.path.join(W, 'files/empty.txt'),'w').close()
open(os.path.join(W, 'files/binary.dat'),'wb').write(bytes(range(256))*50)
open(os.path.join(W, 'files/textonly.txt'),'w').write('hello\nworld\nno numbers here\n')
open(os.path.join(W, 'files/one_col.txt'),'w').write('\n'.join(str(v) for v in np.random.default_rng(0).random(50)))
open(os.path.join(W, 'files/one_row.txt'),'w').write('1 2\n')
open(os.path.join(W, 'files/infnan.txt'),'w').write('1 1\n2 inf\n3 nan\n4 -inf\n5 2\n6 1e308\n7 -1e308\n')
open(os.path.join(W, 'files/mixed.txt'),'w').write('a b c\n1 2 3\n4 5\n6 7 8 9\n10 11 12\nfoo\n13 14 15\n')
open(os.path.join(W, 'files/neg_log.txt'),'w').write('\n'.join(f'{x} {-x}' for x in range(-5, 6)))
open(os.path.join(W, 'files/huge_vals.txt'),'w').write('\n'.join(f'{x*1e300} {x*1e-300}' for x in range(1, 20)))
open(os.path.join(W, 'files/latin1.txt'),'wb').write('# Température °C\n1;2,5\n2;3,5\n'.encode('latin-1'))
open(os.path.join(W, 'files/same_x.txt'),'w').write('\n'.join(f'1 {v}' for v in range(10)))
open(os.path.join(W, 'files/many_cols.txt'),'w').write('\n'.join(' '.join(str(i*j) for j in range(60)) for i in range(30)))
open(os.path.join(W, 'files/garbage.sam'),'wb').write(np.random.default_rng(1).integers(0, 256, 3000, dtype=np.uint8).tobytes())
open(os.path.join(W, 'files/notproject.sam'),'w').write('1 2\n3 4\n')
open(os.path.join(W, 'files/badtypes.sam'),'w').write('''[samplot]
format_version = 2
[figure]
width_cm = "wide"
height_cm = -5
layout = "diagonal"
facecolor = "notacolor"
[legend]
size = 1e9
loc = 42
ncols = 2.5
show = "yes"
[xaxis]
min = "abc"
scale = "cubic"
[view]
zoom = 99
drag_mode = "sideways"
[broken]
x_on = true
x1_min = 5
x1_max = "x"
[dataset]
label = 12
kind = "bars"
color = "rainbowish"
linewidth = -3
marker = "Q"
y_offset = "up"
column_names = ["A", "A", ""]
x_col = 7
y_col = "B"
excluded = [1, "two", 300]
formulas = "nope"
format = 5
[data]
1 2 3
4 5
6 7 8
x y z
[dataset]
label = "no data"
[data]
[dataset]
label = "one column"
x_col = -1
y_col = 0
[data]
1
4
9
''')
open(os.path.join(W, 'files/truncated.sam'),'w').write(open(os.path.join(ROOT, 'examples', 'pressure_series.sam')).read()[:50000])

os.makedirs(os.path.join(W, "out"))
rnd = random.Random(SEED)
import tkinter as tk
from tkinter import messagebox, ttk
errors, notes = [], []
def rec(kind, text):
    key = text.strip().splitlines()[-1][:160]
    errors.append((kind, key, text))
shown = []
for n in ("showerror", "showinfo", "showwarning"):
    setattr(messagebox, n, lambda *a, _n=n, **k: shown.append((_n, " | ".join(str(x).replace(chr(10), " ") for x in a))))
messagebox.askyesno = lambda *a, **k: rnd.random() < 0.5
messagebox.askyesnocancel = lambda *a, **k: rnd.choice([True, False, None])
import samplot.app as A
A.LAYOUT_FILE = os.path.join(W, "layout.json")     # do not touch the user's settings
A.STYLE_FILE = os.path.join(W, "default_style.sam")
from samplot.importer import ImportDialog
from samplot.sheet import CalcDialog
DATA = sorted(glob.glob(os.path.join(W, "files", "*"))) + sorted(glob.glob(os.path.join(ROOT, "examples", "data", "*.txt"))) + ["/nonexistent.txt"]
DATA = [d for d in DATA if not d.endswith(".sam")]
os.makedirs(os.path.join(W, "proj"))
for f in glob.glob(os.path.join(W, "files", "*.sam")) + glob.glob(os.path.join(ROOT, "examples", "*.sam")):
    shutil.copy(f, os.path.join(W, "proj"))       # copies: the test may overwrite them
O = os.path.join(W, "out")
PROJ = sorted(glob.glob(os.path.join(W, "proj", "*.sam"))) + ["/nonexistent.sam", os.path.join(O, "saved.sam")]
SAVE = [os.path.join(O, n) for n in ("saved.sam", "fig.xyz", "fig", "fig.png", "fig.jpg", "fig.svg", "fig.pdf", "fig.eps")] + ["/nonexistent_dir/x.sam", ""]
A.ask_open_files = lambda *a, **k: rnd.sample(DATA, rnd.randint(0, 3))
A.ask_open_file = lambda *a, **k: rnd.choice(PROJ + [""])
A.ask_save_file = lambda *a, **k: rnd.choice(SAVE)
WEIRD = ["", "abc", "-1", "0", "1e400", "nan", "inf", "-inf", "1,5", "999999999", "1e-300", "$\\frac{", "$x^2$", "#zzzzzz",
         "red", "  ", "\U0001F600", "1 2", "0x10", "-0", "3.14", "100", "2", "1e9", "-5", "0.5", "10", "1000", "DejaVu Serif", "NoSuchFont"]
FORMULAS = ['A*2', 'col("B")+i', 'sqrt(-B)', '1/0', 'A+', '__import__("os")', 'open("x")', 'zeros(3)', '"text"', 'x = 1',
            'm=max(A)\nA/m', 'sqrt(-1+0j)', 'diff(A)', 'cumsum(B)', 'A[::-1]', 'nan', 'inf*A', 'where(A>2, A, nan)', 'col(5)',
            'col("zz")', '[[1,2],[3,4]]', 'lambda: 1', '1e400*A', 'B**2', 'gradient(B, A)', '']
CLIP = ["1\t2\n3\t4\n", "garbage text", "1;2,5\n2;3,5", "a b\n1 2\n3 4", "5"]

root = tk.Tk(className="samplot"); root.geometry("1280x790+0+0")
root.report_callback_exception = lambda et, ev, tb: rec("callback", "".join(traceback.format_exception(et, ev, tb)))
app = A.App(root, [])

def all_widgets(w):
    out = [w]
    for c in w.winfo_children():
        out += all_widgets(c)
    return out

def tab_buttons():
    return [w for w in all_widgets(app.tabs) + all_widgets(app.table)
            if isinstance(w, ttk.Button)]

def menu_items():
    items = []
    top = root.nametowidget(root["menu"])
    for i in range(top.index("end") + 1):
        if top.type(i) != "cascade": continue
        sub = root.nametowidget(top.entrycget(i, "menu"))
        for j in range(sub.index("end") + 1):
            if sub.type(j) in ("command", "checkbutton", "radiobutton") and sub.entrycget(j, "label") != "Quit":
                items.append((sub, j, sub.entrycget(j, "label")))
    return items

MENU = menu_items()

def watcher():
    for w in root.winfo_children():
        if isinstance(w, ImportDialog):
            try:
                if rnd.random() < 0.5:
                    for key, (var, choices) in w._labels.items():
                        if rnd.random() < 0.3: var.set(rnd.choice(choices)[1])
                    if rnd.random() < 0.3: w.v["skip"].set(rnd.choice(["0", "3", "abc", "-2", "99999"]))
                    if rnd.random() < 0.2: w.v["comments"].set(rnd.choice(["", "#", "1"]))
                    if rnd.random() < 0.2: w.v["other"].set(rnd.choice(["", ";", " ", "x"]))
                    w._update()
                    if rnd.random() < 0.3 and w.ycb.cget("values"): w.yvar.set(rnd.choice(w.ycb.cget("values")))
                    if rnd.random() < 0.3 and w.xcb.cget("values"): w.xvar.set(rnd.choice(w.xcb.cget("values")))
                    if rnd.random() < 0.3: w._tick_all(rnd.random() < 0.5)
                    if rnd.random() < 0.2: w._remove_file()
                    root.update()
                (w._ok if rnd.random() < 0.7 else w.destroy)()
                if w.winfo_exists(): w.destroy()
            except Exception:
                rec("importdialog", traceback.format_exc())
                try: w.destroy()
                except Exception: pass
    root.after(150, watcher)

def act_button():
    b = rnd.choice(tab_buttons())
    b.invoke()

def act_menu():
    sub, j, label = rnd.choice(MENU)
    sub.invoke(j)

def act_field():
    tab = rnd.choice(list(app.tabs.tabs_by_name.values()))
    if not tab.fields: return
    fw = rnd.choice(list(tab.fields.values()))
    k = fw.f.kind
    if k == "bool":
        fw.bvar.set(not fw.bvar.get())
    elif k == "choice":
        fw.var.set(rnd.choice([lab for _, lab in fw.f.choices] + ["garbage"]))
        app.tab_commit(fw)
    else:
        fw.var.set(rnd.choice(WEIRD))
        app.tab_commit(fw)

def act_select():
    items = app.tree.get_children()
    if not items or rnd.random() < 0.1:
        app.tree.selection_set([]); return
    app.tree.selection_set(rnd.sample(items, rnd.randint(1, min(4, len(items)))))

def cvxy():
    return rnd.randint(-20, app.cw.winfo_width() + 20), rnd.randint(-20, app.cw.winfo_height() + 20)

def act_mouse():
    r = rnd.random()
    if r < 0.15: app.drag_var.set(rnd.choice(["off", "x", "y", "xy"]))
    elif r < 0.2: app.points_var.set(rnd.choice(["off", "kill", "move"]))
    elif r < 0.23: app.toolbar.zoom()
    elif r < 0.26: app.toolbar.pan()
    x, y = cvxy()
    app.cw.event_generate("<Motion>", x=x, y=y)
    if rnd.random() < 0.5:
        app.cw.event_generate("<ButtonPress-1>", x=x, y=y)
        for _ in range(rnd.randint(0, 4)):
            x2, y2 = cvxy(); app.cw.event_generate("<B1-Motion>", x=x2, y=y2)
        app.cw.event_generate("<ButtonRelease-1>", x=x, y=y)
    else:
        for _ in range(2):
            app.cw.event_generate("<ButtonPress-1>", x=x, y=y); app.cw.event_generate("<ButtonRelease-1>", x=x, y=y)
    if rnd.random() < 0.05: app.toolbar.back()
    if rnd.random() < 0.05: app.toolbar.home()

def act_points():
    """Delete or move real data points (random clicks seldom hit a dot)."""
    if rnd.random() < 0.8: app.show_tab(A.POINTS_TAB)
    app.points_var.set(rnd.choice(["kill", "move", "move", "off"]))
    app.move_dir_var.set(rnd.choice(["y", "x", "xy"]))
    root.update()
    res = app.result
    ids = [i for i in app.selected_ids() if res is not None and i in res.curves]
    if not ids: return
    x, y, _, _, idx = res.curves[rnd.choice(ids)]
    if len(x) == 0: return
    k = rnd.randrange(len(x))
    ax = res.ax
    try:
        X, Y = ax.transData.transform((x[k], y[k]))
    except Exception:
        return
    if not (np.isfinite(X) and np.isfinite(Y)): return
    r = app.fig.bbox.width / max(1, app.cw.winfo_width())
    tx, ty = int(X / r), int(app.cw.winfo_height() - Y / r)
    if abs(tx) > 5000 or abs(ty) > 5000: return
    if rnd.random() < 0.5:
        for _ in range(2):
            app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty); app.cw.event_generate("<ButtonRelease-1>", x=tx, y=ty)
    else:
        app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty)
        for _ in range(rnd.randint(0, 5)):
            app.cw.event_generate("<B1-Motion>", x=tx + rnd.randint(-300, 300), y=ty + rnd.randint(-300, 300))
            root.update()
        if rnd.random() < 0.1: app.show_tab("Axes")          # tab changed while dragging
        app.cw.event_generate("<ButtonRelease-1>", x=tx, y=ty)

def act_color():
    """Open a colour picker from a colour field and use it at random."""
    from samplot.colorpick import ColorPicker
    tab = app.tabs.tabs_by_name[rnd.choice(["Curves", "Text & legend", "Figure & export", "Broken axis"])]
    fws = [f for f in tab.fields.values() if f.f.kind in ("color", "optcolor")]
    if not fws: return
    app.tabs.select(tab); root.update()
    fw = rnd.choice(fws)
    fw._pick_color(); root.update()
    pick = None
    stack = [root]
    while stack:
        w = stack.pop()
        if isinstance(w, ColorPicker): pick = w
        stack.extend(w.winfo_children())
    if pick is None: return
    for _ in range(rnd.randint(1, 4)):
        r = rnd.random()
        if r < 0.3: pick._from_color(rnd.choice(["#ff0000", "tab:blue", "C3", "0.5", "garbage", "", "#12345"]))
        elif r < 0.5: pick._wheel_click(type("E", (), {"x": rnd.randint(-10, 200), "y": rnd.randint(-10, 200)})())
        elif r < 0.7: pick.value.set(rnd.uniform(-10, 110)); pick._value_moved()
        else: pick.code.set(rnd.choice(WEIRD + ["red", "#00ff00", "tab:orange", "none", "C9"])); pick._code_typed()
        root.update()
    act = rnd.choice(["ok", "cancel", "auto", "ok"])
    if act == "ok": pick.ok()
    elif act == "auto": pick.automatic()
    if pick.winfo_exists(): pick.destroy()

def act_curvemole():
    """Import the CurveMole example with random choices, or reload it."""
    if rnd.random() < 0.3 and app.selected_ids():
        app.reload_curvemole(); return
    dlg = app.open_curvemole(os.path.join(ROOT, "examples", "curvemole", "raman_fits.zip"))
    if dlg is None: return
    root.update()
    rnd.choice([lambda: None, lambda: dlg.preset(rnd.choice(["all", "fits", "data", "none"]))])()
    iids = list(dlg.state_)
    for _ in range(rnd.randint(0, 6)):
        dlg._toggle(rnd.choice(iids), rnd.randint(0, 1))
    for v in dlg.opt.values():
        if rnd.random() < 0.3: v.set(not v.get())
    if rnd.random() < 0.85 and dlg.selection():
        dlg.do_import()
    else:
        dlg.destroy()

def act_labels():
    """Waterfall labels: switch them, change offsets / height, drag one."""
    L = app.project.settings["legend"]
    r = rnd.random()
    if r < 0.3:
        app.push_undo(); L["waterfall"] = not L["waterfall"]; L["show"] = True; app.changed(tree=False)
    elif r < 0.5:
        app.push_undo()
        L["waterfall_dx"] = rnd.choice([-30.0, -4.0, 0.0, 6.0, 40.0, 900.0])
        L["waterfall_dy"] = rnd.choice([-20.0, 0.0, 8.0, 500.0])
        L["waterfall_level"] = rnd.choice(["end", "min", "max"])
        app.changed(tree=False)
    labels = getattr(app.result, "labels", []) if app.result else []
    if labels:
        t = rnd.choice(labels)
        try:
            bb = t.get_window_extent()
        except Exception:
            return
        k = app.cw.winfo_width() / max(1.0, app.fig.bbox.width)
        x, y = int(0.5 * (bb.x0 + bb.x1) * k), int(app.cw.winfo_height() - 0.5 * (bb.y0 + bb.y1) * k)
        app.cw.event_generate("<Motion>", x=x, y=y)
        app.cw.event_generate("<ButtonPress-1>", x=x, y=y)
        for _ in range(rnd.randint(0, 4)):
            x2, y2 = cvxy(); app.cw.event_generate("<B1-Motion>", x=x2, y=y2)
        app.cw.event_generate("<ButtonRelease-1>", x=x, y=y)

def act_keys():
    app.cw.focus_set()            # "focus -force" can crash Tk 8.6 under Xvfb without a window manager
    for _ in range(rnd.randint(1, 4)):
        app.cw.event_generate(rnd.choice(["<Left>", "<Right>", "<Up>", "<Down>", "<Shift-Up>"]))

def act_sheet():
    app.show_tab("Dataset manager"); root.update()
    ds = app.first_selected()
    if ds is None: return
    r = rnd.random()
    if r < 0.5 and app.sheet.tree.get_children():
        row = rnd.randrange(min(ds.nrows, 50)); col = rnd.randrange(ds.ncols)
        app.sheet.begin_edit(row, col)
        if app.sheet.editor:
            e = app.sheet.editor[0]; e.delete(0, "end"); e.insert(0, rnd.choice(WEIRD))
            rnd.choice([lambda: app.sheet._commit(1, 0), lambda: app.sheet._commit(0, 1), app.sheet.cancel_edit,
                        lambda: app.sheet._commit(0, 0, move=False)])()
    elif r < 0.6:
        rows = app.sheet.tree.get_children()
        if rows: app.sheet.tree.selection_set(rnd.sample(rows, rnd.randint(1, min(5, len(rows)))))
        app.dm_delete_rows()
    elif r < 0.7:
        app.sheet.select_column(rnd.randrange(ds.ncols))
    elif r < 0.8:
        for v, cb, role in ((app.dm_x, app.dm_cb_x, "x"), (app.dm_y, app.dm_cb_y, "y"), (app.dm_e, app.dm_cb_e, "e")):
            vals = cb.cget("values")
            if vals and rnd.random() < 0.5: v.set(rnd.choice(vals)); app._dm_selected(role)
    else:
        c = CalcDialog(app, ds.id, rnd.randint(-1, ds.ncols - 1))
        c.text.insert("1.0", rnd.choice(FORMULAS)); c.r0.set(rnd.choice(["1", "0", "x", "5"])); c.r1.set(rnd.choice([str(ds.nrows), "2", "-1", "zz"]))
        rnd.choice([c.preview, c.apply, c._ok])()
        if c.winfo_exists(): c.destroy()

def act_dialog():
    d = None
    r = rnd.random()
    if r < 0.4: app.graph_dialog_open(rnd.choice(["Figure", "Fonts", "Title", "X axis", "Legend", "Broken axes", "Frame & grid"])); d = app.graph_dialog
    elif r < 0.6:
        if app.selected_ids(): app.dataset_dialog(); d = app.open_dialogs[-1] if app.open_dialogs else None
    elif r < 0.7: app.waterfall_dialog(); d = app.open_dialogs[-1] if app.open_dialogs else None
    elif r < 0.8:
        if app.selected_ids(): app.shift_dialog(); d = app.open_dialogs[-1] if app.open_dialogs else None
    elif r < 0.9: app.colormap_dialog(); d = app.open_dialogs[-1] if app.open_dialogs else None
    else: app.export_dialog_open(); d = app.export_dialog
    if d is None: return
    for _ in range(rnd.randint(1, 5)):
        fw = rnd.choice(list(d.form.widgets.values()))
        if fw.f.kind == "bool": fw.bvar.set(not fw.bvar.get())
        elif fw.f.kind == "choice": fw.var.set(rnd.choice([lab for _, lab in fw.f.choices]))
        else: fw.var.set(rnd.choice(WEIRD))
    rnd.choice([d.apply, d.ok, d.load_defaults if d.defaults else d.apply])()
    if rnd.random() < 0.7:
        try: d.close()
        except tk.TclError: pass

def act_clip():
    root.clipboard_clear(); root.clipboard_append(rnd.choice(CLIP)); app.paste_data()

def act_undo():
    (app.undo if rnd.random() < 0.6 else app.redo)()

def act_misc():
    r = rnd.random()
    if r < 0.2: app.zoom_var.set(rnd.choice(A.ZOOMS))
    elif r < 0.3: app.toggle_list()
    elif r < 0.4: app.toggle_tabs()
    elif r < 0.45: app.table.hide()
    elif r < 0.5: app.show_table()
    elif r < 0.55: app.save_layout(); app._restore_layout()
    elif r < 0.6: app.show_tab(rnd.choice(list(app.tabs.tabs_by_name)))
    elif r < 0.7: app.root.geometry(rnd.choice(["1280x790", "700x500", "1600x900", "400x300"]))
    elif r < 0.8: app.import_files(rnd.sample(DATA, rnd.randint(1, 3)), ask=False)
    else: app.redraw()

ACTIONS = [(act_button, 18), (act_menu, 10), (act_field, 20), (act_select, 12), (act_mouse, 15), (act_keys, 4),
           (act_sheet, 8), (act_dialog, 6), (act_clip, 2), (act_undo, 6), (act_misc, 5), (act_points, 8),
           (act_color, 4), (act_curvemole, 2), (act_labels, 4)]
WEIGHTED = [a for a, w in ACTIONS for _ in range(w)]
counts = {}
no_graph = 0

def run():
    global no_graph
    t0 = time.time()
    app.import_files(sorted(glob.glob(os.path.join(ROOT, "examples", "data", "*.txt"))), ask=False)
    for i in range(N):
        act = rnd.choice(WEIGHTED)
        counts[act.__name__] = counts.get(act.__name__, 0) + 1
        try:
            act()
            root.update()
        except Exception:
            rec(act.__name__, traceback.format_exc())
        if app.result is None:
            no_graph += 1
            notes.append(f"no graph after {act.__name__} (step {i})")
        if len(app.project.datasets) > 40:
            app.project.remove([d.id for d in app.project.datasets[30:]]); app.changed()
        if i % 250 == 0:
            print(f"step {i}: {len(app.project.datasets)} datasets, {len(errors)} errors, {time.time() - t0:.0f}s", flush=True)
    finish()

def finish():
    print("actions:", counts)
    print("messages shown:", len(shown), "| 'Cannot draw' dialogs:", sum(1 for s in shown if "Cannot draw" in s[1]))
    print("steps without a graph:", no_graph, notes[:5])
    import collections, re
    c = collections.Counter(re.sub(r"[0-9]+", "N", f"{k}: {t}")[:110] for k, t in shown)
    for m, n in c.most_common(): print(f"   MSG x{n}: {m}")
    uniq = {}
    for kind, key, text in errors:
        uniq.setdefault(key, (kind, text, 0))
        uniq[key] = (kind, text, uniq[key][2] + 1)
    print(f"ERRORS: {len(errors)} ({len(uniq)} distinct)")
    for key, (kind, text, n) in uniq.items():
        print(f"--- [{kind}] x{n}: {key}")
        print("\n".join(text.strip().splitlines()[-int(os.environ.get("MONKEY_LINES", 12)):]))
    app.modified = False
    root.destroy()
    shutil.rmtree(W, ignore_errors=True)
    sys.exit(1 if errors else 0)

root.after(300, watcher)
root.after(800, run)
root.mainloop()
