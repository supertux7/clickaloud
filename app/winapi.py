"""The plain Windows calls: screens, windows, pictures, mouse and keys. Only imported on Windows."""
import ctypes, os, re, threading, time
from ctypes import wintypes as t

import numpy as np

user32, gdi32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32", use_last_error=True)
kernel32, dwmapi = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("dwmapi")
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, t.HWND, t.UINT, t.WPARAM, t.LPARAM)
ENUMPROC = ctypes.WINFUNCTYPE(t.BOOL, t.HWND, t.LPARAM)
MONITORPROC = ctypes.WINFUNCTYPE(t.BOOL, t.HMONITOR, t.HDC, ctypes.POINTER(t.RECT), t.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", t.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", t.HINSTANCE),
                ("hIcon", t.HICON), ("hCursor", t.HANDLE), ("hbrBackground", t.HBRUSH), ("lpszMenuName", t.LPCWSTR), ("lpszClassName", t.LPCWSTR)]


class HEADER(ctypes.Structure):
    _fields_ = [("biSize", t.DWORD), ("biWidth", t.LONG), ("biHeight", t.LONG), ("biPlanes", t.WORD), ("biBitCount", t.WORD), ("biCompression", t.DWORD),
                ("biSizeImage", t.DWORD), ("biXPelsPerMeter", t.LONG), ("biYPelsPerMeter", t.LONG), ("biClrUsed", t.DWORD), ("biClrImportant", t.DWORD),
                ("colors", t.DWORD * 3)]


class BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", t.DWORD), ("rcMonitor", t.RECT), ("rcWork", t.RECT), ("dwFlags", t.DWORD)]


class LASTINPUT(ctypes.Structure):
    _fields_ = [("cbSize", t.UINT), ("dwTime", t.DWORD)]


class GUITHREAD(ctypes.Structure):
    _fields_ = [("cbSize", t.DWORD), ("flags", t.DWORD), ("hwndActive", t.HWND), ("hwndFocus", t.HWND), ("hwndCapture", t.HWND),
                ("hwndMenuOwner", t.HWND), ("hwndMoveSize", t.HWND), ("hwndCaret", t.HWND), ("rcCaret", t.RECT)]


class MOUSE(ctypes.Structure):
    _fields_ = [("dx", t.LONG), ("dy", t.LONG), ("data", t.DWORD), ("flags", t.DWORD), ("time", t.DWORD), ("extra", ctypes.c_size_t)]


class KEY(ctypes.Structure):
    _fields_ = [("vk", t.WORD), ("scan", t.WORD), ("flags", t.DWORD), ("time", t.DWORD), ("extra", ctypes.c_size_t)]


class EITHER(ctypes.Union):
    _fields_ = [("mi", MOUSE), ("ki", KEY)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", t.DWORD), ("u", EITHER)]


def declare(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, args


P, INT = ctypes.POINTER, ctypes.c_int
for name, result, *args in (
        ("DefWindowProcW", LRESULT, t.HWND, t.UINT, t.WPARAM, t.LPARAM), ("RegisterClassW", t.ATOM, P(WNDCLASSW)),
        ("CreateWindowExW", t.HWND, t.DWORD, t.LPCWSTR, t.LPCWSTR, t.DWORD, INT, INT, INT, INT, t.HWND, t.HMENU, t.HINSTANCE, t.LPVOID),
        ("UpdateLayeredWindow", t.BOOL, t.HWND, t.HDC, P(t.POINT), P(t.SIZE), t.HDC, P(t.POINT), t.COLORREF, P(BLEND), t.DWORD),
        ("GetDC", t.HDC, t.HWND), ("ReleaseDC", INT, t.HWND, t.HDC), ("ShowWindow", t.BOOL, t.HWND, INT),
        ("SetWindowPos", t.BOOL, t.HWND, t.HWND, INT, INT, INT, INT, t.UINT), ("PeekMessageW", t.BOOL, t.LPVOID, t.HWND, t.UINT, t.UINT, t.UINT),
        ("DispatchMessageW", LRESULT, t.LPVOID), ("SetWindowDisplayAffinity", t.BOOL, t.HWND, t.DWORD),
        ("EnumWindows", t.BOOL, ENUMPROC, t.LPARAM), ("EnumDisplayMonitors", t.BOOL, t.HDC, P(t.RECT), MONITORPROC, t.LPARAM),
        ("GetMonitorInfoW", t.BOOL, t.HMONITOR, P(MONITORINFO)), ("MonitorFromPoint", t.HMONITOR, t.POINT, t.DWORD),
        ("IsWindowVisible", t.BOOL, t.HWND), ("IsWindow", t.BOOL, t.HWND), ("IsIconic", t.BOOL, t.HWND), ("IsZoomed", t.BOOL, t.HWND), ("IsWindowEnabled", t.BOOL, t.HWND),
        ("GetWindowTextW", INT, t.HWND, t.LPWSTR, INT), ("GetClassNameW", INT, t.HWND, t.LPWSTR, INT), ("GetWindowRect", t.BOOL, t.HWND, P(t.RECT)),
        ("GetWindowThreadProcessId", t.DWORD, t.HWND, P(t.DWORD)), ("GetAncestor", t.HWND, t.HWND, t.UINT), ("GetWindow", t.HWND, t.HWND, t.UINT),
        ("GetLastActivePopup", t.HWND, t.HWND), ("GetForegroundWindow", t.HWND), ("SetForegroundWindow", t.BOOL, t.HWND),
        ("WindowFromPoint", t.HWND, t.POINT), ("ScreenToClient", t.BOOL, t.HWND, P(t.POINT)), ("GetWindowLongW", t.LONG, t.HWND, INT),
        ("PostMessageW", t.BOOL, t.HWND, t.UINT, t.WPARAM, t.LPARAM), ("SendInput", t.UINT, t.UINT, P(INPUT), INT), ("GetCursorPos", t.BOOL, P(t.POINT)),
        ("SetCursorPos", t.BOOL, INT, INT), ("GetLastInputInfo", t.BOOL, P(LASTINPUT)), ("GetGUIThreadInfo", t.BOOL, t.DWORD, P(GUITHREAD)),
        ("IsHungAppWindow", t.BOOL, t.HWND), ("SetWindowLongW", t.LONG, t.HWND, INT, t.LONG), ("SetLayeredWindowAttributes", t.BOOL, t.HWND, t.DWORD, ctypes.c_ubyte, t.DWORD),
        ("ChildWindowFromPointEx", t.HWND, t.HWND, t.POINT, t.UINT), ("AttachThreadInput", t.BOOL, t.DWORD, t.DWORD, t.BOOL), ("BringWindowToTop", t.BOOL, t.HWND),
        ("SwitchToThisWindow", None, t.HWND, t.BOOL), ("OpenClipboard", t.BOOL, t.HWND), ("CloseClipboard", t.BOOL), ("EmptyClipboard", t.BOOL),
        ("GetClipboardData", t.HANDLE, t.UINT), ("SetClipboardData", t.HANDLE, t.UINT, t.HANDLE), ("EnumClipboardFormats", t.UINT, t.UINT), ("GetClipboardFormatNameW", INT, t.UINT, t.LPWSTR, INT),
        ("IsClipboardFormatAvailable", t.BOOL, t.UINT), ("RegisterClipboardFormatW", t.UINT, t.LPCWSTR), ("ShowWindowAsync", t.BOOL, t.HWND, INT), ("MapVirtualKeyW", t.UINT, t.UINT, t.UINT), ("PrintWindow", t.BOOL, t.HWND, t.HDC, t.UINT), ("GetSystemMetrics", INT, INT)):
    declare(user32, name, result, *args)
for name, result, *args in (
        ("CreateCompatibleDC", t.HDC, t.HDC), ("CreateDIBSection", t.HBITMAP, t.HDC, P(HEADER), t.UINT, P(t.LPVOID), t.HANDLE, t.DWORD),
        ("SelectObject", t.HGDIOBJ, t.HDC, t.HGDIOBJ), ("DeleteObject", t.BOOL, t.HGDIOBJ), ("DeleteDC", t.BOOL, t.HDC),
        ("BitBlt", t.BOOL, t.HDC, INT, INT, INT, INT, t.HDC, INT, INT, t.DWORD)):
    declare(gdi32, name, result, *args)
declare(user32, "FindWindowExW", t.HWND, t.HWND, t.HWND, t.LPCWSTR, t.LPCWSTR)
declare(kernel32, "GetModuleHandleW", t.HMODULE, t.LPCWSTR)
declare(kernel32, "GetTickCount", t.DWORD)
declare(kernel32, "GetCurrentThreadId", t.DWORD)
declare(kernel32, "GlobalAlloc", t.HANDLE, t.UINT, ctypes.c_size_t)
declare(kernel32, "GlobalLock", t.LPVOID, t.HANDLE)
declare(kernel32, "GlobalUnlock", t.BOOL, t.HANDLE)
declare(kernel32, "GlobalSize", ctypes.c_size_t, t.HANDLE)
declare(kernel32, "OpenProcess", t.HANDLE, t.DWORD, t.BOOL, t.DWORD)
declare(kernel32, "CloseHandle", t.BOOL, t.HANDLE)
declare(kernel32, "GetCurrentProcess", t.HANDLE)
declare(advapi32, "OpenProcessToken", t.BOOL, t.HANDLE, t.DWORD, P(t.HANDLE))
declare(advapi32, "GetTokenInformation", t.BOOL, t.HANDLE, ctypes.c_int, t.LPVOID, t.DWORD, P(t.DWORD))
declare(advapi32, "GetSidSubAuthorityCount", P(ctypes.c_ubyte), t.LPVOID)
declare(advapi32, "GetSidSubAuthority", P(t.DWORD), t.LPVOID, t.DWORD)
declare(kernel32, "QueryFullProcessImageNameW", t.BOOL, t.HANDLE, t.DWORD, t.LPWSTR, P(t.DWORD))
declare(dwmapi, "DwmGetWindowAttribute", ctypes.c_long, t.HWND, t.DWORD, t.LPVOID, t.DWORD)


def dpi_aware():
    """This thread counts in real pixels, on every screen."""
    try:
        user32.SetThreadDpiAwarenessContext.restype = t.LPVOID
        user32.SetThreadDpiAwarenessContext(t.LPVOID(-4))
    except AttributeError:
        pass


def scale_at(x, y):
    try:
        a, b = t.UINT(96), t.UINT(96)
        m = user32.MonitorFromPoint(t.POINT(int(x), int(y)), 2)
        shcore = ctypes.WinDLL("shcore")
        declare(shcore, "GetDpiForMonitor", ctypes.c_long, t.HMONITOR, INT, P(t.UINT), P(t.UINT))
        shcore.GetDpiForMonitor(m, 0, ctypes.byref(a), ctypes.byref(b))
        return max(1.0, min(2.2, a.value / 96))
    except (OSError, AttributeError):
        return 1.0


# ---- pictures ----
class Canvas:
    """A bitmap in memory that Windows can draw on."""

    def __init__(self, w, h):
        self.w, self.h, self.screen = w, h, user32.GetDC(None)
        self.dc = gdi32.CreateCompatibleDC(self.screen)
        head = HEADER(biSize=40, biWidth=w, biHeight=-h, biPlanes=1, biBitCount=32)
        self.bits = t.LPVOID()
        self.bmp = gdi32.CreateDIBSection(self.dc, ctypes.byref(head), 0, ctypes.byref(self.bits), None, 0)
        if not self.bmp:
            self.close()
            raise OSError("no memory for the picture")
        self.old = gdi32.SelectObject(self.dc, self.bmp)

    def close(self):
        if self.bmp:
            gdi32.SelectObject(self.dc, self.old)
            gdi32.DeleteObject(self.bmp)
        gdi32.DeleteDC(self.dc)
        user32.ReleaseDC(None, self.screen)

    def pixels(self):
        a = np.frombuffer(ctypes.string_at(self.bits, self.w * self.h * 4), np.uint8)
        return a.reshape(self.h, self.w, 4)[:, :, :3].copy()


def show_picture(hwnd, bits, w, h, x, y):
    c = Canvas(w, h)
    try:
        data = bytes(bits)
        ctypes.memmove(c.bits, data, len(data))
        user32.UpdateLayeredWindow(hwnd, c.screen, ctypes.byref(t.POINT(x, y)), ctypes.byref(t.SIZE(w, h)), c.dc, ctypes.byref(t.POINT(0, 0)), 0,
                                   ctypes.byref(BLEND(0, 0, 255, 1)), 2)
        user32.SetWindowPos(hwnd, t.HWND(-1), 0, 0, 0, 0, 0x13)     # stays on top
    finally:
        c.close()


def grab(rect):
    """The screen inside (left, top, width, height) as a BGR picture."""
    x, y, w, h = (int(v) for v in rect)
    c = Canvas(w, h)
    try:
        gdi32.BitBlt(c.dc, 0, 0, w, h, c.screen, x, y, 0x00CC0020)
        return c.pixels()
    finally:
        c.close()


def grab_window(hwnd):
    """A window, even when others cover it. None if it draws nothing."""
    _, _, w, h = rect_of(hwnd)
    if w < 2 or h < 2:
        return None
    c = Canvas(w, h)
    try:
        user32.PrintWindow(hwnd, c.dc, 2)
        a = c.pixels()
        return a if a[::9, ::9].std() > 1 else None
    finally:
        c.close()


# ---- screens and windows ----
def screens():
    """[{left, top, width, height, main}], the main screen first, then from left to right."""
    out = []

    @MONITORPROC
    def one(m, dc, r, extra):
        i = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
        if user32.GetMonitorInfoW(m, ctypes.byref(i)):
            a = i.rcMonitor
            out.append({"left": a.left, "top": a.top, "width": a.right - a.left, "height": a.bottom - a.top, "main": bool(i.dwFlags & 1)})
        return True
    user32.EnumDisplayMonitors(None, None, one, 0)
    return sorted(out, key=lambda s: (not s["main"], s["left"], s["top"]))


def move_to(hwnd, new, old):
    """Puts a window on another screen, at the same place and with the same size, as far as it fits. A maximized one is maximized there."""
    big = bool(user32.IsZoomed(hwnd))
    if big or user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
        time.sleep(0.12)
    x, y, a, b = rect_of(hwnd)
    if big:                                     # its normal size may belong to yet another screen
        x, y = old["left"] + old["width"] // 8, old["top"] + old["height"] // 8
    a, b = min(a, new["width"]), min(b, new["height"] - 48)
    x = new["left"] + max(0, min(int((x - old["left"]) * new["width"] / old["width"]), new["width"] - a))
    y = new["top"] + max(0, min(int((y - old["top"]) * new["height"] / old["height"]), new["height"] - 48 - b))
    for _ in range(2):                          # the second time with the scaling of that screen
        user32.SetWindowPos(hwnd, None, int(x), int(y), int(a), int(b), 0x14)
        time.sleep(0.08)
    if big:
        user32.ShowWindow(hwnd, 3)
        time.sleep(0.15)


def text_of(hwnd, f=None):
    b = ctypes.create_unicode_buffer(400)
    (f or user32.GetWindowTextW)(hwnd, b, 400)
    return b.value


def class_of(hwnd):
    return text_of(hwnd, user32.GetClassNameW)


def rect_of(hwnd):
    """Without the invisible border of Windows 11."""
    r = t.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return 0, 0, 0, 0
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def pid_of(hwnd):
    p = t.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
    return p.value


names = {}


def app_of(hwnd):
    """The program's file name without .exe, in lower case."""
    pid = pid_of(hwnd)
    if pid not in names:
        h, b, n = kernel32.OpenProcess(0x1000, False, pid), ctypes.create_unicode_buffer(600), t.DWORD(600)
        if h:
            kernel32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n))
            kernel32.CloseHandle(h)
        if len(names) > 500:
            names.clear()
        names[pid] = b.value.rsplit("\\", 1)[-1].rsplit(".", 1)[0].lower()
    return names[pid]


def rights(process):
    """How much a program may do: 8192 is normal, 12288 is administrator. 0 if Windows does not say, -1 if it does not even let us ask."""
    token, need, buf = t.HANDLE(), t.DWORD(), ctypes.create_string_buffer(64)
    if not advapi32.OpenProcessToken(process, 8, ctypes.byref(token)):
        return -1 if ctypes.get_last_error() == 5 else 0
    try:
        if not advapi32.GetTokenInformation(token, 25, buf, 64, ctypes.byref(need)):
            return 0
        sid = ctypes.cast(buf, P(ctypes.c_void_p))[0]
        last = advapi32.GetSidSubAuthorityCount(sid)[0] - 1
        return advapi32.GetSidSubAuthority(sid, last)[0]
    finally:
        kernel32.CloseHandle(token)


def guarded(hwnd):
    """Does this window belong to a program with administrator rights, while we have none? Then Windows throws away every click and key of ours."""
    try:
        h = kernel32.OpenProcess(0x1000, False, pid_of(hwnd))
        if not h:
            return False
        try:
            theirs, ours = rights(h), rights(kernel32.GetCurrentProcess())
        finally:
            kernel32.CloseHandle(h)
        return ours > 0 and (theirs == -1 or theirs > ours)
    except Exception:
        return False


def path_of(hwnd):
    """The whole path of the program that owns this window."""
    h, b, n = kernel32.OpenProcess(0x1000, False, pid_of(hwnd)), ctypes.create_unicode_buffer(600), t.DWORD(600)
    if h:
        kernel32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n))
        kernel32.CloseHandle(h)
    return b.value


def cloaked(hwnd):
    """Is it on another desktop, or a sleeping store app?"""
    v = t.DWORD()
    return dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(v), 4) == 0 and v.value != 0


def all_windows():
    """Every visible top window, from front to back."""
    out = []

    @ENUMPROC
    def one(h, extra):
        if user32.IsWindowVisible(h) and not cloaked(h):
            out.append(h)
        return True
    user32.EnumWindows(one, 0)
    return out


def root(hwnd):
    return user32.GetAncestor(hwnd, 2) if hwnd else None


# ---- our own window is not there for the AI ----
def own():
    """The app's own windows, without the pointer."""
    me = os.getpid()
    return [h for h in all_windows() if pid_of(h) == me and class_of(h) != "HandsPointer"]


def unseen(on):
    """While it works, our window is missing in every picture that is taken of the screen. You still see it."""
    for h in own():
        user32.SetWindowDisplayAffinity(h, 0x11 if on else 0)


class Ghost:
    """with ghost: clicks go through our own window to what is behind it. Only for the moment of a click, so you can still use it."""

    def __enter__(self):
        self.was = []
        for h in own():
            style = user32.GetWindowLongW(h, -20)
            if not style & 0x80000:             # Windows only does this for layered windows. It looks the same.
                style |= 0x80000
                user32.SetWindowLongW(h, -20, style)
                user32.SetLayeredWindowAttributes(h, 0, 255, 2)
            user32.SetWindowLongW(h, -20, style | 0x20)
            self.was.append((h, style))

    def __exit__(self, *e):
        for h, style in self.was:
            user32.SetWindowLongW(h, -20, style & ~0x20)


ghost = Ghost()


def window_at(x, y):
    """The window at this place, as if ours was not there."""
    p = t.POINT(int(x), int(y))
    h = user32.WindowFromPoint(p)
    if not h or pid_of(h) != os.getpid():
        return h
    me = os.getpid()
    for h in all_windows():
        a, b, c, d = rect_of(h)
        if pid_of(h) == me or not (a <= p.x < a + c and b <= p.y < b + d) or user32.GetWindowLongW(h, -20) & 0x20 or user32.IsIconic(h):
            continue
        while True:                             # the part of that window that is there
            q = t.POINT(p.x, p.y)
            user32.ScreenToClient(h, ctypes.byref(q))
            inner = user32.ChildWindowFromPointEx(h, q, 7)
            if not inner or inner == h:
                return h
            h = inner
    return None


def in_view(hwnd):
    """Can you see most of this window, or do others cover it?"""
    if user32.IsIconic(hwnd):
        return False
    x, y, w, h = rect_of(hwnd)
    seen = sum(root(window_at(x + w * i / 6, y + h * j / 6)) == hwnd for i in (1, 3, 5) for j in (1, 3, 5))
    return seen >= 6


# ---- mouse and keys. Only borrowed for a moment when a program does not listen to anything else ----
KEYS = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "windows": 0x5B, "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
        "tab": 0x09, "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "space": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "printscreen": 0x2C, "playpause": 0xB3, "nexttrack": 0xB0, "previoustrack": 0xB1,
        "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD, "mute": 0xAD, "+": 0xBB, "plus": 0xBB, "-": 0xBD, "minus": 0xBD, ",": 0xBC, ".": 0xBE, "/": 0xBF}
WIDE = {0x2E, 0x2D, 0x26, 0x28, 0x25, 0x27, 0x24, 0x23, 0x21, 0x22, 0x5B, 0xB3, 0xB0, 0xB1, 0xAF, 0xAE, 0xAD}
MEDIA = {0xB3, 0xB0, 0xB1, 0xAF, 0xAE, 0xAD}


def key_codes(combo):
    out = []
    for k in [x for x in combo.lower().replace(" ", "").replace("++", "+plus").split("+") if x]:
        if k in KEYS:
            out.append(KEYS[k])
        elif len(k) == 1 and k.isascii() and k.isalnum():
            out.append(ord(k.upper()))
        elif k[0] == "f" and k[1:].isdigit() and 1 <= int(k[1:]) <= 24:
            out.append(0x6F + int(k[1:]))
        else:
            raise ValueError(f"there is no key called {k}")
    if not out:
        raise ValueError("no key given")
    return out


def key(vk=0, scan=0, flags=0):
    i = INPUT(type=1)
    i.u.ki = KEY(vk, scan, flags, 0, 0)
    return i


def mouse(flags, data=0, dx=0, dy=0):
    i = INPUT(type=0)
    i.u.mi = MOUSE(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
    return i


dead = set()                                    # threads of tasks that were stopped. They may not touch anything any more


def send(*items, up=False):
    """up: letting go of keys and buttons is always allowed, so nothing stays pressed."""
    if not up and threading.get_ident() in dead:
        raise OSError("stopped")
    if user32.SendInput(len(items), (INPUT * len(items))(*items), ctypes.sizeof(INPUT)) != len(items):
        raise OSError("Windows did not accept the input. That window probably runs as administrator.")


def press(combo):
    ks = key_codes(combo)
    down = [key(k, user32.MapVirtualKeyW(k, 0), 1 if k in WIDE else 0) for k in ks]
    send(*down)
    time.sleep(0.03)
    send(*[key(k, user32.MapVirtualKeyW(k, 0), 2 | (1 if k in WIDE else 0)) for k in reversed(ks)], up=True)


def copy(text):
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        raw = text.encode("utf-16-le") + b"\0\0"
        h = kernel32.GlobalAlloc(2, len(raw))
        ctypes.memmove(kernel32.GlobalLock(h), raw, len(raw))
        kernel32.GlobalUnlock(h)
        ok = bool(user32.SetClipboardData(13, h))
        user32.SetClipboardData(user32.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing"), kernel32.GlobalAlloc(2, 4))    # not in the Win+V list
        return ok
    finally:
        user32.CloseClipboard()


def saved_clipboard(most=80 << 20):
    """Everything that is copied, also pictures and files, as [(format, bytes)]. None if it can't be read right now."""
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return None
    out, f, size = [], 0, 0
    try:
        while f := user32.EnumClipboardFormats(f):
            if f in (2, 3, 9, 14) or 0x80 <= f <= 0x8E or 0x300 <= f <= 0x3FF:      # those are drawings, not memory. Windows makes them again
                continue
            name = ctypes.create_unicode_buffer(80)
            if user32.GetClipboardFormatNameW(f, name, 80) and name.value in ("DataObject", "Ole Private Data", "Link Source", "OwnerLink", "ObjectLink"):
                continue                        # only means something inside the program it was copied in
            h = user32.GetClipboardData(f)
            n = kernel32.GlobalSize(h) if h else 0
            p = kernel32.GlobalLock(h) if n else None
            if p:
                size += n
                if size > most:
                    return None
                out.append((f, ctypes.string_at(p, n)))
                kernel32.GlobalUnlock(h)
        return out
    finally:
        user32.CloseClipboard()


def put_back(saved):
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return
    try:
        user32.EmptyClipboard()
        for f, raw in saved:
            h = kernel32.GlobalAlloc(2, len(raw))
            ctypes.memmove(kernel32.GlobalLock(h), raw, len(raw))
            kernel32.GlobalUnlock(h)
            user32.SetClipboardData(f, h)
    finally:
        user32.CloseClipboard()


def paste(text):
    """Puts text in all at once, so no letter gets lost, and gives the clipboard back, whatever was in it."""
    old = saved_clipboard()
    if old is None or not copy(text.replace("\r\n", "\n").replace("\n", "\r\n")):
        return False
    press("ctrl+v")
    time.sleep(0.25)
    put_back(old)
    return True


def write(text, newline="shift+enter"):
    """Types any letters, without touching the clipboard. Not too fast, because some programs then repeat or lose letters."""
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n")):
        if n:
            press(newline)
        raw = line.encode("utf-16-le")
        units = [int.from_bytes(raw[i:i + 2], "little") for i in range(0, len(raw), 2)]
        for u in units:
            send(key(0, u, 4), key(0, u, 6))
            time.sleep(0.016)


def click(x, y, button="left", count=1):
    with ghost:
        click_here(x, y, button, count)


def click_here(x, y, button, count):
    user32.SetCursorPos(int(x), int(y))
    vx, vy, vw, vh = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
    send(mouse(0xC001, 0, int((x - vx) * 65535 / max(1, vw - 1)), int((y - vy) * 65535 / max(1, vh - 1))))
    time.sleep(0.06)                            # browsers want to see the mouse arrive first
    down, up = {"right": (8, 16), "middle": (32, 64)}.get(button, (2, 4))
    for _ in range(count):
        send(mouse(down))
        time.sleep(0.025)
        send(mouse(up), up=True)
        time.sleep(0.05)


def drag(x1, y1, x2, y2, stopped=lambda: False):
    """Holds the left button at the first place and lets go at the second, slowly enough that programs notice it."""
    with ghost:
        user32.SetCursorPos(int(x1), int(y1))
        time.sleep(0.08)
        send(mouse(2))
        try:
            time.sleep(0.12)
            for i in (6, 12, 20):               # first a little, that is how a drag starts
                user32.SetCursorPos(int(x1 + (i if x2 >= x1 else -i)), int(y1 + i))
                send(mouse(1))
                time.sleep(0.04)
            for i in range(1, 25):
                if stopped():
                    break
                part = i / 24
                user32.SetCursorPos(int(x1 + (x2 - x1) * part), int(y1 + (y2 - y1) * part))
                send(mouse(1, 0, 1 if i % 2 else -1, 0))       # a real little move, so the program gets told
                time.sleep(0.025)
            user32.SetCursorPos(int(x2), int(y2))
            send(mouse(1))
            time.sleep(0.3)
        finally:
            send(mouse(4), up=True)
        time.sleep(0.1)


def wheel(x, y, notches, pause=0.015):
    with ghost:
        user32.SetCursorPos(int(x), int(y))
        time.sleep(0.03)
        for _ in range(abs(notches)):
            send(mouse(0x0800, 120 if notches > 0 else -120))
            time.sleep(pause)
        time.sleep(0.03)


class FILEOP(ctypes.Structure):
    _fields_ = [("hwnd", t.HWND), ("what", t.UINT), ("source", ctypes.c_void_p), ("target", ctypes.c_void_p), ("flags", t.WORD), ("aborted", t.BOOL),
                ("names", ctypes.c_void_p), ("title", t.LPCWSTR)]


def recycle(paths):
    """Moves files and folders to the recycle bin. Windows asks by itself if something is too big for it."""
    buf = ctypes.create_unicode_buffer("\0".join(paths) + "\0")
    op = FILEOP(None, 3, ctypes.cast(buf, ctypes.c_void_p), None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.aborted


def browser_path(name):
    """The program file of an installed browser, by its name."""
    import winreg
    fits = re.compile(rf"\b{re.escape(name)}(?![a-z])", re.I)
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\Clients\StartMenuInternet") as all_:
                for i in range(winreg.QueryInfoKey(all_)[0]):
                    one = winreg.EnumKey(all_, i)
                    try:
                        cmd = winreg.QueryValue(all_, one + r"\shell\open\command").strip()
                    except OSError:
                        continue
                    exe = cmd.split('"')[1] if cmd.startswith('"') else cmd
                    if (fits.search(one) or fits.search(exe.rsplit("\\", 1)[-1])) and os.path.exists(exe):
                        return exe
        except OSError:
            pass
    return ""


def last_input():
    i = LASTINPUT(ctypes.sizeof(LASTINPUT), 0)
    user32.GetLastInputInfo(ctypes.byref(i))
    return i.dwTime


def front(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindowAsync(hwnd, 9)         # the normal way would wait for a program that hangs
    if user32.GetForegroundWindow() == hwnd:
        return True
    send(key(0x12), key(0x12, 0, 2))            # Windows only lets you change the front window after a key
    user32.SetForegroundWindow(hwnd)
    for go in range(3):
        for _ in range(10):
            if user32.GetForegroundWindow() == hwnd:
                return True
            time.sleep(0.02)
        if go == 0:                             # as if the program in front did it itself
            now = user32.GetForegroundWindow()
            other, me = user32.GetWindowThreadProcessId(now, None) if now and not user32.IsHungAppWindow(now) else 0, kernel32.GetCurrentThreadId()
            joined = other and other != me and user32.AttachThreadInput(me, other, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            if joined:
                user32.AttachThreadInput(me, other, False)
        elif go == 1:
            user32.SwitchToThisWindow(hwnd, True)
    return user32.GetForegroundWindow() == hwnd


class Borrow:
    """with borrow(window): the real mouse and keyboard are ours for a moment. Waits until you are not using them,
    then puts the mouse and your window back."""

    def __init__(self):
        self.lock, self.ours = threading.Lock(), 0

    def __call__(self, hwnd=None, keep=False, stopped=lambda: False):
        self.hwnd, self.keep, self.stopped = hwnd, keep, stopped
        return self

    def __enter__(self):
        self.lock.acquire()
        try:
            end = time.time() + 12
            while time.time() < end and not self.stopped():
                last = last_input()
                if last == self.ours or (kernel32.GetTickCount() - last) & 0xFFFFFFFF > 600:
                    break
                time.sleep(0.05)
            if self.stopped():
                raise OSError("stopped")
            if threading.get_ident() in dead:
                raise OSError("stopped")
            self.was = user32.GetForegroundWindow()
            p = t.POINT()
            user32.GetCursorPos(ctypes.byref(p))
            self.at = p.x, p.y
            if self.hwnd and not front(self.hwnd):
                raise OSError("Windows did not let me bring that window to the front")
        except BaseException:
            self.lock.release()
            raise

    def __exit__(self, *e):
        try:
            time.sleep(0.06)
            user32.SetCursorPos(*self.at)
            if self.was and self.hwnd and self.was != self.hwnd and not self.keep and user32.IsWindow(self.was) and \
                    user32.GetForegroundWindow() == self.hwnd:
                front(self.was)
            time.sleep(0.03)
            self.ours = last_input()
        finally:
            self.lock.release()


borrow = Borrow()
