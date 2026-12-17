# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
"""System file dialogs, tested with fake zenity / kdialog programs."""
import os
import stat
import sys

import pytest

tk = pytest.importorskip("tkinter")

from samplot import filedialogs as fd  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "linux" or not os.environ.get("DISPLAY"),
                                reason="needs Linux with a display")

FAKE = """#!/bin/sh
printf '%s\\n' "$@" > "{log}"
printf '%b' "{out}"
exit {code}
"""


@pytest.fixture
def root():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


def fake(tmp_path, monkeypatch, name, out="", code=0):
    log = tmp_path / "args.txt"
    exe = tmp_path / name
    exe.write_text(FAKE.format(log=log, out=out, code=code))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SAMPLOT_FILE_DIALOG", name)
    monkeypatch.setattr(fd, "_BACKEND", "unset")
    return log


def test_zenity_open_many(root, tmp_path, monkeypatch):
    log = fake(tmp_path, monkeypatch, "zenity", out="/a/b 1.txt\\n/c/d.dat\\n")
    paths = fd.ask_open_files(root, "Load data", str(tmp_path),
                              [("Data files", "*.txt *.dat"), ("All files", "*")])
    assert paths == ["/a/b 1.txt", "/c/d.dat"]
    args = log.read_text().splitlines()
    assert "--file-selection" in args and "--multiple" in args
    assert "--file-filter=Data files | *.txt *.dat" in args
    assert f"--filename={tmp_path}{os.sep} " in args


def test_zenity_save_adds_extension(root, tmp_path, monkeypatch):
    log = fake(tmp_path, monkeypatch, "zenity", out=f"{tmp_path}/figure\\n")
    path = fd.ask_save_file(root, "Export", str(tmp_path), "fig.pdf", ".pdf", [("PDF", "*.pdf")])
    assert path == f"{tmp_path}/figure.pdf"
    args = log.read_text().splitlines()
    assert "--save" in args and f"--filename={tmp_path}{os.sep}fig.pdf" in args


def test_kdialog_open_and_cancel(root, tmp_path, monkeypatch):
    log = fake(tmp_path, monkeypatch, "kdialog", out="/x/y.sam\\n")
    assert fd.ask_open_file(root, "Open project", "/", [("samplot project", "*.sam")]) == "/x/y.sam"
    args = log.read_text().splitlines()
    assert args[:3] == ["--title", "Open project", "--getopenfilename"]
    assert "*.sam|samplot project" in args
    fake(tmp_path, monkeypatch, "kdialog", code=1)
    assert fd.ask_open_files(root, "Load", "/", None) == []


def test_helper_failure_falls_back_to_tk(root, tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "zenity", code=5)
    monkeypatch.setattr(fd.filedialog, "askopenfilename", lambda **kw: "/from/tk.sam")
    assert fd.ask_open_file(root, "Open", "/", None) == "/from/tk.sam"


def test_tk_choice(monkeypatch):
    monkeypatch.setenv("SAMPLOT_FILE_DIALOG", "tk")
    monkeypatch.setattr(fd, "_BACKEND", "unset")
    assert fd.backend() is None
