# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Icon files and the (optional) Linux desktop menu entry.

``samplot --install-desktop`` writes a freedesktop.org .desktop file and the
icons into ~/.local/share, so samplot appears in the application menu of
GNOME, KDE, Xfce, ... without administrator rights.
"""

import os
import shutil
import subprocess
import sys

ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def icon_path(size=None):
    if size is None:
        return os.path.join(ICON_DIR, "samplot.svg")
    return os.path.join(ICON_DIR, f"samplot-{size}.png")


def _data_home():
    return os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")


def _command():
    # the launcher next to this Python (venv / pipx), else the one on PATH
    exe = os.path.join(os.path.dirname(sys.executable), "samplot")
    if not os.path.isfile(exe):
        exe = shutil.which("samplot")
    if exe:
        return f'"{exe}"' if " " in exe else exe
    py = sys.executable
    return (f'"{py}"' if " " in py else py) + " -m samplot"


DESKTOP = """[Desktop Entry]
Type=Application
Version=1.0
Name=samplot
GenericName=XY data plotter
Comment=Plot experimental XY data and export publication-quality figures
Exec={cmd} %F
Icon=samplot
Terminal=false
Categories=Science;DataVisualization;Education;
Keywords=plot;graph;spectrum;spectra;Raman;diffraction;waterfall;matplotlib;
StartupWMClass=Samplot
"""


def _refresh(data):
    for cmd in (["update-desktop-database", os.path.join(data, "applications")],
                ["gtk-update-icon-cache", "-q", "-t", os.path.join(data, "icons", "hicolor")]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def install():
    data = _data_home()
    hicolor = os.path.join(data, "icons", "hicolor")
    for size in SIZES:
        dest = os.path.join(hicolor, f"{size}x{size}", "apps")
        os.makedirs(dest, exist_ok=True)
        shutil.copyfile(icon_path(size), os.path.join(dest, "samplot.png"))
    dest = os.path.join(hicolor, "scalable", "apps")
    os.makedirs(dest, exist_ok=True)
    shutil.copyfile(icon_path(), os.path.join(dest, "samplot.svg"))
    apps = os.path.join(data, "applications")
    os.makedirs(apps, exist_ok=True)
    path = os.path.join(apps, "samplot.desktop")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(DESKTOP.format(cmd=_command()))
    _refresh(data)
    print(f"Installed {path}\nand the icons in {hicolor}.\n"
          "samplot is now in the application menu (log out and in if it does not show).")


def uninstall():
    data = _data_home()
    removed = []
    targets = [os.path.join(data, "applications", "samplot.desktop"),
               os.path.join(data, "icons", "hicolor", "scalable", "apps", "samplot.svg")]
    targets += [os.path.join(data, "icons", "hicolor", f"{s}x{s}", "apps", "samplot.png")
                for s in SIZES]
    for p in targets:
        if os.path.exists(p):
            os.remove(p)
            removed.append(p)
    _refresh(data)
    print("Removed:\n  " + "\n  ".join(removed) if removed else "Nothing to remove.")
