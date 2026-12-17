# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""File selection with the desktop's own file manager dialog.

On Linux, Tk has its own (old-looking) file dialog.  samplot uses the
dialog of the desktop instead: zenity (GTK: GNOME, Xfce, Cinnamon, MATE, ...)
or kdialog (KDE Plasma, LXQt).  On Windows and macOS Tk already shows the
native dialog.  If no helper is installed, or it fails, the Tk dialog is used.

The environment variable SAMPLOT_FILE_DIALOG chooses explicitly:
auto (default), zenity, kdialog or tk.
"""

import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

_BACKEND = "unset"


def backend():
    """Name of the helper used ("zenity", "kdialog") or None for Tk."""
    global _BACKEND
    if _BACKEND != "unset":
        return _BACKEND
    choice = os.environ.get("SAMPLOT_FILE_DIALOG", "auto").strip().lower()
    _BACKEND = None
    if choice == "tk" or sys.platform in ("win32", "darwin"):
        return None
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return None
    if choice in ("zenity", "kdialog"):
        _BACKEND = choice if shutil.which(choice) else None
        return _BACKEND
    desk = (os.environ.get("XDG_CURRENT_DESKTOP", "") + ":" +
            os.environ.get("DESKTOP_SESSION", "")).lower()
    kde = any(k in desk for k in ("kde", "plasma", "lxqt"))
    for name in (("kdialog", "zenity") if kde else ("zenity", "kdialog")):
        if shutil.which(name):
            _BACKEND = name
            break
    return _BACKEND


# ------------------------------------------------------------------ helpers
def _toplevel(parent):
    return parent.winfo_toplevel() if parent is not None else tk._default_root


def _window_id(top):
    try:
        return int(top.tk.call("wm", "frame", top), 16)
    except (tk.TclError, ValueError):
        return None


def _run(parent, cmd):
    """Run the helper while the samplot windows keep redrawing but ignore
    the mouse and keyboard.  Returns (exit code, stdout)."""
    top = _toplevel(parent)
    held = []
    for w in {top, top.nametowidget(".")}:
        try:
            top.tk.call("tk", "busy", "hold", w)
            held.append(w)
        except tk.TclError:
            pass
    out = []
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, text=True)
        reader = threading.Thread(target=lambda: out.append(proc.stdout.read()), daemon=True)
        reader.start()
        while proc.poll() is None:
            try:
                top.update()
            except tk.TclError:
                pass
            time.sleep(0.03)
        reader.join(timeout=2)
    finally:
        for w in held:
            try:
                top.tk.call("tk", "busy", "forget", w)
            except tk.TclError:
                pass
    return proc.returncode, (out[0] if out else "")


def _zenity_filters(filetypes):
    return [f"--file-filter={name} | {pats}" for name, pats in filetypes or []]


def _kdialog_filter(filetypes):
    return "\n".join(f"{pats}|{name}" for name, pats in filetypes or [])


def _start(initialdir, initialfile="", zenity_open=False):
    d = initialdir if initialdir and os.path.isdir(initialdir) else os.getcwd()
    if initialfile:
        return os.path.join(d, initialfile)
    d = d.rstrip(os.sep) + os.sep
    # zenity 4 (GTK 4) opens the parent folder for "dir/"; "dir/ " opens dir itself
    # with every zenity version (the blank name is simply not found).
    return d + " " if zenity_open else d


def _native_open(parent, title, initialdir, filetypes, multiple):
    """List of chosen paths, [] if cancelled, None if the helper failed."""
    b = backend()
    top = _toplevel(parent)
    wid = _window_id(top)
    if b == "zenity":
        cmd = ["zenity", "--file-selection", f"--title={title}", "--modal",
               f"--filename={_start(initialdir, zenity_open=True)}"] + _zenity_filters(filetypes)
        if multiple:
            cmd += ["--multiple", "--separator=\n"]
        if wid:
            cmd.append(f"--attach={wid}")
    else:
        cmd = ["kdialog", "--title", title, "--getopenfilename", _start(initialdir),
               _kdialog_filter(filetypes)]
        if multiple:
            cmd += ["--multiple", "--separate-output"]
        if wid:
            cmd += ["--attach", str(wid)]
    code, out = _run(parent, cmd)
    if code == 1:
        return []
    if code != 0:
        return None
    return [p for p in out.splitlines() if p.strip()]


def _native_save(parent, title, initialdir, initialfile, filetypes):
    b = backend()
    top = _toplevel(parent)
    wid = _window_id(top)
    if b == "zenity":
        cmd = ["zenity", "--file-selection", "--save", "--confirm-overwrite", "--modal",
               f"--title={title}", f"--filename={_start(initialdir, initialfile)}"]
        cmd += _zenity_filters(filetypes)
        if wid:
            cmd.append(f"--attach={wid}")
    else:
        cmd = ["kdialog", "--title", title, "--getsavefilename",
               _start(initialdir, initialfile), _kdialog_filter(filetypes)]
        if wid:
            cmd += ["--attach", str(wid)]
    code, out = _run(parent, cmd)
    if code == 1:
        return ""
    if code != 0:
        return None
    lines = [p for p in out.splitlines() if p.strip()]
    return lines[0] if lines else ""


# ------------------------------------------------------------------ public API
def ask_open_files(parent=None, title="Open", initialdir=None, filetypes=None):
    """Paths of one or more files (empty list if cancelled)."""
    if backend():
        res = _native_open(parent, title, initialdir, filetypes, True)
        if res is not None:
            return res
    return list(filedialog.askopenfilenames(parent=parent, title=title, initialdir=initialdir,
                                            filetypes=filetypes or [("All files", "*")]))


def ask_open_file(parent=None, title="Open", initialdir=None, filetypes=None):
    """Path of one file ("" if cancelled)."""
    if backend():
        res = _native_open(parent, title, initialdir, filetypes, False)
        if res is not None:
            return res[0] if res else ""
    return filedialog.askopenfilename(parent=parent, title=title, initialdir=initialdir,
                                      filetypes=filetypes or [("All files", "*")]) or ""


def ask_save_file(parent=None, title="Save", initialdir=None, initialfile="",
                  defaultextension="", filetypes=None):
    """Path to write ("" if cancelled).  A missing extension is added."""
    if backend():
        path = _native_save(parent, title, initialdir, initialfile, filetypes)
        if path is not None:
            if path and defaultextension and not os.path.splitext(os.path.basename(path))[1]:
                path += defaultextension
                if os.path.exists(path) and not messagebox.askyesno(
                        title, f"{os.path.basename(path)} already exists.\nReplace it?",
                        parent=parent):
                    return ""
            return path
    return filedialog.asksaveasfilename(parent=parent, title=title, initialdir=initialdir,
                                        initialfile=initialfile,
                                        defaultextension=defaultextension,
                                        filetypes=filetypes or [("All files", "*")]) or ""
