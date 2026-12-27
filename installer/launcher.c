/* Clickaloud.exe: starts the app with the Python that was installed next to it, inside this process,
   so Windows shows one program with its own name and icon. */
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>

typedef int (*py_main)(int, wchar_t **);

static int fail(const wchar_t *text) {
    MessageBoxW(NULL, text, L"Clickaloud", MB_ICONWARNING | MB_OK);
    return 1;
}

int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR c, int d) {
    static wchar_t exe[2048], home[2048], dll[2048], script[2048];
    DWORD n = GetModuleFileNameW(NULL, exe, 1900);
    if (!n || n >= 1900) return fail(L"The folder name is too long.");
    wcscpy(home, exe);
    *wcsrchr(home, L'\\') = 0;
    SetCurrentDirectoryW(home);
    swprintf(script, 2048, L"%ls\\gui.py", home);
    wcscat(home, L"\\runtime");
    swprintf(dll, 2048, L"%ls\\python312.dll", home);
    SetEnvironmentVariableW(L"PYTHONHOME", home);       /* gui.py removes it again right away */
    SetEnvironmentVariableW(L"PYTHONPATH", NULL);
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
    SetDllDirectoryW(home);
    HMODULE py = LoadLibraryExW(dll, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!py) return fail(L"A part of Clickaloud is missing. Please run its Setup again, your settings and AI files are kept.");
    py_main start = (py_main)(void *)GetProcAddress(py, "Py_Main");
    if (!start) return fail(L"Clickaloud is damaged. Please run its Setup again.");
    int count = 0;
    wchar_t **given = CommandLineToArgvW(GetCommandLineW(), &count);
    wchar_t **args = (wchar_t **)LocalAlloc(LPTR, sizeof(wchar_t *) * (count + 2));
    args[0] = exe;
    args[1] = script;
    for (int i = 1; i < count; i++) args[i + 1] = given[i];
    return start(count + 1, args);
}
