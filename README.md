<p align="center">
  <img src="samplot/icons/samplot-128.png" width="128" alt="samplot icon">
</p>

<h1 align="center">samplot</h1>

<p align="center">
  <b>sam·plot — the <i>sample plotter</i>.</b><br>
  Load your XY data and make them shine like gold: shape the figure with the mouse,<br>
  export it at its real size, ready for the journal.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg" alt="License: GPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/python-3.8%2B-blue.svg" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/GUI-Tk-informational.svg" alt="Tk GUI">
</p>

![samplot main window: the graph on the right, datasets and tools in the side panel](docs/screenshot.png)

samplot is a desktop program (Python, matplotlib, Tk) for **looking at and comparing XY data, then turning them into a publication-quality figure** without writing code. You load your files with a live preview of how they are read, and give the data their last touches in a spreadsheet if needed. You arrange the curves (offsets, waterfall, moving them with the mouse, deleting bad points), break the axes when needed, and adjust every element of the graph from tool tabs and menus. The PDF, SVG, EPS or PNG you export is exactly the figure you saw on screen, at the size it will have on the printed page.

## One instance, one graph

samplot is designed around a simple rule: **one instance, one graph**. A samplot window holds a single figure, the one you are producing, so your attention stays on it: no stacks of plots, no workbooks of sheets, nothing else asking for your time. Need another figure? Start samplot again.

For the same reason, samplot is not a data-analysis program. Data are treated and prepared elsewhere: fits, background subtraction, peak analysis, whole experimental series. The table, the formulas and the point tools in samplot are only for the last touches (a unit conversion, a normalisation, a spike to remove). A good companion is [**CurveMole**](https://github.com/SebRoLENS/curvemole), free software (GPL-3.0) also developed at LENS. It does interactive curve fitting for spectroscopy, diffraction, kinetics and other x–y data: you build the model on the plot (Gaussian, Lorentzian, Voigt or pseudo-Voigt peaks plus a background), fit a single curve or a series measured against temperature, pressure or time, assess the uncertainty of the parameters, and export the numerical results. It runs on Windows, Linux and macOS.

Then bring the prepared XY data into samplot, and make them shine like gold. Data fitted with CurveMole come in directly, each spectrum with its fit and its functions (see [Working with CurveMole](#working-with-curvemole)).

## What it does

**A window built around the graph**
- The graph fills the right part of the window, at full height. Datasets and tools are in a side panel on the left: the dataset list on top, the tool tabs below.
- Changing tab only changes the side panel: **the graph never moves or changes size**, so you can compare settings by eye.
- What would take room from the graph opens in its own window: the data table, the load preview, the formula editor and the full property dialogs.
- The proportions are yours: drag the dividers between side panel, list and graph. The window size, the dividers and the last tab are remembered. F9 hides the side panel (the graph takes the whole window), F10 hides the dataset list.

<p align="center"><img src="docs/tabs.gif" width="900" alt="Going through the nine tool tabs: the side panel changes, the graph stays still"><br>
<sub>Going through the nine tool tabs: only the side panel changes.</sub></p>

**Loading data, with a preview**
- Before loading, a preview window shows the first lines of each file, coloured by how they will be read (data, column names, comments, skipped and ignored lines), together with the parsed table and a small plot.
- You can choose the separator (automatic, tab, spaces, comma, semicolon or any character), decimal mark (point or comma), lines to skip, comment marks, the line with the column names, and the X, Y and Y-error columns. The preview updates at once, so you can see that the file will load correctly.
- Several files at once; each file has a tick: unticked files are loaded into memory but not drawn.
- Tables copied from a spreadsheet can be pasted (Ctrl+Shift+V). A dataset can be re-read from its file with the same settings (Reload), or removed from memory (Unload).

![Load preview](docs/screenshot_import.png)

<p align="center"><sub>The load preview: how each line is read, the parsed table and a quick plot, before loading.</sub></p>

**Datasets and the dataset manager**
- Each loaded file is a **dataset**: a table with all the columns of the file. Its curve uses one column as X, one as Y and optionally one as Y error, and you can change this choice at any time.
- The **Dataset manager** opens the table in its own window, like a spreadsheet, so the graph keeps its place. You can edit any cell (Enter moves to the next row), add or delete columns and rows, give columns a title and choose the X / Y / error columns.
- **Calculate**: fill a column from a formula. `col("A")`, or simply `A`, is column A; `i` is the row number; every numpy function is available (`sin`, `log`, `sqrt`, `gradient`, `cumsum`, `where`, `convolve`, `polyval`, …). Formulas can have several lines, e.g. `m = max(B)` then `B / m`. A preview shows the first results, and the formula is saved with the column.
- **Clone** a dataset to work on a copy (another column as Y, different processing) without loading the file again. **New empty dataset** starts a 2-column table to type values by hand.

![The table window next to the main window](docs/screenshot_table.png)

<p align="center"><sub>The table of the selected dataset in its own window, beside the graph.</sub></p>

<p align="center"><img src="docs/screenshot_calc.png" width="800" alt="Calculate: a column filled from a numpy formula"><br>
<sub>Calculate: column C = column B normalised to its maximum, written as a two-line formula.</sub></p>

**Each curve**
- Plot type: line, dots/markers, line + markers, steps, sticks (vertical bars), filled area.
- Colour, opacity, line style and width, marker type/size/fill/edge, error bars, drawing order.
- **Colour picker**: click a colour box to choose among common colours (basic, matplotlib's, a colour-blind safe set, the recently used ones), pick from a colour wheel, or type the code (`#1f77b4`, `red`, `tab:blue`, `C0`, a grey level such as `0.5`).
- **Marker list with pictures**: every marker name has a picture of the marker next to it, drawn by matplotlib exactly as in the graph.
- **X offset, Y offset and Y scale factor**; a text tag next to the curve (e.g. the pressure of each spectrum).
- Select several datasets to change them together.

<p align="center"><img src="docs/screenshot_style.png" width="820" alt="The marker list with a picture of each marker, and the colour picker"><br>
<sub>The marker list and the colour picker of the Curves tab.</sub></p>

**Arranging curves**
- **Move curves by hand** with the mouse: X only, Y only, or X and Y. The arrow keys nudge the selected curves by 1 pixel (Shift: 10 pixels).
- **Separation** of the selected curves: type the Y and X steps, either as values or **as a percentage** of the tallest curve (Y) or of the X range. There are also waterfall stacking, exact shifts, normalisation and colour maps.
- **Move data points** tab: while this tab is open, the curves selected in the list are drawn as dots joined by lines, and the mouse works on single points:
  - **☠ Delete** (Ctrl+K): the cursor becomes a skull; double-clicking a dot deletes that point. Deleted points are only hidden: the file data stay intact, the deleted rows are saved in the project, and you can restore them.
  - **✥ Move**: drag a dot to change its value in the table: **only Y** (the default), only X, or freely. The new value is rounded to what one screen pixel can resolve.
  - Leave the tab and the mouse goes back to its normal job, so no point can be deleted or moved by accident.
- Every change can be undone (Ctrl+Z / Ctrl+Y).

<table>
  <tr>
    <td width="50%"><img src="docs/arrange.gif" alt="Separation by 100 % of the curve height, then a curve dragged with the mouse"></td>
    <td width="50%"><img src="docs/kill.gif" alt="Move data points: a spike is deleted with a double click, then a bad point is dragged back in Y"></td>
  </tr>
  <tr>
    <td align="center"><sub>Separate the curves by a % of their height, then drag one with the mouse.</sub></td>
    <td align="center"><sub>Move data points: double-click a spike to delete it, drag a bad point back in Y.</sub></td>
  </tr>
</table>

**The graph** (tool tabs in the side panel, plus the Graph menu for every detail)
- Figure size in cm, background colours, margins (automatic or manual).
- **One font for the whole graph**: Arial by default, used for the title, axis labels, tick numbers, legend, tags and math text alike; only the sizes differ. Each kind of text (title, axis labels, tick numbers, legend) can be set in **bold**, math included. Where Arial is not installed (often on Linux), the metric-compatible Liberation Sans or Arimo is used, with the same letter widths. Math text for units and symbols is typeset in the same font: `Raman shift (cm$^{-1}$)`, `$2\theta$ (deg)`.
- Each axis: range, reversed direction, linear/log/symmetric-log scale, major tick step, minor ticks, tick direction, length, width and colour, mirrored ticks, number format.
- **Zoom without losing your ranges**: the From / To values of the Axes tab are the ranges of the figure. In the Axes tab the zoom lens of the toolbar sets them from the view; in every other tab zooming is only temporary (e.g. to look closely at a point before deleting it): the project and the export keep the ranges of the Axes tab, and the **Home** button always goes back to them.
- **Broken axes**: up to 3 breaks on X and/or Y. For each break you give where it starts and where it ends: those values are left out, and the rest of the axis range (the one of the Axes tab, or automatic) is drawn in pieces. You set the piece widths (by range, equal or custom ratios) and the gap. The break marks can be a single or double slash, with their size, angle, line width and colour; you can also hide the inner frame lines and choose ticks on the inner sides. The axis labels stay centred on the whole graph.
- Frame, grid; legend position (also outside the plot, or dragged with the mouse), columns, order, size, frame.
- **Waterfall labels** (Text & legend tab, *Each label beside its curve*): each curve's label inside the frame on the right, above the curve, with no line sample and no frame. They follow the curves when you change the separation. Offsets in points, or drag a label.
- Toolbar zoom/pan; the zoomed range becomes the axis range.

![Broken axis tab](docs/screenshot_broken.png)

<p align="center"><sub>Broken X axis: the Broken axis tab shows every setting of the breaks, gap and marks.</sub></p>

![Text & legend tab: labels beside the curves](docs/screenshot_labels.png)

<p align="center"><sub>Waterfall labels: each label beside its curve; they follow the separation.</sub></p>

## Working with CurveMole

[CurveMole](https://github.com/SebRoLENS/curvemole) and samplot are companions, both developed at LENS: CurveMole fits the data, samplot turns them into the figure. samplot opens CurveMole's analyses directly, with every spectrum and every function of its fit.

**What samplot opens** (Data tab, *CurveMole* box > **Open CurveMole project...**, or **File > Import CurveMole project...**):
- a **CurveMole project** (`.fitproj`). samplot asks CurveMole itself to export it (CurveMole's command line, `curvemole export`), so CurveMole must be installed: the `curvemole` command, the CurveMole AppImage, or CurveMole installed in the same Python. If samplot does not find it, it asks you where it is and remembers it. You can also set the environment variable `SAMPLOT_CURVEMOLE` to the program to use;
- a **CurveMole analysis export**, with or without CurveMole installed: the folder that CurveMole writes with *File > Export analysis bundle* (choose its `manifest.json`, or any file inside it), or the same folder zipped (`.zip`).

samplot reads CurveMole's export format, schema 3 (CurveMole 1.6 and later): the tables `python/observations.csv`, `components.csv`, `curves.csv`, `model_grid*.csv`, `peaks.csv`, `fit_statistics.csv` and `fit_results.csv`. They are joined by CurveMole's identifiers, never by names or x values. The functions are drawn with CurveMole's plot-ready values, exactly as in CurveMole's figures.

**The import window** lists every curve of the analysis with its items nested under it. For each item you choose whether it is imported and whether it is drawn; the details of the selected item (all the fit parameters with their uncertainties and intervals, R², χ²) are shown below the list.

![The CurveMole import window](docs/screenshot_curvemole_import.png)

| Item | What it is | Drawn as |
|---|---|---|
| **Data** (the curve itself) | the measured points (CurveMole's current data, after its transformations), with all their columns in the table: x, y, σ, weights, the model, residuals, original values, ... | line (1 pt) in the curve's colour; the points excluded from the fit are left out (restorable) |
| **Fit** | the total model; it is called *Fit* only if the fit is up to date, otherwise *Model (not fitted)* or *Model (outdated)* | green line, on CurveMole's dense grid (smooth) or on the data points |
| **Confidence band** | the model ± its confidence interval (only for fits that are up to date) | filled band (new plot type *Band*), not drawn at first |
| **each function** of the model | peaks, background, ... with their fit parameters (value ± standard error, interval) and derived quantities (area, FWHM) | dashed lines in CurveMole's colours; background functions dotted grey; multiply / divide / convolve operands are not drawn at first (they are not on the scale of the data) |
| **Background (total)** | when the model has more than one background function | dotted grey line |
| **Excluded from fit** | the points masked in CurveMole | grey ×, not drawn at first |
| **Residual** | data − fit | grey line, not drawn at first: show it and give it a Y offset to put it under the curve |

All the lines are 1 pt thick, as for every dataset loaded in samplot. Options: smooth model curves (CurveMole's dense grid), CurveMole's colours, axis labels from CurveMole, the excluded points left out of the data line.

**In the dataset list** every curve keeps its fit and functions **nested under it** (fold them with the arrow). Each of them is a normal samplot dataset, so everything can be chosen for each function: colour, line style and width, markers, legend entry, opacity, drawing order, its table... and the selected one shows its CurveMole parameters in the *CurveMole* box of the Data tab.

![Curves from CurveMole, with their functions nested](docs/screenshot_curvemole.png)

- **A group moves as a whole.** The offsets and scale factor of a curve apply to everything nested under it, so separation, waterfall, normalisation, shifts and dragging with the mouse keep the fit on its data. A nested dataset can still have offsets of its own, which add to those of its curve: hold **Ctrl** while dragging to move only the line under the mouse, or tick *Fit lines move on their own* in the Arrange tab to drag single functions (the default stays the whole group).
- **Ticks.** Ticking or unticking a curve shows or hides its whole group; **Ctrl+click** on a tick changes only that line.
- Unloading or cloning a curve unloads or clones it with its functions.
- **Reload from CurveMole** (or *Reload from file*) reads the CurveMole project or export again, for example after a new fit, and updates the values of every curve and function, **keeping the styles chosen in samplot**. New functions are added; functions no longer in CurveMole are left as they are and listed.

**Nothing is lost when you save.** The `.sam` project keeps the nesting, the full tables, the styles and, for each dataset, where it comes from in CurveMole: project, curve and function identifiers, fit state, function type, parameters with uncertainties and the fit statistics (see [Project files](#project-files-sam)). A saved project opens and draws without CurveMole and without the original files; they are needed only to reload.

To try it: open `examples/curvemole/raman_fits.zip` (a CurveMole 1.6 export of three synthetic Raman spectra, each fitted with a linear background and two Lorentzian bands), or `examples/curvemole/raman_fits.fitproj` if CurveMole is installed.

## Figures ready for publication

<p align="center">
  <img src="docs/example.png" width="380" alt="Example figure exported by samplot">
  <img src="docs/example_broken.png" width="380" alt="The same figure with a broken X axis">
</p>
<p align="center"><sub>Single-column figures (8.5 × 9.5 cm, 7.5–9 pt text) exported by samplot from
<a href="examples/pressure_series.sam">examples/pressure_series.sam</a> and
<a href="examples/broken_axis.sam">examples/broken_axis.sam</a> (synthetic spectra).
Vector version: <a href="docs/example.pdf">docs/example.pdf</a>.</sub></p>

What makes the exported files suitable for journals and theses:

- **Real physical size.** You set the figure width and height in centimetres (for example a journal column width, about 8.5 cm single column or 17–18 cm double column), and all text sizes and line widths in points. The file is produced at that size, so 8 pt text is 8 pt on the printed page. Scaling a figure after export changes its font sizes and line widths, which is a common cause of inconsistent figures; with samplot you design at the final size.
- **What you see is what you get.** The canvas on screen and the exported file are drawn by the same code from the same settings. View > Zoom 100% shows the figure at real size.
- **Vector output.** PDF, SVG and EPS keep lines and text sharp at any magnification. PNG is rendered at the resolution you choose (e.g. 600 dpi or more for line art).
- **Embedded, editable fonts.** PDF and EPS files embed the fonts as subsetted TrueType (Type 42), not Type 3 bitmap fonts, which some submission systems flag. The text stays text: selectable, searchable and editable in Inkscape or Illustrator.
- **Scientific typography.** One font everywhere (Arial by default, any installed font on request): math text is typeset with the same font as the rest, letters upright like the text (italic on request), with sub/superscripts placed as in LaTeX (`cm$^{-1}$`), Greek letters and a true minus sign (−); symbols missing from the font come from the matching STIX font.
- **Usual axis conventions.** Ticks inside or outside, on all four sides, minor ticks, round tick steps, scientific notation, reversed axes, logarithmic scales, and broken axes with standard break marks.
- **Clean files.** Exact page size or cropped to the content, transparent background, document properties (title, author, subject, keywords). Very dense curves can be rasterised individually, which keeps PDF files small while axes and text stay vector.
- **Traceable data.** Offsets, scale factors and deleted points are kept separate from the data values, shown in the program and saved in the project. Calculated columns keep their formulas. The project file is plain text and contains the full tables at full precision together with every setting. A figure can be regenerated identically years later, kept under version control, or deposited together with the data of a paper.

## Installation

samplot needs Python ≥ 3.8 with **Tkinter**, plus matplotlib ≥ 3.5 and numpy. pip installs matplotlib and numpy automatically; Tkinter comes with your system's Python.

On Debian / Ubuntu, install Tkinter and pipx first (zenity gives the desktop's own file dialogs, see the notes below):

```bash
sudo apt install python3-tk pipx zenity
```

**Option 1 (recommended): pipx**

```bash
pipx install git+https://github.com/borlongioffei/samplot
samplot --install-desktop        # optional: menu entry with icon (Linux)
```

**Option 2: pip in a virtual environment**

```bash
python3 -m venv ~/.venvs/samplot
~/.venvs/samplot/bin/pip install git+https://github.com/borlongioffei/samplot
~/.venvs/samplot/bin/samplot
```

**Option 3: from a clone or a downloaded archive**

```bash
git clone https://github.com/borlongioffei/samplot
cd samplot
pipx install .                   # or: pip install .   (inside a virtual environment)
```

**Option 4: from a release wheel.** Download `samplot-<version>-py3-none-any.whl` from the Releases page and run `pipx install samplot-<version>-py3-none-any.whl` (or `pip install ...` in a virtual environment).

**Run without installing.** From the repository folder, with `python3-matplotlib python3-numpy python3-tk` installed, run `python3 -m samplot`.

Notes:
- On recent Debian and Ubuntu releases, `pip install` outside a virtual environment is refused ("externally-managed-environment"). Use pipx or a virtual environment as shown above.
- samplot is not on PyPI. An unrelated program already uses the name `samplot` there, so always install from the GitHub URL, a clone, or a release wheel.
- **File dialogs.** To choose files samplot uses your desktop's own file manager dialog: the GTK dialog through `zenity` (GNOME, Xfce, Cinnamon, MATE, ...) or the KDE dialog through `kdialog` (KDE Plasma, LXQt), whichever is installed and fits your desktop. On Windows and macOS the native dialog is always used. If neither program is installed, samplot falls back to the Tk dialog. To force one, set the environment variable `SAMPLOT_FILE_DIALOG` to `zenity`, `kdialog` or `tk`.
- To remove the menu entry, run `samplot --uninstall-desktop`. To remove the program, run `pipx uninstall samplot`.
- Tested on Linux with Python 3.12 and matplotlib 3.8 and 3.11. It should also work on Windows and macOS (python.org Python includes Tk), but this is not tested yet; the skull cursor of the Delete mode is an X11 cursor and may look different there.

## Quick start

```bash
samplot                                 # empty project
samplot spectrum_*.txt                  # open the load preview with these files
samplot examples/pressure_series.sam    # open a project
```

1. **Data tab > Load files** (Ctrl+L): check the preview, adjust the format if needed, untick the files you only want in memory, then click Load. Data fitted with CurveMole: **Data tab > Open CurveMole project**.
2. **Dataset manager tab**: the table opens in its own window; edit it, choose the X / Y / error columns, compute new columns with Calculate, clone datasets.
3. **Curves tab**: type, colour, line, markers and tag of the selected datasets (double-click a dataset for all its properties).
4. **Arrange tab**: separate the selected curves by a value or a %, or choose a drag mode (X, Y, XY) and move curves with the mouse.
5. **Move data points tab**: choose Delete and double-click the bad points of the selected curves, or Move and drag single points (only Y, only X or free).
6. **Axes, Broken axis, Text & legend tabs**: ranges, labels, ticks, broken axes, fonts and legend. **Figure & export tab**: size in cm and Export (Ctrl+E).
7. **File > Save project** (Ctrl+S) writes a `.sam` file; **File > Open project** (Ctrl+O) reads it back. **File > Save current style as default** makes new projects start with your look.

### Mouse and keyboard

| Action | How |
|---|---|
| Move a curve | drag mode X / Y / XY (Arrange tab or Ctrl+1…3), then drag the curve |
| Nudge the selected curves | arrow keys on the plot (Shift + arrow: 10 pixels) |
| Delete a point | Move data points tab, Delete (or Ctrl+K), then double-click the dot |
| Move a point | Move data points tab, Move (only Y / only X / free), then drag the dot |
| Edit a table cell | double-click it in the table window (Enter: next row, Tab: next column) |
| Move the legend | drag it with the mouse |
| Move the waterfall labels | drag one of them (they all move) |
| Zoom / pan | toolbar at the bottom left: in the Axes tab it sets the ranges, in the other tabs it is temporary |
| Back to the ranges of the Axes tab | Home button of the toolbar |
| Automatic ranges | Autoscale X / Y (Axes tab) or Ctrl+R |
| Show / hide a dataset | click its ✓ in the list, or Space (a curve with nested functions: the whole group; Ctrl+click: only that line) |
| Move a single fit function | Ctrl + drag it (without Ctrl the whole group moves), or tick *Fit lines move on their own* (Arrange tab: then Ctrl + drag moves the group); arrow keys move the lines selected in the list |
| Dataset properties | double-click in the list, or Enter |
| Undo / redo | Ctrl+Z / Ctrl+Y |
| Resize the side panel, list and graph | drag the dividers (remembered at the next start) |
| More room for the graph | F9 hides the side panel; F10 hides the dataset list |
| Quick guide | F1 |

## Project files (.sam)

A project is a plain UTF-8 text file with the `.sam` extension. You can read it, compare it with `diff`, track it with git, and edit it by hand:

```ini
[figure]
width_cm = 8.5
height_cm = 9.5

[xlabel]
text = "Raman shift (cm$^{-1}$)"
size = 9.0

[dataset]
id = 1
column_names = ["A", "B"]
column_titles = ["shift(cm-1)", "intensity(counts)"]
x_col = 0
y_col = 1
err_col = -1
formulas = {}
excluded = []
source = "examples/data/spectrum_06.8GPa.txt"
label = "6.8 GPa"
kind = "line"
color = "#9e199c"
y_offset = 2200.0
...

[data]
# A B
150.0 30.6
150.75 37.3
...
```

Values use JSON notation (`"text"`, numbers, `true`/`false`, `null` = automatic). Each `[dataset]` section is followed by its `[data]` block, which holds the complete table at full precision. `x_col`, `y_col` and `err_col` say which columns are drawn (`-1` = row number / no error). `excluded` lists the rows deleted on the graph, and `formulas` the calculated columns. Unknown keys are ignored with a warning, and missing keys take their default value.

**Nested datasets and CurveMole** (format version 3, samplot 0.6). `id` identifies a dataset in the file; `parent` nests it under the dataset with that id (its offsets then add to those of the parent). A dataset imported from CurveMole has a `curvemole` record:

```ini
[dataset]
id = 5
parent = 1
...
curvemole = {"source": "/home/me/fits/raman_fits.fitproj", "project": "Raman fits", "curvemole_version": "1.6.0", "curve_id": "curve_0f03cfec3d26", "curve": "0.5 GPa", "role": "component", "state": "Fitted", "fit_current": true, "component_id": "component_8a1e...", "component": "Band A", "function_id": "lorentzian", "function": "Lorentzian", "composition": "add", "is_background": false, "parameters": [{"name": "center", "value": 401.53, "se": 0.043, ...}, ...], "derived": [{"quantity": "FWHM", "value": 10.24, "se": 0.13}], ...}
label = "0.5 GPa: Band A + background"
kind = "line"
linestyle = "--"
```

`role` is `data`, `fit`, `band`, `background`, `component`, `masked` or `residual`. The record keeps everything samplot knows of the item: what it is in CurveMole, the fit state, the parameters with their standard errors and intervals, the derived quantities and, for the fit, its statistics. Projects of earlier versions still open.

Also new in format 3: `bold = true / false` in `[title]`, `[xlabel]`, `[ylabel]` (replacing `weight`), `[xaxis]`, `[yaxis]` (tick numbers) and `[legend]`; `[fonts]` has a single `family` for the whole graph (the per-text `family` keys and `fonts.mathtext` of older files are dropped when they are opened) and `math_italic`; `[legend]` has `waterfall`, `waterfall_dx` (points from the right edge, inside), `waterfall_dy` (points above the curve) and `waterfall_level` (`end`, `max`, `min`) for the labels beside the curves.

## For developers

| File | Content |
|---|---|
| `samplot/defaults.py` | every setting with its default, and the choice lists |
| `samplot/model.py` | `Project` (settings + datasets) and `Dataset` (table of columns + style) |
| `samplot/dataio.py` | text-table reader with explicit or automatic format options |
| `samplot/importer.py` | load dialog with live preview |
| `samplot/curvemole.py` | reading CurveMole projects and analysis exports (schema 3), and the datasets they become |
| `samplot/cmimport.py` | the CurveMole import window |
| `samplot/sheet.py` | table window and formula evaluation |
| `samplot/projectio.py` | plain-text project files |
| `samplot/render.py` | draws a project on a matplotlib figure (also broken axes); used for screen and export |
| `samplot/ribbon.py`, `forms.py`, `dialogs.py` | side tool panel and dialogs, generated from field lists |
| `samplot/app.py` | main window and its layout, menus, mouse tools, undo/redo |
| `samplot/desktop.py` | icons and the Linux menu entry |
| `samplot/filedialogs.py` | the desktop's file dialogs (zenity / kdialog), Tk as fallback |
| `samplot/schema.py` | validation of typed values and repair of damaged project files |
| `tools/` | icon, example and README screenshot generators, random GUI stress test |

To add a property: give it a default in `defaults.py`, use it in `render.py`, and list it in `dialogs.py` (and in a tool tab if you want it there). It is then saved in project files automatically.

```bash
pip install -e ".[test]"
pytest                                            # unit tests (some need a display)
xvfb-run python3 tools/monkey_test.py --steps 1500 --seed 1   # random GUI stress test
xvfb-run -a -s "-screen 0 1960x1000x24" python3 tools/make_screenshots.py   # README pictures
```

## License

Copyright © 2026 Samuele Fanetti.

samplot is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE) for the full text.

## Developed at LENS

samplot is developed by [**Samuele Fanetti**](https://lens.unifi.it/aboutus/profile/samuele-fanetti) of the [High Pressure Chemistry and Physics](https://lens.unifi.it/research/photonic-materials/-/high-pressure-chemistry-and-physics) group at [LENS - European Laboratory for Non-Linear Spectroscopy](https://lens.unifi.it).
