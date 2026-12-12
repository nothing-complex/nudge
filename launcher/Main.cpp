#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <string>

namespace {
constexpr wchar_t TrayClass[] = L"PanelBeaterTray";
constexpr wchar_t AppName[] = L"Nudge";
constexpr UINT TrayCallback = WM_APP + 1;

int show_error(const wchar_t* message)
{
    MessageBoxW(nullptr, message, AppName, MB_OK | MB_ICONERROR);
    return 1;
}
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int)
{
    // Reuse the running app when the desktop or taskbar launcher is clicked.
    if (HWND tray = FindWindowW(TrayClass, AppName)) {
        DWORD owner = 0;
        GetWindowThreadProcessId(tray, &owner);
        AllowSetForegroundWindow(owner);
        return PostMessageW(tray, TrayCallback, 0, WM_LBUTTONDBLCLK) ? 0 : 1;
    }
    if (FindWindowW(TrayClass, L"Panel Beater")) {
        return show_error(L"Exit Panel Beater from the notification area, then open Nudge.");
    }

    std::wstring location(32768, L'\0');
    const DWORD length = GetModuleFileNameW(nullptr, location.data(), static_cast<DWORD>(location.size()));
    if (!length || length >= location.size()) {
        return show_error(L"Windows could not find the Nudge installation folder.");
    }
    location.resize(length);
    const auto separator = location.find_last_of(L"\\/");
    if (separator == std::wstring::npos) {
        return show_error(L"Windows could not find the Nudge installation folder.");
    }
    const auto folder = location.substr(0, separator);
    if (GetFileAttributesW((folder + L"\\Run-Nudge.cmd").c_str()) == INVALID_FILE_ATTRIBUTES) {
        return show_error(L"Run Nudge from its application folder.");
    }

    wchar_t system[MAX_PATH] = {};
    const UINT system_length = GetSystemDirectoryW(system, MAX_PATH);
    if (!system_length || system_length >= MAX_PATH) {
        return show_error(L"Windows could not locate its command launcher.");
    }
    const std::wstring command = std::wstring(system) + L"\\cmd.exe";
    // Explicit relative path also works with NoDefaultCurrentDirectoryInExePath set.
    // CreateProcessW sets the application folder as cwd, keeping its name out of cmd syntax.
    std::wstring arguments = L"\"" + command + L"\" /d /c .\\Run-Nudge.cmd --app-launch";
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(command.c_str(), arguments.data(), nullptr, nullptr, FALSE,
                        CREATE_NO_WINDOW, nullptr, folder.c_str(), &startup, &process)) {
        return show_error(L"Windows could not start Nudge.");
    }
    CloseHandle(process.hThread);
    const DWORD wait = WaitForSingleObject(process.hProcess, 15000);
    DWORD exit_code = 0;
    if (wait == WAIT_OBJECT_0) {
        GetExitCodeProcess(process.hProcess, &exit_code);
    }
    CloseHandle(process.hProcess);
    switch (exit_code) {
    case 0:
        return 0;
    case 20:
        return show_error(L"Nudge could not find a usable Python 3.12 or newer. Install Python with Tcl/Tk support, then reopen Nudge.");
    case 21:
        return show_error(L"The Python installation Nudge found could not start Tcl/Tk. Enable Tcl/Tk and IDLE in the Python installer.");
    case 22:
        return show_error(L"Nudge could not find its Resolve feedback helper. Reinstall Nudge or extract the entire portable ZIP.");
    default:
        return show_error(L"Nudge could not start. Open Command Prompt in the Nudge folder and run Run-Nudge.cmd --check-startup to see details.");
    }
}
