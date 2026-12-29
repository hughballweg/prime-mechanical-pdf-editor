/* Starts the Python program that sits next to this file, passing on any files to open. */
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int show) {
    static wchar_t dir[MAX_PATH*4], cmd[32768], exe[MAX_PATH*4]; wchar_t *s; STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi; DWORD code = 0;
    GetModuleFileNameW(NULL, dir, MAX_PATH*4); s = wcsrchr(dir, L'\\'); if (s) *s = 0;
    _snwprintf(exe, MAX_PATH*4-1, L"%s\\python\\pythonw.exe", dir); _snwprintf(cmd, 32767, L"\"%s\" -E -s \"%s\\app\\main.py\" %s", exe, dir, args ? args : L"");
    SetEnvironmentVariableW(L"PYTHONHOME", NULL); SetEnvironmentVariableW(L"PYTHONPATH", NULL); AllowSetForegroundWindow(ASFW_ANY);
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) { MessageBoxW(NULL, L"The program could not start because some of its files are missing. Please run the installer again.", L"Prime Mechanical PDF Editor", MB_ICONERROR); return 1; }
    WaitForInputIdle(pi.hProcess, 15000); CloseHandle(pi.hThread); CloseHandle(pi.hProcess); return code;
}
