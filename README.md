# Prime Mechanical PDF Editor

A Windows program for editing, marking up, filling in and signing PDFs, and for light CAD drawing to scale. Written in Python with PySide6 and PyMuPDF.

## Install it

Download the Setup .zip from the Releases page, choose "Extract All", and run Setup. It needs no admin rights and no separate Python.

## What is where

| Folder or file | What it holds |
| --- | --- |
| `app/main.py` | Starts the program |
| `app/pmpdf/` | The program itself. `window.py` is the main window, `engine.py` changes and saves PDFs, `canvas.py` is the page view, `sheet.py` makes Excel files, `theme.py` holds the color themes |
| `src/` | The Windows launcher and the installer script |
| `build.sh` | Makes the installer |
| `t_*.py`, `testdata/` | Tests and their made-up sample files |

## Run it from the source

```
pip install -r req.txt
python app/main.py
```

## Test it

```
python t_engine.py
python t_ui1.py
python t_ui2.py
python t_ui3.py
python t_ui4.py
python t_ui5.py
python t_ui6.py
python t_sign.py
python t_update.py
python t_pages.py
python t_preview.py
python t_draw.py
python t_menu.py
python t_text.py
python t_forms.py
python t_screen.py
python t_layers.py      # layers: drawing on them, hiding, printing
python t_scales.py      # more than one scale on a sheet
python t_symbols.py     # symbols placed at their real size
python t_sheets.py      # sheet numbers and names, links between sheets
python t_many.py        # working on many files at once
python t_compare.py     # comparing two versions of a drawing set
```

Every push to `main` also builds the installer at GitHub, installs it on a real Windows machine there, and runs all of these plus `t_frame.py` and `t_two.py`, which try the window's buttons and move two windows about with a real mouse. See the Actions tab. Each run keeps its installer under "Artifacts" for 90 days. When the version in `app/pmpdf/__init__.py` is new and every check passes, the installer is published on the Releases page with its notes from `CHANGES.md`. The same version number is also in `src/`.

Each line of output starts with PASS or FAIL. The tests run on Linux and write to `/tmp`.

## Make the installer

`build.sh` runs on Linux and needs `mingw-w64`, `makensis`, the Windows wheels from `wheels.txt` in `build/wheels`, Python 3.13 for Windows unpacked in `build/x`, and a Python environment with Pillow in `v`.

## License

GNU AGPL version 3, because the program uses PyMuPDF. Anyone who gets the program must also get its source code. Selling it as a closed program needs a commercial PyMuPDF license from Artifex.
