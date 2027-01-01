#!/bin/bash
# Makes the Windows installer on Linux. Needs: wheels in build/wheels, build/py.zip, mingw-w64, makensis.
shopt -s extglob; set -e; cd "$(dirname "$0")"; S=build/setup/stage; rm -rf build/setup; mkdir -p $S/python $S/licenses
cp -r build/x/tools/. $S/python/; rm -rf $S/python/Lib/{test,idlelib,tkinter,turtledemo,ensurepip,venv,pydoc_data,lib2to3} $S/python/Lib/site-packages $S/python/{include,libs,Tools,Scripts,tcl} $S/python/DLLs/{_tkinter,_test*,tcl*,tk*}* ; SP=$S/python/Lib/site-packages; mkdir -p $SP
for w in PySide6_Essentials asn1crypto certifi cffi cryptography et_xmlfile fonttools idna lxml numpy openpyxl oscrypto pillow pycparser pyhanko-0 pyhanko_cert pymupdf python_docx python_pptx shiboken6 typing_extensions tzdata tzlocal uritools xlsxwriter aiohttp aiohappy aiosignal attrs frozenlist multidict propcache yarl; do unzip -qo build/wheels/$w*.whl -d $SP; done
P=$SP/PySide6; cd $P; rm -rf qml translations/!(x) typesystems glue scripts support metatypes include lib resources *.pyi *.exe *.lib plugins/{designer,generic,networkinformation,platforminputcontexts,qmltooling,sqldrivers} plugins/platforms/{qdirect2d,qminimal}.dll plugins/tls/qopenssl* plugins/imageformats/{qpdf,qicns,qtga,qwbmp}.dll Qt6Q* Qt6Labs* Qt6Des* Qt6Help* Qt6Sql* Qt6Test* Qt6UiTools* Qt6OpenGL* Qt6Concurrent* Qt6DBus* Qt6Xml* Qt6SvgWidgets* opengl32sw.dll d3dcompiler* 2>/dev/null || true
for m in Qt*.pyd; do case ${m%.pyd} in QtCore|QtGui|QtWidgets|QtSvg|QtNetwork|QtPrintSupport) ;; *) rm -f $m;; esac; done; cd - >/dev/null
rm -rf $SP/pymupdf/mupdf-devel $SP/lxml/includes $SP/lxml/isoschematron $SP/numpy/{f2py,distutils,_core/include,_core/lib,random/lib,doc,typing/tests} $SP/numpy/_pyinstaller; find $S -name "*.pyi" -delete; find $S -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +
for d in $(find build/wheels -iname "pyside6*"); do unzip -joq $d "*/msvcp140*.dll" "*/concrt140.dll" "*/vcruntime140*.dll" -d $S/python 2>/dev/null || true; done
cp -r app $S/app; find $S/app -name __pycache__ -prune -exec rm -rf {} +; cp CHANGES.md $S/app/; cp src/readme.txt "$S/Read me.txt"; mkdir -p $S/app/build; cp build.sh src/launch.* src/updater.c src/setup.nsi make_sample.py $S/app/build/
for d in $SP/*.dist-info; do n=$(basename $d .dist-info); find $d -type f \( -iname "*licen*" -o -iname "*copying*" -o -iname "notice*" \) | while read f; do cp "$f" "$S/licenses/$n $(basename "$f")"; done; done
cp $S/python/LICENSE.txt "$S/licenses/Python LICENSE.txt"; for l in LGPL-3 GPL-3 Apache-2.0; do cp /usr/share/common-licenses/$l "$S/licenses/$l.txt"; done; cp LICENSE "$S/app/LICENSE - AGPL-3.0.txt"; printf 'Qt 6.8.3 and PySide6 6.8.3: GNU LGPL version 3 (see LGPL-3.txt and GPL-3.txt). Source code: https://download.qt.io/official_releases/qt/6.8/6.8.3/ and https://download.qt.io/official_releases/QtForPython/pyside6/\nTesseract OCR and its English data: Apache License 2.0 (see Apache-2.0.txt).\nPyMuPDF 1.26.7 and MuPDF source code: https://github.com/pymupdf/PyMuPDF and https://github.com/ArtifexSoftware/mupdf\n' > "$S/licenses/About these parts.txt"
v/bin/python -m compileall -q --invalidation-mode unchecked-hash -s $S $S/python/Lib $S/app || true
cd build/setup; cp ../../app/prime.ico ../../src/* .; x86_64-w64-mingw32-windres launch.rc -O coff -o rc.o; x86_64-w64-mingw32-gcc -Os -s -municode -mwindows launch.c rc.o -o "stage/Prime Mechanical PDF Editor.exe"
T=$(du -sb stage | cut -f1); x86_64-w64-mingw32-gcc -Os -s -municode -mwindows "-DTOTAL=$T*2.0" updater.c rc.o -lgdiplus -lgdi32 -o stage/app/updater.exe
../../v/bin/python - <<'P'
from PIL import Image
L=Image.open('../../app/logo.png'); ic=Image.open('../../app/prime.png')
h=Image.new('RGB',(450,171),'white'); l=L.copy(); l.thumbnail((420,150)); h.paste(l,((450-l.width)//2,(171-l.height)//2),l); h.resize((150,57),Image.LANCZOS).save('header.bmp')
s=Image.new('RGB',(492,942),'white'); l=L.copy(); l.thumbnail((430,200)); s.paste(l,(31,90),l); i=ic.resize((300,300),Image.LANCZOS); s.paste(i,(96,360),i); s.resize((164,314),Image.LANCZOS).save('side.bmp')
P
makensis -V2 "-DOUT=Prime Mechanical PDF Editor Setup.exe" setup.nsi; du -sh stage; ls -la *.exe
