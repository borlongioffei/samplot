# Changelog

## 0.5.0 - 2026-12-17

- **Home button**: it goes back to the ranges written in the Axes tab (it used to autoscale and erase them).
- **Zoom and pan**: in the Axes tab they set the From / To values (rounded to what a screen pixel can tell); in every other tab they are only a temporary view, kept while you work (e.g. deleting or moving points) and never saved or exported. Typing new ranges or Autoscale ends it.
- **Broken axes** are now given as **breaks**: up to 3 per axis, each with the value where it starts and the value where it ends (in any order; overlapping breaks are joined). The axis range is the one of the Axes tab, or automatic. A reversed axis also reverses the order of the pieces. Projects and styles of older versions are converted on opening (pieces become the axis range plus the breaks between them).
- "Hide inner lines" stays on by default for broken axes.

## 0.4.0 - 2026-12-17

- The "Kill data" tab is now **Move data points**, and the mouse works on the points **only while this tab is open**: elsewhere it goes back to its normal job, so points can't be deleted by accident. Ctrl+K opens the tab in Delete mode.
- New: **move single data points** by dragging them, only in Y (default), only in X or freely. The value changes in the dataset table (rounded to one screen pixel); a column computed by a formula becomes plain values. Undo with Ctrl+Z.
- New **colour picker**: common colours (basic, matplotlib tab10, colour-blind safe Okabe-Ito, recently used), a colour wheel with brightness, and the colour code (names, #rrggbb, tab:blue, C0, grey levels), with before/now preview.
- The marker lists show a **picture of each marker** next to its name, drawn by matplotlib.
- Fixed: the explanation notes in some tool tabs (Arrange, Move data points) could appear empty.
- `tools/make_screenshots.py`: new picture of the colour picker and marker list; `--for-changes`, `--only`, `--dry-run`, `--list`; a picture is rewritten only if it looks different.

## 0.3.0 - 2026-12-16

New window layout: more room for the graph, and the graph stays still.

- The graph fills the right part of the window at full height. Datasets and tools are in a side panel on the left: the dataset list on top, the tool tabs below (one button per tab, the tools scroll if the window is short).
- Changing tab changes only the side panel: the graph keeps its position and size whatever the tab.
- The data table opens in its own window (Dataset manager tab, Data > Dataset table, or the list's right-click menu), with its column, row and X/Y/error tools. Closing it only hides it.
- The proportions are yours: drag the dividers between the side panel, the list and the graph. Window size, divider positions and the last tab are remembered between sessions (`~/.config/samplot/layout.json`), and adapted if the screen is smaller.
- F9 hides the whole side panel (graph on the full window), F10 hides the dataset list (more room for the tools).
- The load preview's small plot ignores infinite or absurd values instead of failing.
- Curve tags whose point is outside the plotted range (e.g. after zooming in) are not drawn: they no longer float beside the graph or spoil the automatic margins.
- README: screenshots and animations of the main features, made by `tools/make_screenshots.py`.
- New tests for the layout (`tests/test_layout.py`).

## 0.2.2 - 2026-12-16

Robustness against wrong input, tested with a random "monkey" test (`tools/monkey_test.py`, about 10 000 random actions on matplotlib 3.8 and 3.11 without errors).

- Every value typed in the tabs and dialogs is checked: numbers must be finite and within sensible limits (font sizes, line widths, figure size, ...), fonts must be installed, colours must be valid.
- Hand-edited or damaged project files are repaired when opened: invalid values fall back to the default with a list of warnings, incomplete rows are dropped, and binary or non-project files are refused with a clear message.
- Invalid math text (e.g. an unclosed `$...$`) in the title, labels, legend or tags is shown as typed, with a note in the status bar, instead of stopping the drawing.
- Infinite or absurdly large data values are drawn as gaps. Tags of curves moved far outside the graph are not drawn (this avoided a FreeType crash).
- Manual margins with left >= right or bottom >= top fall back to automatic margins. The screen canvas never exceeds 4000 pixels per side, and PNG/JPG exports that would be too large are refused with a message.
- Export: the extension typed decides the format (also .jpg, .tif, ...); unknown extensions are refused; a missing extension is added.
- Formulas: results that are complex numbers or 2-D tables are refused, numpy warnings are silenced, and cells do not accept infinite values.
- Datasets with a single column (drawn against the row number) are saved and reopened correctly.
- Kill mode: a triple click no longer deletes two points.
- Faster reading of large files: the separator is chosen on a sample of the lines.

## 0.2.1 - 2026-12-16

- Files are chosen with the desktop's own file manager dialog: GTK through zenity, or KDE through kdialog. The Tk dialog remains as a fallback; `SAMPLOT_FILE_DIALOG=zenity|kdialog|tk` forces a choice.

## 0.2.0 - 2026-12-16

- Each loaded file is a dataset that keeps all its columns. X, Y and Y-error columns can be chosen and changed.
- Load preview: raw lines coloured by how they are read, parsed table and plot; separator, decimal mark, skipped lines, comment marks, column names and columns can be chosen before loading. Files can be loaded without drawing them (tick). Reload from file, unload.
- Dataset manager: editable table, add/delete columns and rows, column titles, QtiPlot-style formulas (numpy), clone, new empty dataset.
- Tool tabs above the graph (Data, Dataset manager, Curves, Arrange, Kill data, Axes, Broken axis, Text & legend, Figure & export); the dataset list and the tabs can be hidden (F9, F10).
- Separation of the selected curves by a value or a percentage of the curve height / X range.
- Kill data: double-click points to delete them (masked, restorable, saved in the project).
- Broken X and/or Y axes (2 or 3 pieces) with configurable sizes, gap and break marks.
- Project files use the extension `.sam`; the format stores the complete tables (format version 2; version 1 files still open).

## 0.1.0 - 2026-12-16

First public release.

- Load XY data from text files (any separator, header lines, decimal comma) or the clipboard; choose X, Y and error columns.
- Per-dataset plot type, colour, line, markers, offsets, Y scale, error bars and text tag.
- Move curves with the mouse (X, Y or XY) or with the arrow keys; waterfall stacking; colour maps.
- Menus for every element of the graph: figure size, margins, fonts, math text, title, axis labels, axes, ticks, frame, grid and legend (which you can also drag).
- Plain-text project files that contain the raw data; undo/redo.
- Export to PDF, SVG, EPS and PNG at the exact figure size, with embedded TrueType fonts.
- `samplot --install-desktop` adds a menu entry with the icon on Linux.
