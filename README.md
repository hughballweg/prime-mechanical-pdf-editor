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
```

Each line of output starts with PASS or FAIL. The tests run on Linux and write to `/tmp`.

## Make the installer

`build.sh` runs on Linux and needs `mingw-w64`, `makensis`, the Windows wheels from `req.txt` in `build/wheels`, Python 3.13 for Windows unpacked in `build/x`, and a Python environment with Pillow in `v`.

## License

GNU AGPL version 3, because the program uses PyMuPDF. Anyone who gets the program must also get its source code. Selling it as a closed program needs a commercial PyMuPDF license from Artifex.
