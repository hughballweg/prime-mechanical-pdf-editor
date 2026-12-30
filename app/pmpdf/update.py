"""New versions: notice one, fetch it quietly, check it, and hand over to the small window that puts it in (src/updater.c)."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, zipfile
from PySide6.QtCore import QObject, Signal
from . import __version__
from .engine import write_file

REPO = "hughballweg/prime-mechanical-pdf-editor"
API, FROM = f"https://api.github.com/repos/{REPO}/releases?per_page=40", f"https://github.com/{REPO}/releases/download/"
SETUP = "Prime Mechanical PDF Editor Setup.exe"
APPDIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def number(v): m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", v or ""); return tuple(map(int, m.groups())) if m else None
def notes(body): return [l[2:].strip() for l in (body or "").splitlines() if l.startswith("- ")]
def ask(url, start=0): return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PDF-Editor", "Accept": "application/vnd.github+json" if url == API else "application/octet-stream", **({"Range": f"bytes={start}-"} if start else {})}), timeout=20)


def history(after=None, path=None):
    """What came with each version after one, newest first, from the notes that ship with the program: [{"release", "notes"}]. No version: only this one's."""
    try:
        with open(path or next(p for p in (os.path.join(APPDIR, "CHANGES.md"), os.path.join(os.path.dirname(APPDIR), "CHANGES.md")) if os.path.exists(p)), encoding="utf-8") as f: parts = re.split(r"^## ", f.read(), flags=re.M)[1:]
    except (OSError, StopIteration): return []
    now = number(__version__); low = number(after); out = [{"release": p.split("\n", 1)[0].strip(), "notes": notes(p)} for p in parts]
    return [o for o in out if o["notes"] and (n := number(o["release"])) and (low < n <= now if low else n == now)]


def latest():
    """The newest version, or None when this one is the newest: {"version", "since", "url", "size", "sha"}. since: the notes of every version this PC missed."""
    with ask(API) as r: L = json.loads(r.read(8 << 20))
    L = sorted(((n, o) for o in L if (n := number(o.get("tag_name"))) and n > number(__version__) and not o.get("draft") and not o.get("prerelease")), key=lambda x: x[0], reverse=True)
    for n, o in L[:1]:
        for a in o.get("assets", []):
            d = a.get("digest") or ""
            if a["name"].endswith(".Setup.zip") and a["browser_download_url"].startswith(FROM) and re.fullmatch(r"sha256:[0-9a-f]{64}", d) and a.get("state", "uploaded") == "uploaded": return {"version": "%d.%d.%d" % n, "since": [{"release": "%d.%d.%d" % m, "notes": notes(p.get("body"))} for m, p in L if notes(p.get("body"))], "url": a["browser_download_url"], "size": a["size"], "sha": d[7:]}
    return None


def quiet():
    """Seconds since the mouse or keyboard was last used."""
    if sys.platform != "win32": return 99
    import ctypes
    class Last(ctypes.Structure): _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
    o = Last(8, 0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(o)); return ((ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF)-o.time & 0xFFFFFFFF)/1000


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()


def fetch(o, folder, step=lambda f: None):
    """Download a version, going on from where an earlier try stopped, and check it is exactly what was published. -> the installer's path"""
    os.makedirs(folder, exist_ok=True); z = os.path.join(folder, o["version"]+".zip"); part = z+".part"
    for f in os.listdir(folder):  # leftovers of other versions
        if not f.startswith(o["version"]+".zip"):
            try: os.unlink(os.path.join(folder, f))
            except OSError: pass
    if not (os.path.exists(z) and digest(z) == o["sha"]):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= o["size"]: os.unlink(part); have = 0
        with ask(o["url"], have) as r:
            have = have if r.status == 206 else 0
            with open(part, "ab" if have else "wb") as f:
                while b := r.read(1 << 16):
                    f.write(b); have += len(b); step(min(1, have/o["size"]))
                    if have > o["size"]: break
        if have < o["size"]: raise OSError("the download stopped early")
        if have != o["size"] or digest(part) != o["sha"]: os.unlink(part); raise ValueError("the download is not what was published")
        os.replace(part, z)
    out = os.path.join(folder, o["version"]+".zip.exe")
    with zipfile.ZipFile(z) as q, q.open(SETUP) as a, open(out, "wb") as b:
        while c := a.read(1 << 20): b.write(c)
    return out


class Updater(QObject):
    """Looks and downloads on its own thread. State: "", looking, loading, ready."""
    changed = Signal(); said = Signal(str)
    def __init__(self, home): super().__init__(); self.home, self.dir = home, os.path.join(home, "update"); self.state, self.o, self.part, self.exe, self.log = "", None, 0, None, None; self.tried = self.when = None; self.busy = False
    def look(self, tell=False):
        """tell: the person asked, so always answer."""
        if self.state == "ready":
            if tell: self.changed.emit()
            elif not self.busy: self.busy = True; self.tried = time.monotonic(); threading.Thread(target=self._newer, daemon=True).start()
            return
        if self.state: tell and self.said.emit("Looking for a new version." if self.state == "looking" else f"Version {self.o['version']} is downloading, {self.part:.0%} done. It says so here when it is ready."); return
        self.state = "looking"; self.tried = time.monotonic(); threading.Thread(target=self._go, args=(tell,), daemon=True).start()
    def due(self, minutes): return self.tried is None or time.monotonic()-self.tried >= minutes*60-5
    def _newer(self):
        """One version waits to be installed. If a newer one has come out since, fetch that one instead."""
        try:
            o = latest(); self.when = datetime.datetime.now()
            if o and number(o["version"]) > number(self.o["version"]): self.o = o; self.state = "looking"; self.changed.emit(); self._go(False, o)
        except Exception as e: self.log = e
        finally: self.busy = False
    def _go(self, tell, o=None):
        try:
            self.o = o or latest(); self.when = datetime.datetime.now()
            if not self.o: self.state = ""; tell and self.said.emit(f"You have the newest version, {__version__}."); return
            self.state, self.part = "loading", 0; tell and self.said.emit(f"Version {self.o['version']} is downloading. You can keep working. It says so here when it is ready.")
            def step(f): self.part = f
            self.exe = fetch(self.o, self.dir, step); self.state = "ready"; self.changed.emit()
        except Exception as e:
            self.log = e; was, self.state = self.state, ""
            if tell or was == "loading" and isinstance(e, ValueError): self.said.emit("New versions could not be looked up. Check the internet connection, then try again." if was == "looking" else "The new version could not be downloaded completely. The program will try again later.")
    # the files to open again afterwards
    def keep(self, files): write_file(os.path.join(self.home, "reopen.json"), json.dumps(files).encode())
    def forget(self):
        try: os.unlink(os.path.join(self.home, "reopen.json"))
        except OSError: pass
    def kept(self):
        try:
            with open(os.path.join(self.home, "reopen.json"), encoding="utf-8") as f: o = json.load(f)
        except (OSError, ValueError): o = []
        self.forget(); return [(q["path"], int(q["page"])) for q in o if os.path.exists(q["path"])]
    def install(self):
        """Start the progress window, from a copy outside the program's folder. It waits for this program to close."""
        for f in ("updater.exe", *(f"fonts/Barlow-{w}.ttf" for w in ("Regular", "Medium", "SemiBold", "Bold"))): shutil.copyfile(os.path.join(APPDIR, f), os.path.join(self.dir, os.path.basename(f)))
        subprocess.Popen([os.path.join(self.dir, "updater.exe"), self.exe, str(os.getpid()), os.path.dirname(APPDIR), self.o["version"]], cwd=self.dir, close_fds=True)
    def tidy(self):
        """After an update its installer is no longer needed."""
        try:
            for f in os.listdir(self.dir):
                n = number(f.split(".zip")[0])
                if n and n <= number(__version__): os.unlink(os.path.join(self.dir, f))
        except OSError: pass
