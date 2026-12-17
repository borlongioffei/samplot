# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Samuele Fanetti
# This file is part of samplot (https://github.com/borlongioffei/samplot).
"""Reading experimental XY data from plain-text files or the clipboard.

Every format choice can be automatic or explicit (see DEFAULT_FORMAT):
separator, decimal mark, lines to skip at the top, comment characters and
where the column names are.  parse_text() also reports how each line of the
file was interpreted, so the import dialog can show it before loading.
"""

import os
import re

import numpy as np

DEFAULT_FORMAT = {
    "sep": "auto",          # auto | tab | space | comma | semicolon | other
    "other": "",            # separator character when sep == "other"
    "decimal": "auto",      # auto | point | comma
    "skip": 0,              # number of lines ignored at the top of the file
    "comments": "# % ! // @ & *",   # line prefixes treated as comments
    "header": "auto",       # auto | none | line  (column names)
    "header_line": 1,       # 1-based line number when header == "line"
}

SEP_CHOICES = [("auto", "automatic"), ("tab", "tab"), ("space", "spaces / blanks"),
               ("comma", "comma  ,"), ("semicolon", "semicolon  ;"), ("other", "other character")]
DECIMAL_CHOICES = [("auto", "automatic"), ("point", "point  1.5"), ("comma", "comma  1,5")]
HEADER_CHOICES = [("auto", "automatic"), ("none", "no names"), ("line", "from line number")]

_AUTO_SEPS = ["\t", ";", ",", None]          # None = any white space
SAMPLE_LINES = 3000
_SEP_KEYS = {"tab": "\t", "space": None, "comma": ",", "semicolon": ";"}
_SEP_NAMES = {"\t": "tab", ";": "semicolon", ",": "comma", None: "spaces"}

# Line status values reported in ParsedTable.status
DATA, HEADER, COMMENT, SKIPPED, EMPTY, TEXT, IGNORED = (
    "data", "header", "comment", "skipped", "empty", "text", "ignored")


class ParsedTable:
    def __init__(self, data, names, info, status, fmt):
        self.data = data        # 2-D float array, rows x columns
        self.names = names      # column names (from header) or "col 1", ...
        self.info = info        # short description of what was detected
        self.status = status    # one status string per line of the text
        self.fmt = fmt          # the format options used (may contain "auto")

    @property
    def ncols(self):
        return self.data.shape[1]

    @property
    def nrows(self):
        return self.data.shape[0]


def _to_float(tok, decimal_comma):
    tok = tok.strip()
    if decimal_comma:
        tok = tok.replace(",", ".")
    try:
        return float(tok)
    except ValueError:
        if re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)[dD][+-]?\d+", tok):
            return float(tok.replace("d", "e").replace("D", "e"))
        raise


def _split(line, sep):
    if sep is None:
        return line.split()
    parts = [p.strip() for p in line.split(sep)]
    if parts and parts[-1] == "":       # trailing separator
        parts = parts[:-1]
    return parts


def _numbers(toks, dc):
    try:
        return [_to_float(t, dc) for t in toks]
    except ValueError:
        return None


def _try_parse(lines, sep, decimal_comma):
    rows = []                           # (line index, values)
    for i, line in enumerate(lines):
        if not line:
            continue
        toks = _split(line, sep)
        try:                            # fast path
            if decimal_comma:
                vals = [float(t.replace(",", ".")) for t in toks]
            else:
                vals = [float(t) for t in toks]
        except ValueError:
            vals = _numbers(toks, decimal_comma)      # e.g. Fortran 1.0D+03
        if vals:
            rows.append((i, vals))
    if not rows:
        return None
    counts = {}
    for _, r in rows:
        counts[len(r)] = counts.get(len(r), 0) + 1
    ncol = max(counts, key=lambda n: (counts[n], n))
    good = [(i, r) for i, r in rows if len(r) == ncol]
    return good, ncol, {i for i, _ in rows}


def parse_text(text, fmt=None):
    """Parse a text table.  Returns a ParsedTable or raises ValueError."""
    fmt = dict(DEFAULT_FORMAT, **(fmt or {}))
    raw = text.splitlines()
    comments = tuple(c for c in str(fmt["comments"]).split() if c)
    skip = max(0, int(fmt["skip"]))
    status, lines = [], []
    for i, ln in enumerate(raw):
        s = ln.strip().lstrip("﻿")
        if i < skip:
            st, s = SKIPPED, ""
        elif not s:
            st = EMPTY
        elif comments and s.startswith(comments):
            st, s = COMMENT, ""
        else:
            st = None
        status.append(st)
        lines.append(s)

    if fmt["sep"] == "auto":
        seps = _AUTO_SEPS
    elif fmt["sep"] == "other":
        if not fmt["other"]:
            raise ValueError("type the separator character")
        seps = [fmt["other"]]
    else:
        seps = [_SEP_KEYS[fmt["sep"]]]
    if fmt["decimal"] == "comma" and seps == [","]:
        raise ValueError("a comma cannot be both separator and decimal mark")

    def candidates(src):
        best = None
        for sep in seps:
            if fmt["decimal"] == "auto":
                dcs = (False, True) if sep != "," else (False,)
            else:
                dcs = (fmt["decimal"] == "comma",)
            for dc in dcs:
                res = _try_parse(src, sep, dc)
                if res is None:
                    continue
                good, ncol, numeric = res
                rank = _AUTO_SEPS.index(sep) if sep in _AUTO_SEPS else 0
                score = (len(good) * ncol, ncol, -rank, not dc)
                if best is None or score > best[0]:
                    best = (score, sep, dc, good, ncol, numeric)
        return best

    # Choose separator and decimal mark on a sample (fast for big files),
    # then read every line with that choice.
    sample, kept = [], 0
    for ln in lines:
        if ln and kept < SAMPLE_LINES:
            sample.append(ln)
            kept += 1
        else:
            sample.append("")
    best = candidates(sample) if kept >= SAMPLE_LINES else None
    if best is not None:
        _, sep, dc = best[:3]
        res = _try_parse(lines, sep, dc)
        best = None if res is None else (None, sep, dc) + res
    if best is None:
        best = candidates(lines)
    if best is None:
        raise ValueError("no numeric data found with these settings")
    _, sep, dc, good, ncol, numeric = best
    data = np.array([r for _, r in good], dtype=float)
    data_lines = {i for i, _ in good}
    first = min(data_lines)
    for i in range(len(lines)):
        if status[i] is None:
            status[i] = DATA if i in data_lines else (IGNORED if i in numeric else TEXT)

    names = None
    if fmt["header"] == "line":
        h = int(fmt["header_line"]) - 1
        if 0 <= h < len(raw):
            toks = _split(raw[h].strip().lstrip("#%!").strip(), sep)
            if len(toks) == ncol:
                names = toks
                status[h] = HEADER
    elif fmt["header"] == "auto":
        for i in range(first - 1, -1, -1):          # last text line before the data
            if status[i] in (EMPTY, SKIPPED):
                continue
            if status[i] in (TEXT, IGNORED):
                toks = _split(lines[i], sep)
                if len(toks) == ncol:
                    names, status[i] = toks, HEADER
            elif status[i] == COMMENT:               # "# x  y" style header
                toks = _split(raw[i].strip().lstrip("#%!").strip(), sep)
                if len(toks) == ncol and _numbers(toks, dc) is None:
                    names, status[i] = toks, HEADER
            break
    if names is None:
        names = [f"col {k + 1}" for k in range(ncol)]

    n_ign = sum(1 for s in status if s in (TEXT, IGNORED))
    info = (f"{data.shape[0]} data rows x {ncol} columns  |  separator: {_SEP_NAMES.get(sep, repr(sep))}"
            f"  |  decimal {'comma' if dc else 'point'}")
    if n_ign:
        info += f"  |  {n_ign} other line(s) ignored"
    return ParsedTable(data, names, info, status, fmt)


def read_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if b"\x00" in raw[:4096]:
        raise ValueError("this looks like a binary file, not a text table")
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def read_file(path, fmt=None):
    """Read a data file and parse it."""
    return parse_text(read_text(path), fmt)


def default_label(path):
    return os.path.splitext(os.path.basename(path))[0]
