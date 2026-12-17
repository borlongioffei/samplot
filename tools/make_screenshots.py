# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""Screenshots and animations of the README (docs/*.png, docs/*.gif).

Needs Pillow and a virtual display without a window manager, at least
1960 x 1000 pixels:

    xvfb-run -a -s "-screen 0 1960x1000x24" python3 tools/make_screenshots.py

Options:
    --for-changes FILE ...  only the pictures that can be affected by these
                            files (paths relative to the repository)
    --only JOB ...          only these jobs (see --list)
    --dry-run               print the pictures that would be made, then stop
                            (no display needed)
    --force                 rewrite every picture made, even if it looks the same
    --list                  print the jobs, their pictures and what they depend on

A picture is rewritten only if it looks different from the one already in
docs/ (a few pixels, e.g. a blinking text cursor, don't count), so that git
sees only the pictures that really changed.  Your own samplot settings
(~/.config/samplot) are neither read nor changed.
"""
import argparse
import fnmatch
import glob
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
EX = os.path.join(ROOT, "examples")

# What each job draws, and the files that can change its pictures.  The window
# itself (app.py), the drawing and the data model are in almost every picture.
GRAPH = ["samplot/__init__.py", "samplot/app.py", "samplot/render.py", "samplot/model.py",
         "samplot/defaults.py", "samplot/schema.py", "samplot/projectio.py"]
PANEL = ["samplot/ribbon.py", "samplot/forms.py", "samplot/dialogs.py", "samplot/colorpick.py"]
PRESSURE = ["examples/pressure_series.sam"]
JOBS = {   # name: (pictures, depends on)   -- run in this order
    "main_window": (["screenshot.png", "tabs.gif", "screenshot_table.png"],
                    GRAPH + PANEL + PRESSURE + ["samplot/sheet.py"]),
    "calculate": (["screenshot_calc.png"],
                  GRAPH + PRESSURE + ["samplot/sheet.py", "samplot/forms.py"]),
    "arrange": (["arrange.gif"], GRAPH + PRESSURE),
    "kill": (["kill.gif"], GRAPH + PRESSURE),
    "style": (["screenshot_style.png"],
              GRAPH + PANEL + PRESSURE + ["samplot/colorpick.py"]),
    "broken": (["screenshot_broken.png"], GRAPH + PANEL + ["examples/broken_axis.sam"]),
    "labels": (["screenshot_labels.png"], GRAPH + PANEL + PRESSURE),
    "curvemole": (["screenshot_curvemole_import.png", "screenshot_curvemole.png"],
                  GRAPH + PANEL + ["samplot/curvemole.py", "samplot/cmimport.py",
                                   "examples/curvemole/*"]),
    "import_preview": (["screenshot_import.png"],
                       ["samplot/app.py", "samplot/importer.py", "samplot/dataio.py",
                        "samplot/render.py", "samplot/defaults.py", "examples/data/*"]),
}
ALWAYS = ["tools/make_screenshots.py"]          # a change here redoes everything

TOLERANCE = 40          # differing pixels still taken as "the same picture"


def jobs_for(changed):
    """Jobs whose pictures may be affected by the changed files."""
    changed = [os.path.normpath(f).replace(os.sep, "/") for f in changed]
    if any(fnmatch.fnmatch(f, p) for f in changed for p in ALWAYS):
        return list(JOBS)
    return [name for name, (_, deps) in JOBS.items()
            if any(fnmatch.fnmatch(f, p) for f in changed for p in deps)]


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--for-changes", nargs="*", metavar="FILE")
    ap.add_argument("--only", nargs="+", metavar="JOB", choices=list(JOBS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    return ap.parse_args()


ARGS = parse_args()
if ARGS.list:
    for name, (pics, deps) in JOBS.items():
        print(f"{name}: {', '.join(pics)}\n    depends on: {', '.join(deps + ALWAYS)}")
    sys.exit(0)
SELECTED = list(JOBS)
if ARGS.only:
    SELECTED = [j for j in JOBS if j in ARGS.only]
if ARGS.for_changes is not None:
    SELECTED = [j for j in jobs_for(ARGS.for_changes) if j in SELECTED]
if ARGS.dry_run or not SELECTED:
    for j in SELECTED:
        print("\n".join(JOBS[j][0]))
    sys.exit(0)

sys.path.insert(0, ROOT)
import tkinter as tk  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageSequence  # noqa: E402

from samplot import app as A  # noqa: E402
from samplot.importer import ImportDialog  # noqa: E402
from samplot.sheet import CalcDialog  # noqa: E402

TMP = tempfile.mkdtemp(prefix="samplot-shots-")
A.LAYOUT_FILE = os.path.join(TMP, "layout.json")
A.STYLE_FILE = os.path.join(TMP, "default_style.sam")


def font(bold, size):
    from matplotlib import font_manager
    path = font_manager.findfont(font_manager.FontProperties(
        family="DejaVu Sans", weight="bold" if bold else "normal"))
    return ImageFont.truetype(path, size)


FONT = font(True, 17)
SKULL_FONT = font(False, 30)

root = tk.Tk(className="samplot")
if root.winfo_screenwidth() < 1960 or root.winfo_screenheight() < 1000:
    sys.exit("The screen must be at least 1960 x 1000: run under\n"
             "  xvfb-run -a -s \"-screen 0 1960x1000x24\" python3 tools/make_screenshots.py")
root.option_add("*insertOffTime", 0)            # text cursors don't blink: same pixels each time
root.geometry("1360x840+0+0")
A.set_window_icon(root)
app = A.App(root, [os.path.join(EX, "pressure_series.sam")])
WRITTEN, SAME = [], []


# ------------------------------------------------------------------ helpers
def settle(t=0.4):
    for _ in range(3):
        root.update()
        time.sleep(t / 3)
    root.update()


def grab(x, y, w, h):
    """A piece of the (virtual) screen: Pillow if it can read X11, else ImageMagick."""
    try:
        from PIL import ImageGrab
        return ImageGrab.grab(bbox=(x, y, x + w, y + h), xdisplay=os.environ.get("DISPLAY")
                              ).convert("RGB")
    except Exception:
        png = subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "png:-"],
                             capture_output=True, check=True).stdout
        return Image.open(io.BytesIO(png)).convert("RGB")


def main_height():
    return root.winfo_rooty() + root.winfo_height()       # with the menu bar


def grab_main():
    settle()
    return grab(0, 0, root.winfo_width(), main_height())


def grab_canvas():
    settle()
    return grab(app.cw.winfo_rootx(), app.cw.winfo_rooty(),
                app.cw.winfo_width(), app.cw.winfo_height())


def grab_window(win):
    settle()
    return grab(win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height())


def differing_pixels(a, b):
    if a.size != b.size:
        return a.width * a.height
    d = np.asarray(ImageChops.difference(a.convert("RGB"), b.convert("RGB")))
    return int((d.max(axis=2) > 40).sum())


def looks_the_same(path, frames, durations=None):
    if ARGS.force or not os.path.exists(path):
        return False
    try:
        old = Image.open(path)
        old_frames = [f.convert("RGB") for f in ImageSequence.Iterator(old)]
        if len(old_frames) != len(frames):
            return False
        if durations is not None:
            old.seek(0)
            old_d = []
            for k in range(len(old_frames)):
                old.seek(k)
                old_d.append(old.info.get("duration"))
            if old_d != list(durations):
                return False
        return all(differing_pixels(a, b) <= TOLERANCE for a, b in zip(old_frames, frames))
    except Exception:
        return False


def save(im, name):
    path = os.path.join(DOCS, name)
    if looks_the_same(path, [im]):
        SAME.append(name)
        print(f"{name}: unchanged")
        return
    im.save(path)
    WRITTEN.append(name)
    print(f"{name}: written ({im.width} x {im.height})")


def save_gif(name, frames, durations):
    pal = frames[0].quantize(colors=255, method=Image.Quantize.MEDIANCUT,
                             dither=Image.Dither.NONE)
    pf = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    path = os.path.join(DOCS, name)
    if looks_the_same(path, [f.convert("RGB") for f in pf], durations):
        SAME.append(name)
        print(f"{name}: unchanged")
        return
    pf[0].save(path, save_all=True, append_images=pf[1:], duration=durations, loop=0, disposal=1)
    WRITTEN.append(name)
    print(f"{name}: written ({len(frames)} frames, {os.path.getsize(path) // 1024} kB)")


def caption(im, text):
    band = 40
    out = Image.new("RGB", (im.width, im.height + band), "#3b6ea5")
    out.paste(im, (0, band))
    ImageDraw.Draw(out).text((14, 10), text, font=FONT, fill="white")
    return out


def pointer(im, x, y, top=40):
    """Mouse pointer: a virtual display has no cursor in its screenshots."""
    pts = [(0, 0), (0, 19), (5, 15), (8, 22), (11, 21), (8, 14), (14, 14)]
    ImageDraw.Draw(im).polygon([(x + a, y + top + b) for a, b in pts],
                               fill="black", outline="white")
    return im


def skull(im, x, y, top=40, glyph="\u2620"):
    ImageDraw.Draw(im).text((x - 13, y + top - 17), glyph, font=SKULL_FONT, fill="black",
                            stroke_width=2, stroke_fill="white")
    return im


def to_canvas(x, y):
    """Data coordinates -> pixel in the canvas widget."""
    X, Y = app.result.ax.transData.transform((x, y))
    r = app.fig.bbox.width / app.cw.winfo_width()
    return int(round(X / r)), int(round(app.cw.winfo_height() - Y / r))


def select(datasets):
    app.tree.selection_set([str(d.id) for d in datasets])
    settle(0.1)


def by_label(label):
    return [d for d in app.project.datasets if d.label == label][0]


def open_example(name):
    app.open_project(os.path.join(EX, name), ask=False)
    settle()


# ------------------------------------------------------------------ the pictures
def main_window():
    open_example("pressure_series.sam")
    spectra = [d for d in app.project.datasets if d.label.endswith("GPa")]
    select(spectra[1:4])
    app.show_tab("Arrange")
    app.set_status("Separation of the selected curves: type a step as a value or as a "
                   "% of the curve height.")
    save(grab_main(), "screenshot.png")

    # the tabs change, the graph stays still
    frames = []
    for name in app.tabs.tabs_by_name:
        app.tabs.select(name)
        app.set_status(f"Tab '{name}': only the side panel changes, the graph stays where it is.")
        frames.append(grab_main())
    app.table.hide()
    save_gif("tabs.gif", frames, [1100] * len(frames))

    # the table window beside the main window
    select([by_label("6.8 GPa")])
    app.show_tab(A.DM_TAB)
    app.table.geometry(f"560x{root.winfo_height()}+1368+0")
    app.set_status("The table opens in its own window: the graph keeps its place.")
    settle(0.6)
    im = grab(0, 0, 1928, main_height())
    dr = ImageDraw.Draw(im)                       # no wallpaper under Xvfb: paint it white
    dr.rectangle((1360, 0, 1367, im.height), fill="white")
    dr.rectangle((1368, app.table.winfo_height(), im.width, im.height), fill="white")
    save(im, "screenshot_table.png")
    app.table.hide()


def calculate():
    open_example("pressure_series.sam")
    ds = by_label("6.8 GPa")
    select([ds])
    app.show_tab(A.DM_TAB)
    app.dm_add_column()
    ds = app.project.get(ds.id)
    c = CalcDialog(app, ds.id, ds.ncols - 1)
    c.text.insert("1.0", "m = max(B)\nB / m")
    c.apply()
    c.update_idletasks()
    h = c.winfo_reqheight()
    app.table.geometry(f"500x{h}+0+0")
    c.geometry("+508+0")
    settle(0.8)
    im = grab(0, 0, 508 + c.winfo_width(), h)
    ImageDraw.Draw(im).rectangle((500, 0, 507, h), fill="white")
    save(im, "screenshot_calc.png")
    c.destroy()
    app.table.hide()


def arrange():
    open_example("pressure_series.sam")
    spectra = [d for d in app.project.datasets if d.label.endswith("GPa")]
    app.tabs.select("Arrange")
    select(spectra)
    app.reset_offsets()
    frames, dur = [caption(grab_canvas(), "Six spectra, all at zero offset")], [1600]
    fw = app.tabs.tabs_by_name["Arrange"].fields["local.sep_y"]
    fw.var.set("100")
    app.tab_commit(fw)
    app.apply_separation()
    frames.append(caption(grab_canvas(), "Arrange > Separation: 100 % of the curve height"))
    dur.append(1800)
    app.drag_var.set("y")
    ds = spectra[2]
    select([ds])
    x, y = ds.plot_x(), ds.plot_y()
    k = int(np.argmin(abs(x - 900)))
    tx, ty = to_canvas(x[k], y[k])
    app.cw.event_generate("<Motion>", x=tx, y=ty)
    frames.append(pointer(caption(grab_canvas(), "Drag mode Y: grab a curve..."), tx, ty))
    dur.append(900)
    app.cw.event_generate("<ButtonPress-1>", x=tx, y=ty)
    path = [ty - 6 * j for j in range(1, 11)] + [ty - 60 + 5 * j for j in range(1, 7)]
    for yy in path:
        app.cw.event_generate("<B1-Motion>", x=tx, y=yy)
        settle(0.05)
        frames.append(pointer(caption(grab_canvas(), "Drag mode Y: grab a curve... and move it"),
                              tx, yy))
        dur.append(90)
    app.cw.event_generate("<ButtonRelease-1>", x=tx, y=path[-1])
    frames.append(pointer(caption(grab_canvas(), "The offset is stored, exact, in the project"),
                          tx, path[-1]))
    dur.append(2200)
    save_gif("arrange.gif", frames, dur)
    app.drag_var.set("off")


def kill():
    open_example("pressure_series.sam")
    P = app.project
    ds = by_label("3.1 GPa")
    k = int(np.argmin(abs(ds.plot_x() - 452)))
    app.sheet_set_cell(ds.id, ds.ycol, k, float(ds.columns[ds.ycol][k]) + 420)  # a spike
    m = int(np.argmin(abs(ds.plot_x() - 575)))
    app.sheet_set_cell(ds.id, ds.ycol, m, float(ds.columns[ds.ycol][m]) - 150)  # a bad point
    P.settings["xaxis"].update(min=380.0, max=600.0)
    P.settings["yaxis"].update(min=900.0, max=2150.0)
    app.changed()
    ds = P.get(ds.id)
    select([ds])
    app.show_tab(A.POINTS_TAB)
    app.points_var.set("kill")
    settle()
    sx, sy = to_canvas(ds.plot_x()[k], ds.plot_y()[k])
    app.cw.event_generate("<Motion>", x=sx + 150, y=sy + 140)
    frames = [skull(caption(grab_canvas(), "Move data points tab: the selected curve is drawn "
                                           "as dots"), sx + 150, sy + 140)]
    app.cw.event_generate("<Motion>", x=sx, y=sy)
    frames.append(skull(caption(grab_canvas(),
                                "\u2620 Delete: double-click a bad point (a cosmic-ray spike)..."),
                        sx, sy))
    for _ in range(2):
        app.cw.event_generate("<ButtonPress-1>", x=sx, y=sy)
        app.cw.event_generate("<ButtonRelease-1>", x=sx, y=sy)
    settle()
    if P.get(ds.id).excluded != (k,):
        raise RuntimeError("kill.gif: the point was not deleted")
    frames.append(skull(caption(grab_canvas(),
                                "...and it is gone: hidden, not erased, restorable"), sx, sy))
    dur = [1700, 1700, 2200]

    # move one point back where it belongs, only in Y
    app.points_var.set("move")
    app.move_dir_var.set("y")
    ds = P.get(ds.id)
    kept = list(ds.kept_index())
    mx, my = to_canvas(ds.plot_x()[kept.index(m)], ds.plot_y()[kept.index(m)])
    ty = to_canvas(ds.plot_x()[kept.index(m)], ds.plot_y()[kept.index(m) - 1])[1]
    app.cw.event_generate("<Motion>", x=mx, y=my)
    frames.append(skull(caption(grab_canvas(), "\u2725 Move, only Y: grab a point..."),
                        mx, my, glyph="\u2195"))
    dur.append(1500)
    app.cw.event_generate("<ButtonPress-1>", x=mx, y=my)
    steps = 10
    for j in range(1, steps + 1):
        yy = round(my + (ty - my) * j / steps)
        app.cw.event_generate("<B1-Motion>", x=mx, y=yy)
        settle(0.05)
        frames.append(skull(caption(grab_canvas(), "\u2725 Move, only Y: grab a point... and drag "
                                                   "it"), mx, yy, glyph="\u2195"))
        dur.append(90)
    app.cw.event_generate("<ButtonRelease-1>", x=mx, y=ty)
    settle()
    frames.append(skull(caption(grab_canvas(), "Its value in the table changes (Ctrl+Z undoes)"),
                        mx, ty, glyph="\u2195"))
    dur.append(2600)
    save_gif("kill.gif", frames, dur)
    app.points_var.set("off")


def style():
    """The colour picker and the marker list of the Curves tab."""
    from samplot.colorpick import ColorPicker
    open_example("pressure_series.sam")
    select([by_label("6.8 GPa")])
    app.show_tab("Curves")
    tab = app.tabs.tabs_by_name["Curves"]
    settle()
    # colour picker
    cf = tab.fields["ds.color"]
    cf._pick_color()
    settle(0.5)
    pick = [w for w in all_widgets(root) if isinstance(w, ColorPicker)][0]
    pick.geometry("+0+0")
    settle(0.5)
    picker = grab_window(pick)
    pick.destroy()
    settle()
    # marker list: its group, and the list posted where the screen is empty;
    # put together as the list appears under its button
    fw = tab.fields["ds.marker"]
    group = fw.widget.master                       # the "Markers" group
    gx, gy = group.winfo_rootx() - 6, group.winfo_rooty() - 4
    gw, gh = group.winfo_width() + 12, group.winfo_height() + 10
    box = grab(gx, gy, gw, gh)
    menu = root.nametowidget(fw.widget["menu"])
    menu.post(1500, 20)
    settle(0.5)
    lst = grab(menu.winfo_rootx(), menu.winfo_rooty(), menu.winfo_width(), menu.winfo_height())
    menu.unpost()
    settle()
    mx = fw.widget.winfo_rootx() - gx
    my = fw.widget.winfo_rooty() + fw.widget.winfo_height() - gy
    markers = Image.new("RGB", (max(gw, mx + lst.width), max(gh, my + lst.height)), "white")
    markers.paste(box, (0, 0))
    markers.paste(lst, (mx, my))
    gap = 24
    im = Image.new("RGB", (markers.width + gap + picker.width,
                           max(markers.height, picker.height)), "white")
    im.paste(markers, (0, 0))
    im.paste(picker, (markers.width + gap, 0))
    save(im, "screenshot_style.png")


def all_widgets(w):
    out = [w]
    for c in w.winfo_children():
        out += all_widgets(c)
    return out


def curvemole():
    """The CurveMole import window, then the curves with their nested functions."""
    from samplot.cmimport import CurveMoleDialog
    app.new_project()
    settle()
    # opened from a temporary "home", so that the picture shows ~/raman_fits.zip
    home = os.environ.get("HOME")
    os.environ["HOME"] = TMP
    try:
        src = os.path.join(TMP, "raman_fits.zip")
        shutil.copy(os.path.join(EX, "curvemole", "raman_fits.zip"), src)
        dlg = app.open_curvemole(src)
    finally:
        if home is not None:
            os.environ["HOME"] = home
    dlg.geometry("+0+0")
    settle(0.6)
    kid = dlg.tree.get_children(dlg.tree.get_children()[0])[3]      # Band A
    dlg.tree.selection_set(kid)
    settle(0.4)
    save(grab_window(dlg), "screenshot_curvemole_import.png")
    dlg.do_import()
    settle()
    tops = [d for d in app.project.datasets if not d.parent]
    app.tree.selection_set([str(d.id) for d in tops])
    app.apply_separation()
    settle()
    band = [k for k in app.project.children(tops[1].id)
            if (k.meta.get("curvemole") or {}).get("component") == "Band A"][0]
    for d in (tops[0], tops[2]):                  # folded groups, and one open
        app.tree.item(str(d.id), open=False)
        app._closed.add(str(d.id))
    app.side.sashpos(0, 300)
    app.tree.selection_set(str(band.id))
    app.tree.see(str(band.id))
    app.show_tab("Data")
    app.set_status("From CurveMole: each curve with its fit, background and bands nested "
                   "under it; they move with it, each with its own style.")
    settle(0.6)
    save(grab_main(), "screenshot_curvemole.png")
    assert isinstance(dlg, CurveMoleDialog)


def broken():
    open_example("broken_axis.sam")
    app.show_tab("Broken axis")
    app.set_status("Broken X axis: two pieces, double-slash marks.")
    save(grab_main(), "screenshot_broken.png")


def labels():
    open_example("pressure_series.sam")
    app.show_tab("Text & legend")
    settle()
    app.tabs.scroll.canvas.yview_moveto(0.42)      # down to the labels and the bold ticks
    app.set_status("Waterfall labels: inside the frame, they follow the curves.")
    save(grab_main(), "screenshot_labels.png")


def import_preview():
    open_example("pressure_series.sam")

    def drive():
        dlg = [w for w in root.winfo_children() if isinstance(w, ImportDialog)]
        if not dlg:
            root.after(100, drive)
            return
        d = dlg[0]
        settle(0.8)
        d.select_file(2)
        save(grab_window(d), "screenshot_import.png")
        d.destroy()
    root.after(300, drive)
    app.import_files(sorted(glob.glob(os.path.join(EX, "data", "*.txt"))))


def run():
    failed = False
    try:
        settle(0.6)
        for name in SELECTED:
            globals()[name]()
    except Exception:
        import traceback
        traceback.print_exc()
        failed = True
    app.modified = False
    root.destroy()
    print(f"written: {len(WRITTEN)}, unchanged: {len(SAME)}")
    if failed:
        sys.exit(1)


root.after(1500, run)
root.mainloop()
