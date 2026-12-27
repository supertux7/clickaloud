"""Types into a terminal window that the app opened itself, and reads what it shows. It talks to the terminal directly, so it does not
matter which window is in front. Runs as a small helper program: if the terminal gets closed, only this helper ends with it.
console.py PID, then on stdin what to type (JSON). Prints what the terminal shows as JSON."""
import ctypes, json, re, sys, time
from ctypes import wintypes as t

PROMPT = re.compile(r"^(PS )?[A-Za-z]:\\[^<>|]*>\s*$")


class Key(ctypes.Structure):
    _fields_ = [("down", t.BOOL), ("repeat", t.WORD), ("vk", t.WORD), ("scan", t.WORD), ("char", t.WCHAR), ("state", t.DWORD)]


class Record(ctypes.Structure):
    _fields_ = [("kind", t.WORD), ("key", Key)]


class Coord(ctypes.Structure):
    _fields_ = [("x", t.SHORT), ("y", t.SHORT)]


class Info(ctypes.Structure):
    _fields_ = [("size", Coord), ("cursor", Coord), ("look", t.WORD), ("window", t.SMALL_RECT), ("most", Coord)]


class Console:
    def __init__(self, pid):
        self.k, self.u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32")
        self.k.CreateFileW.restype = t.HANDLE
        self.k.CreateFileW.argtypes = [t.LPCWSTR, t.DWORD, t.DWORD, t.LPVOID, t.DWORD, t.DWORD, t.HANDLE]
        self.k.WriteConsoleInputW.argtypes = [t.HANDLE, ctypes.POINTER(Record), t.DWORD, ctypes.POINTER(t.DWORD)]
        self.k.GetConsoleScreenBufferInfo.argtypes = [t.HANDLE, ctypes.POINTER(Info)]
        self.k.ReadConsoleOutputCharacterW.argtypes = [t.HANDLE, t.LPWSTR, t.DWORD, Coord, ctypes.POINTER(t.DWORD)]
        self.k.FreeConsole()
        if not self.k.AttachConsole(pid):
            raise OSError(f"no terminal there ({ctypes.get_last_error()})")
        self.keys, self.screen = (self.k.CreateFileW(n, 0xC0000000, 3, None, 3, 0, None) for n in ("CONIN$", "CONOUT$"))

    def type(self, text):
        pause = min(0.012, 0.7 / max(1, len(text)))         # visible, like somebody typing
        for c in text.replace("\r\n", "\n"):
            vk, state = 0, 0
            if c == "\n":
                c, vk = "\r", 13
            else:
                code = self.u.VkKeyScanW(ord(c)) & 0xFFFF
                if code != 0xFFFF and code >> 8 in (0, 1):  # with AltGr only the letter counts
                    vk, state = code & 255, 16 if code >> 8 else 0
            for down in (True, False):
                self.k.WriteConsoleInputW(self.keys, Record(1, Key(down, 1, vk, 0, c, state)), 1, ctypes.byref(t.DWORD()))
            time.sleep(pause)

    def lines(self):
        """Everything up to the cursor, at most the last 300 lines."""
        i = Info()
        if not self.k.GetConsoleScreenBufferInfo(self.screen, ctypes.byref(i)):
            raise OSError("the terminal can not be read")
        first, out = max(0, i.cursor.y - 299), []
        for y in range(first, i.cursor.y + 1):
            buf, n = ctypes.create_unicode_buffer(i.size.x + 1), t.DWORD()
            self.k.ReadConsoleOutputCharacterW(self.screen, buf, i.size.x, Coord(0, y), ctypes.byref(n))
            out.append(buf[:n.value].replace("\0", " ").rstrip())
        return out

    def ready(self, seconds, still=1.5):
        """Waits until it asks for the next command. Returns False if something is still running."""
        end, old, since = time.time() + seconds, None, time.time()
        while time.time() < end:
            now = self.lines()
            if now and PROMPT.match(now[-1]):
                return True
            if now != old:
                old, since = now, time.time()
            elif now and now[-1] and time.time() - since > still:
                return False                                # it waits for something, like an answer or a password
            time.sleep(0.05)
        return False


def main():
    job = json.loads(sys.stdin.buffer.read())
    c = Console(int(sys.argv[1]))
    c.ready(8)
    text = job.get("text", "")
    shown, done = [], True
    if text:
        c.type(text + "\n")
        time.sleep(0.15)
        done = c.ready(job.get("seconds", 10))
        shown = c.lines()
        last = text.strip().split("\n")[-1].strip()[:30]
        asked = [i for i, x in enumerate(shown) if last in x and re.match(r"(PS )?[A-Za-z]:\\[^<>|]*>", x)]      # where it was typed
        at = asked[-1] if asked else max((i for i, x in enumerate(shown) if last in x), default=-1)
        shown = shown[at + 1:]
        if done:
            shown = shown[:-1]
    sys.stdout.buffer.write(json.dumps({"text": "\n".join(x for x in shown if x), "done": done, "cut": bool(text) and at < 0}).encode())


if __name__ == "__main__":
    main()
