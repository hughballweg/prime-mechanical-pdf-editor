"""A whole update of the installed program: it finds a version on a server here, downloads, closes, installs and opens again.
python t_realupdate.py serve <setup.exe>   and, with the installed pythonw,   t_realupdate.py drive"""
import sys, os
PORT = 8765; BASE = f"http://127.0.0.1:{PORT}"
if sys.argv[1] == "serve":
    import http.server, zipfile, hashlib, json
    with zipfile.ZipFile("up.zip", "w") as z: z.write(sys.argv[2], "Prime Mechanical PDF Editor Setup.exe")
    Z = open("up.zip", "rb").read(); J = json.dumps([{"tag_name": "v99.0.0", "body": "- A test.", "assets": [{"name": "T.Setup.zip", "size": len(Z), "digest": "sha256:"+hashlib.sha256(Z).hexdigest(), "browser_download_url": BASE+"/dl/T.Setup.zip"}]}]).encode()
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s): d = J if s.path == "/latest" else Z; s.send_response(200); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    http.server.HTTPServer(("127.0.0.1", PORT), H).serve_forever()
app = os.path.join(os.environ["PM_INSTALLED"], "app"); sys.path.insert(0, app); pdf = os.path.abspath("testdata/q.pdf"); sys.argv = ["main.py", pdf]
import pmpdf.update as U, pmpdf.window as W, main
from PySide6.QtCore import QTimer
U.API, U.FROM = BASE+"/latest", BASE+"/dl/"
def press():
    from PySide6.QtWidgets import QApplication
    d = QApplication.activeModalWidget()   # it comes up by itself
    if d and hasattr(d, "go"): QTimer.singleShot(1500, d.go.click)
    else: QTimer.singleShot(500, press)
start = W.Window.start_updates.__func__
def begin(cls, home): QTimer.singleShot(1000, press); return start(cls, home)
W.Window.start_updates = classmethod(begin); main.main()
