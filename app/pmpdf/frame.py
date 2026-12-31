"""The window's own frame. The minimize, full size and close buttons sit in the program's top bar instead of in a strip above it.
Windows still does the moving, resizing, snapping and shadow: it is only told which part of the window is what."""
import sys
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication
from .fit import inside
from .theme import C

WIN = sys.platform == "win32"
if WIN:
    import ctypes
    from ctypes import wintypes as W
    U, DWM = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
    LR = ctypes.c_ssize_t
    class Margins(ctypes.Structure): _fields_ = [(k, ctypes.c_int) for k in "abcd"]
    class Monitor(ctypes.Structure): _fields_ = [("size", W.DWORD), ("all", W.RECT), ("work", W.RECT), ("flags", W.DWORD)]
    class Track(ctypes.Structure): _fields_ = [("size", W.DWORD), ("flags", W.DWORD), ("hwnd", W.HWND), ("t", W.DWORD)]
    get_, set_ = (U.GetWindowLongPtrW, U.SetWindowLongPtrW) if ctypes.sizeof(ctypes.c_void_p) == 8 else (U.GetWindowLongW, U.SetWindowLongW)
    get_.argtypes, get_.restype = [W.HWND, ctypes.c_int], LR; set_.argtypes, set_.restype = [W.HWND, ctypes.c_int, LR], LR
    U.SetWindowPos.argtypes = [W.HWND, W.HWND] + [ctypes.c_int]*4 + [W.UINT]; U.IsZoomed.argtypes = [W.HWND]; U.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]; U.ScreenToClient.argtypes = [W.HWND, ctypes.POINTER(W.POINT)]; U.GetClientRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]
    U.MonitorFromRect.argtypes, U.MonitorFromRect.restype = [ctypes.POINTER(W.RECT), W.DWORD], ctypes.c_void_p; U.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Monitor)]
    U.MonitorFromWindow.argtypes, U.MonitorFromWindow.restype = [W.HWND, W.DWORD], ctypes.c_void_p; U.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]; U.IsIconic.argtypes = [W.HWND]; U.ShowWindow.argtypes = [W.HWND, ctypes.c_int]; U.TrackMouseEvent.argtypes = [ctypes.POINTER(Track)]; DWM.DwmIsCompositionEnabled.argtypes = [ctypes.POINTER(W.BOOL)]
    DWM.DwmExtendFrameIntoClientArea.argtypes = [W.HWND, ctypes.POINTER(Margins)]


class WinButton(QAbstractButton):
    def __init__(self, kind, tip): super().__init__(); self.kind = kind; self.setFixedWidth(46); self.setToolTip(tip); self.setAccessibleName(tip); self.setFocusPolicy(Qt.NoFocus); self.hot = self.held = False; self.setAttribute(Qt.WA_Hover)
    def paintEvent(self, e):
        q = QPainter(self); over = self.hot or self.underMouse() and not self.held; down = self.isDown() or self.held; shut = self.kind == "close"
        if over or down: c = QColor("#d92d3a" if shut else C["barhover"]); c = c.darker(112) if down else c; q.fillRect(self.rect(), c)
        ink = QColor("#ffffff" if shut and (over or down) else C["barink"]); d = self.devicePixelRatioF(); w = max(1, round(d))/d; at = lambda v: (round(v*d)+(.5 if round(w*d) % 2 else 0))/d; x, y, s = at(self.width()/2-5), at(self.height()/2-5), round(10*d)/d; q.setPen(QPen(ink, w)); q.setBrush(Qt.NoBrush)
        if self.kind == "min": q.drawLine(QPointF(x, y+s/2), QPointF(x+s, y+s/2))
        elif shut: q.setRenderHint(QPainter.Antialiasing); q.setPen(QPen(ink, 1.15)); q.drawLine(QPointF(x, y), QPointF(x+s, y+s)); q.drawLine(QPointF(x+s, y), QPointF(x, y+s))
        elif self.window().win.big() or self.window().win.full: t = round(2*d)/d; q.setRenderHint(QPainter.Antialiasing); q.drawRoundedRect(QRectF(x, y+t, s-t, s-t), 1.2, 1.2); q.drawPolyline([QPointF(x+t, y+t), QPointF(x+t, y), QPointF(x+s, y), QPointF(x+s, y+s-t), QPointF(x+s-t, y+s-t)])
        else: q.setRenderHint(QPainter.Antialiasing); q.drawRoundedRect(QRectF(x, y, s, s), 1.2, 1.2)


class Carry(QObject):
    """A press on a button in the top bar that turns into a drag moves the window, so there is always something to hold it by."""
    def __init__(self, frame): super().__init__(frame.win); self.frame, self.at = frame, None
    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton: self.at = (o, e.globalPosition().toPoint())
        elif t == QEvent.MouseButtonRelease: self.at = None
        elif t == QEvent.MouseMove and self.at and self.at[0] is o and e.buttons() & Qt.LeftButton and (e.globalPosition().toPoint()-self.at[1]).manhattanLength() > QApplication.startDragDistance():
            self.at = None; far = QPointF(-9999, -9999); QApplication.sendEvent(o, QMouseEvent(QEvent.MouseButtonRelease, far, far, Qt.LeftButton, Qt.NoButton, Qt.NoModifier)); self.frame.carry(); return True   # let go of the button first, so it isn't clicked when the move ends
        return False


class Frame:
    """bars: widgets whose empty parts move the window, as the usual title bar would"""
    EDGE = 7
    def __init__(self, win):
        self.win, self.bars, self.full = win, [], False; win.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowSystemMenuHint | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.min, self.max, self.shut = (WinButton(*a) for a in (("min", "Minimize"), ("max", "Full size"), ("close", "Close")))
        self.min.clicked.connect(win.showMinimized); self.max.clicked.connect(self.flip); self.shut.clicked.connect(win.close); self.hwnd = 0; self.hold = Carry(self); self.late = QTimer(win, singleShot=True, interval=400, timeout=self.within); self.snaps = WIN and sys.getwindowsversion().build >= 22000
    def add(self, bar):
        """An empty part of this bar moves the window, and so does dragging one of its buttons."""
        self.bars.append(bar); own = (self.min, self.max, self.shut); [b.installEventFilter(self.hold) for b in bar.findChildren(QAbstractButton) if b not in own]
    def carry(self): not self.full and self.win.windowHandle().startSystemMove()
    def within(self):
        """After a move, or when the screens change: no larger than the screen the window is on, and with the top bar in reach."""
        w = self.win
        if self.full or self.big() or type(w).moving or not w.isVisible() or w.isMinimized(): return
        if not WIN: r = w.geometry(); n = inside(r, w.screen().availableGeometry()); n != r and w.setGeometry(n); return
        r, i = W.RECT(), Monitor(ctypes.sizeof(Monitor)); U.GetWindowRect(self.hwnd, ctypes.byref(r)); U.GetMonitorInfoW(U.MonitorFromWindow(self.hwnd, 2), ctypes.byref(i)); a = i.work; k = w.devicePixelRatioF()
        old = QRect(r.left, r.top, r.right-r.left, r.bottom-r.top); n = inside(old, QRect(a.left, a.top, a.right-a.left, a.bottom-a.top), round(10*k), round(60*k))
        if n != old: U.SetWindowPos(self.hwnd, None, n.x(), n.y(), n.width(), n.height(), 0x0004 | 0x0010)
    def big(self): return bool(U.IsZoomed(self.hwnd)) if WIN and self.hwnd else self.win.isMaximized()
    def flip(self):
        w = self.win
        if self.full: w.leave_full()
        elif WIN: U.PostMessageW(self.hwnd, 0x0112, 0xF120 if self.big() else 0xF030, 0)  # what Windows' own button sends
        elif self.big(): w.showNormal()
        else: w.showMaximized()
    def fill(self):
        """Full size. Qt's own call would cover the taskbar with a window like this one."""
        if WIN: self.win.isVisible() or self.win.show(); U.ShowWindow(W.HWND(self.hwnd), 3)
        else: self.win.showMaximized()
    def changed(self): self.max.setToolTip("Make smaller" if self.big() or self.full else "Full size"); self.max.update(); WIN and not self.full and self.style(); self.late.start()
    def style(self):
        """Keep the parts Windows needs for snapping, resizing, the shadow and the minimize animation."""
        h = self.hwnd = int(self.win.winId()); want = get_(h, -16) | 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000
        if want != get_(h, -16): set_(h, -16, want)
        U.SetWindowPos(h, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
        DWM.DwmExtendFrameIntoClientArea(h, ctypes.byref(Margins(1, 1, 1, 1)))
    def moves(self, p):
        """True where a press should move the window: an empty part of a bar."""
        w = self.win.childAt(p)
        while w is not None and w not in self.bars:
            if w.isEnabled() and (isinstance(w, QAbstractButton) or type(w).__name__ == "Tabs" and w.tabAt(w.mapFrom(self.win, p)) >= 0): return False   # a button that is off counts as empty
            w = w.parentWidget()
        return w is not None
    def over(self, b, p): return b.isVisible() and b.rect().contains(b.mapFrom(self.win, p))
    def zone(self, p, w, h, big):
        """What is at this point, in Windows' own numbers"""
        e = self.EDGE
        if not big:
            l, r, t, b = p.x() < e, p.x() >= w-e, p.y() < e-2, p.y() >= h-e
            if t or b or l or r: return (13 if l else 14 if r else 12) if t else (16 if l else 17 if r else 15) if b else 10 if l else 11
        if self.snaps and self.over(self.max, p): return 9
        return 2 if self.moves(p) else 1
    def native(self, message):
        """-> (True, answer) when the message is dealt with"""
        m = W.MSG.from_address(int(message)); k = m.message; h = m.hWnd
        if not self.hwnd or h != self.hwnd: return None
        if k == 0x0083 and m.wParam:  # how much of the window is frame: none of it
            if U.IsZoomed(h) and not self.full:
                r = W.RECT.from_address(m.lParam); i = Monitor(ctypes.sizeof(Monitor)); U.GetMonitorInfoW(U.MonitorFromRect(ctypes.byref(r), 2), ctypes.byref(i)); a = i.work  # Windows makes it a little larger than the screen: stay inside, clear of the taskbar
                r.left, r.top, r.right, r.bottom = max(r.left, a.left), max(r.top, a.top), min(r.right, a.right), min(r.bottom, a.bottom)
                if r.bottom == i.all.bottom: r.bottom -= 1  # room to bring back a hidden taskbar
            return True, 0
        if k in (0x0231, 0x0232): self.win.held(k == 0x0231); k == 0x0232 and self.late.start(); return None  # a move or resize with the mouse starts, ends
        if k in (0x007E, 0x02E0) or k == 0x001A and m.wParam == 0x002F: self.late.start()  # a screen came or went, or its scaling or free part changed
        if k == 0x0084:
            z = self.zone(self.local(m.lParam), self.win.width(), self.win.height(), bool(U.IsZoomed(h)) or self.full); return (True, z) if z != 1 else None
        if k in (0x00A0, 0x00A1, 0x00A2, 0x00A3):  # the full size button is Windows' own here, so it can offer its layouts
            on = m.wParam == 9; b = self.max
            if b.hot != on: b.hot = on; b.held = b.held and on; b.update(); on and U.TrackMouseEvent(ctypes.byref(Track(ctypes.sizeof(Track), 0x12, h, 0)))
            if on and k == 0x00A1: b.held = True; b.update(); return True, 0
            if on and k == 0x00A2: go, b.held = b.held, False; b.update(); go and self.flip(); return True, 0
            if on and k == 0x00A3: return True, 0
        if k in (0x02A2, 0x0200) and self.max.hot: self.max.hot = self.max.held = False; self.max.update()
        if k == 0x0086 and not self.compositing(): return True, 1  # an old style frame would be painted here
        return None
    def compositing(self): on = W.BOOL(); return DWM.DwmIsCompositionEnabled(ctypes.byref(on)) == 0 and bool(on.value)
    def local(self, lp):
        p = W.POINT(ctypes.c_short(lp & 0xffff).value, ctypes.c_short(lp >> 16 & 0xffff).value); U.ScreenToClient(self.hwnd, ctypes.byref(p)); d = self.win.devicePixelRatioF(); return QPoint(int(p.x/d), int(p.y/d))
