"""Prime Mechanical PDF Editor. Start here: python main.py [file.pdf ...]"""
import getpass, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    if sys.platform == "win32":
        import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PrimeMechanical.PDFEditor")
    from PySide6.QtCore import QTimer
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication
    files = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith("--")]; app = QApplication(sys.argv[:1]); app.setApplicationName("Prime Mechanical PDF Editor"); app.setStyle("Fusion"); name = "prime-mechanical-pdf-"+getpass.getuser()
    s = QLocalSocket(); s.connectToServer(name)
    if s.waitForConnected(300): s.write(("\n".join(files) or "\n").encode()); s.waitForBytesWritten(1000); s.disconnectFromServer(); return 0
    from pmpdf.window import Window
    w = Window(); srv = QLocalServer(); srv.setSocketOptions(QLocalServer.UserAccessOption); QLocalServer.removeServer(name); srv.listen(name)
    def take():
        c = srv.nextPendingConnection()
        def read(): w = Window.front(); [w.open_path(f) for f in bytes(c.readAll()).decode().split("\n") if f]; w.setWindowState(w.windowState() & ~w.windowState().WindowMinimized); w.raise_(); w.activateWindow()
        c.readyRead.connect(read)
    srv.newConnection.connect(take); (w.win.fill() if w.win else w.showMaximized()) if "--test" not in sys.argv else w.show(); sys.excepthook = lambda t, e, tb: (Window.front().log(e), Window.front().say("Something went wrong. Your file is still open. Save it under a new name to be safe."))
    up = Window.start_updates(w.home); look = lambda: w.cfg.get("updates", True) and up.look(); again = QTimer(interval=30*60*1000); again.timeout.connect(look); again.start()
    QTimer.singleShot(0, lambda: ([w.open_path(f) for f in files], w.reopen(bool(files)), w.recover())); QTimer.singleShot(1500, look); return app.exec()


if __name__ == "__main__": sys.exit(main())
