/* The small window shown while an update goes in. A copy of it runs from outside the program's folder:
   updater.exe <setup.exe> <process id of the program> <program folder> <version>
   It waits for the program to close, runs the installer quietly, shows how far it is, and opens the program again. */
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdio.h>
#ifndef TOTAL
#define TOTAL 260000000.0
#endif
#define NAME L"Prime Mechanical PDF Editor"
#define NAVY RGB(40,56,144)
#define GDIP(f) __declspec(dllimport) int __stdcall f
GDIP(GdiplusStartup)(ULONG_PTR*, void*, void*); GDIP(GdipCreateFromHDC)(HDC, void**); GDIP(GdipDeleteGraphics)(void*); GDIP(GdipSetSmoothingMode)(void*, int);
GDIP(GdipCreateSolidFill)(DWORD, void**); GDIP(GdipDeleteBrush)(void*); GDIP(GdipCreatePath)(int, void**); GDIP(GdipDeletePath)(void*); GDIP(GdipAddPathArc)(void*, float, float, float, float, float, float); GDIP(GdipClosePathFigure)(void*); GDIP(GdipFillPath)(void*, void*, void*);
static wchar_t setup[1024], dir[1024], version[64], line[400] = L"Closing the program...", under[400] = L"The program opens again by itself with your files. Your files and settings aren\u2019t touched.";
static double part = 0; static int state = 0, dpi = 96, hot = 0; static HFONT f1, f2, f3, f4, f5; static HANDLE app; static HWND win;   /* state: 0 working, 1 failed, 2 done */
static int S(double v) { return (int)(v*dpi/96+.5); }
static HFONT font(const wchar_t *face, double px, int w) { return CreateFontW(-S(px), 0, 0, 0, w, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, face); }
static RECT button(void) { RECT r = { S(388), S(176), S(476), S(208) }; return r; }
static void pill(void *g, double x, double y, double w, double h, double r, DWORD c) {
    void *p, *b; float d = (float)(2*r); if (w < d) w = d; GdipCreatePath(0, &p); GdipCreateSolidFill(c, &b);
    GdipAddPathArc(p, x, y, d, d, 180, 90); GdipAddPathArc(p, x+w-d, y, d, d, 270, 90); GdipAddPathArc(p, x+w-d, y+h-d, d, d, 0, 90); GdipAddPathArc(p, x, y+h-d, d, d, 90, 90); GdipClosePathFigure(p); GdipFillPath(g, b, p); GdipDeletePath(p); GdipDeleteBrush(b);
}
static int put(HDC d, HFONT f, COLORREF c, double x, double y, double x2, double y2, const wchar_t *t, UINT how) { RECT r = { S(x), S(y), S(x2), S(y2) }; SIZE z; SelectObject(d, f); SetTextColor(d, c); DrawTextW(d, t, -1, &r, how|DT_NOPREFIX); GetTextExtentPoint32W(d, t, (int)wcslen(t), &z); return z.cx; }
static void paint(HDC to) {
    RECT r, q; GetClientRect(win, &r); HDC d = CreateCompatibleDC(to); HBITMAP m = CreateCompatibleBitmap(to, r.right, r.bottom); HGDIOBJ was = SelectObject(d, m); HBRUSH b; void *g; wchar_t t[200]; int w;
    FillRect(d, &r, (HBRUSH)GetStockObject(WHITE_BRUSH)); q = r; q.bottom = S(66); b = CreateSolidBrush(NAVY); FillRect(d, &q, b); DeleteObject(b); q.top = S(66); q.bottom = S(69); b = CreateSolidBrush(RGB(240,31,36)); FillRect(d, &q, b); DeleteObject(b);
    SetBkMode(d, TRANSPARENT); w = put(d, f1, RGB(255,255,255), 24, 12, 300, 42, L"PRIME", DT_SINGLELINE); put(d, f2, RGB(255,255,255), 24+w*96.0/dpi+7, 12, 480, 42, L"Mechanical", DT_SINGLELINE); put(d, f5, RGB(201,208,238), 24, 40, 480, 60, L"PDF Editor", DT_SINGLELINE);
    _snwprintf(t, 199, state == 1 ? L"The update to %s didn\u2019t go in" : L"Updating to %s", version); put(d, f3, NAVY, 24, 84, 480, 110, t, DT_SINGLELINE); put(d, f4, RGB(29,38,80), 24, 112, 476, state == 1 ? 178 : 134, line, state == 1 ? DT_WORDBREAK : DT_SINGLELINE|DT_END_ELLIPSIS);
    GdipCreateFromHDC(d, &g); GdipSetSmoothingMode(g, 4);
    if (state == 1) { RECT k = button(); pill(g, k.left, k.top, k.right-k.left, k.bottom-k.top, S(6), hot ? 0xFF33449F : 0xFF283890); GdipDeleteGraphics(g); SelectObject(d, f3); SetTextColor(d, RGB(255,255,255)); SelectObject(d, f4); DrawTextW(d, L"Close", -1, &k, DT_CENTER|DT_VCENTER|DT_SINGLELINE); }
    else { pill(g, S(24), S(146), S(404), S(10), S(10)/2.0, 0xFFE6E9F2); if (part > 0) pill(g, S(24), S(146), S(404)*part, S(10), S(10)/2.0, 0xFF283890); GdipDeleteGraphics(g); _snwprintf(t, 199, L"%d%%", (int)(part*100)); put(d, f3, NAVY, 430, 139, 476, 163, t, DT_RIGHT|DT_SINGLELINE); put(d, f5, RGB(91,98,117), 24, 170, 476, 210, under, DT_WORDBREAK); }
    b = CreateSolidBrush(RGB(200,206,221)); FrameRect(d, &r, b); DeleteObject(b); BitBlt(to, 0, 0, r.right, r.bottom, d, 0, 0, SRCCOPY); SelectObject(d, was); DeleteObject(m); DeleteDC(d);
}
static void show(const wchar_t *t, double p) { if (t) wcsncpy(line, t, 399); if (p > part) part = p; InvalidateRect(win, NULL, FALSE); }
static void open_program(void) {
    static wchar_t e[1200]; STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi; wchar_t c[1300]; _snwprintf(e, 1199, L"%s\\" NAME L".exe", dir); _snwprintf(c, 1299, L"\"%s\"", e); AllowSetForegroundWindow(ASFW_ANY);
    if (CreateProcessW(e, c, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) { CloseHandle(pi.hThread); WaitForSingleObject(pi.hProcess, 20000); CloseHandle(pi.hProcess); }
}
static void failed(const wchar_t *t) { state = 1; show(t, 0); FlashWindow(win, TRUE); }
static DWORD WINAPI work(void *x) {
    STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi; wchar_t c[1200]; IO_COUNTERS io; DWORD code = 1; double p;
    if (app && WaitForSingleObject(app, 60000) != WAIT_OBJECT_0) { failed(L"The program is still open. Save your work and close it, then open it again and press Update now."); return 0; }
    Sleep(300); show(L"Unpacking the new version...", .02); _snwprintf(c, 1199, L"\"%s\" /S", setup);
    if (!CreateProcessW(setup, c, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) { failed(L"The installer could not be started. Nothing was changed. Close this, then try again later."); return 0; }
    while (WaitForSingleObject(pi.hProcess, 120) == WAIT_TIMEOUT) if (GetProcessIoCounters(pi.hProcess, &io)) { p = io.WriteTransferCount/(double)TOTAL; if (p > 1) p = 1; show(p < .5 ? L"Unpacking the new version..." : L"Putting in the new files...", .02+.95*p); }
    if (GetProcessIoCounters(pi.hProcess, &io)) { HANDLE f; char s[80]; DWORD n; wchar_t l[1100]; GetModuleFileNameW(NULL, l, 1000); wcscat(l, L".log"); f = CreateFileW(l, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL); if (f != INVALID_HANDLE_VALUE) { sprintf(s, "wrote %.0f of %.0f", (double)io.WriteTransferCount, (double)TOTAL); WriteFile(f, s, (DWORD)strlen(s), &n, NULL); CloseHandle(f); } }
    GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    if (code) { failed(L"The installer stopped before it was done. Close this to open the program again. If it doesn\u2019t open, run the installer from the download page."); return 0; }
    show(L"Opening the program...", 1); open_program(); state = 2; PostMessageW(win, WM_CLOSE, 0, 0); return 0;
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    POINT p = { (short)LOWORD(l), (short)HIWORD(l) }; RECT k = button(); PAINTSTRUCT s;
    switch (m) {
    case WM_PAINT: BeginPaint(h, &s); paint(s.hdc); EndPaint(h, &s); return 0;
    case WM_ERASEBKGND: return 1;
    case WM_NCHITTEST: ScreenToClient(h, &p); return state == 1 && PtInRect(&k, p) ? HTCLIENT : HTCAPTION;
    case WM_SETCURSOR: { int on = LOWORD(l) == HTCLIENT; if (on != hot) { hot = on; InvalidateRect(h, NULL, FALSE); } SetCursor(LoadCursorW(NULL, (LPCWSTR)(on ? IDC_HAND : IDC_ARROW))); return 1; }
    case WM_LBUTTONUP: case WM_KEYDOWN: if (state == 1 && (m == WM_LBUTTONUP || w == VK_RETURN || w == VK_ESCAPE)) { ShowWindow(h, SW_HIDE); open_program(); state = 2; PostMessageW(h, WM_CLOSE, 0, 0); } return 0;
    case WM_CLOSE: if (state == 1) { ShowWindow(h, SW_HIDE); open_program(); state = 2; } if (state == 2) DestroyWindow(h); return 0;   /* not while the files are being replaced */
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, w, l);
}
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int how) {
    int n; wchar_t **a = CommandLineToArgvW(GetCommandLineW(), &n), me[1024], f[1100], *s; MSG m; WNDCLASSW c = { 0 }; ULONG_PTR g; struct { UINT32 v; void *a; BOOL b, c; } in = { 1 }; RECT r;
    if (n < 5) return 2;
    wcsncpy(setup, a[1], 1023); app = OpenProcess(SYNCHRONIZE, FALSE, wcstoul(a[2], NULL, 10)); wcsncpy(dir, a[3], 1023); wcsncpy(version, a[4], 63);
    { BOOL (WINAPI *aware)(HANDLE) = (void*)GetProcAddress(GetModuleHandleW(L"user32"), "SetProcessDpiAwarenessContext"); if (!aware || !aware((HANDLE)-2)) SetProcessDPIAware(); } { HDC d = GetDC(NULL); dpi = GetDeviceCaps(d, LOGPIXELSX); ReleaseDC(NULL, d); }
    GdiplusStartup(&g, &in, NULL); GetModuleFileNameW(NULL, me, 1023); if ((s = wcsrchr(me, L'\\'))) *s = 0;
    { const wchar_t *N[] = { L"Bold", L"Regular", L"SemiBold", L"Medium" }; int i; for (i = 0; i < 4; i++) { _snwprintf(f, 1099, L"%s\\Barlow-%s.ttf", me, N[i]); AddFontResourceExW(f, FR_PRIVATE, NULL); } }
    f1 = font(L"Barlow", 24, FW_BOLD); f2 = font(L"Barlow", 24, FW_NORMAL); f3 = font(L"Barlow SemiBold", 18, FW_SEMIBOLD); f4 = font(L"Barlow", 15, FW_NORMAL); f5 = font(L"Barlow", 14, FW_NORMAL);
    c.lpfnWndProc = proc; c.hInstance = h; c.lpszClassName = L"PrimeUpdate"; c.hIcon = LoadIconW(h, MAKEINTRESOURCEW(1)); c.style = CS_DROPSHADOW; RegisterClassW(&c); SystemParametersInfoW(SPI_GETWORKAREA, 0, &r, 0);
    win = CreateWindowExW(WS_EX_APPWINDOW, L"PrimeUpdate", L"Updating " NAME, WS_POPUP|WS_SYSMENU|WS_MINIMIZEBOX, (r.left+r.right-S(500))/2, (r.top+r.bottom-S(222))/2, S(500), S(222), NULL, NULL, h, NULL);
    ShowWindow(win, SW_SHOW); SetForegroundWindow(win); UpdateWindow(win); CloseHandle(CreateThread(NULL, 0, work, NULL, 0, NULL));
    while (GetMessageW(&m, NULL, 0, 0) > 0) { TranslateMessage(&m); DispatchMessageW(&m); }
    return 0;
}
