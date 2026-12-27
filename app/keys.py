"""Shortcuts that work everywhere in Windows, also while the window is hidden."""
import os, queue, threading

DEFAULT = {"mute": "Ctrl+Alt+M", "hide": "Ctrl+Alt+H", "stop": "Ctrl+Alt+S"}
MODS = {"Ctrl": 2, "Alt": 1, "Shift": 4, "Win": 8}
VK = {**{chr(c): c for c in [*range(48, 58), *range(65, 91)]}, **{f"F{i}": 111 + i for i in range(1, 25)},
      **{f"Num {i}": 96 + i for i in range(10)}, "Num *": 106, "Num +": 107, "Num -": 109, "Num .": 110, "Num /": 111,
      "Pause": 19, "Scroll Lock": 145, "Space": 32, "Page Up": 33, "Page Down": 34, "End": 35, "Home": 36, "Left": 37, "Up": 38,
      "Right": 39, "Down": 40, "Insert": 45, "Delete": 46, ";": 186, "=": 187, ",": 188, "-": 189, ".": 190, "/": 191,
      "`": 192, "[": 219, "\\": 220, "]": 221, "'": 222}
NAME = {v: k for k, v in VK.items()}
ALONE = {f"F{i}" for i in range(1, 25)} | {"Pause", "Scroll Lock", "Insert"} | {k for k in VK if k.startswith("Num ")}


def read(text):
    """'Ctrl+Alt+M' becomes (3, 77). None if it is not a shortcut."""
    mods, rest = 0, text or ""
    for name, bit in MODS.items():
        if rest.startswith(name + "+"):
            mods, rest = mods | bit, rest[len(name) + 1:]
    return (mods, VK[rest]) if rest in VK else None


def write(mods, vk):
    return "+".join([n for n, b in MODS.items() if mods & b] + [NAME[vk]])


def problem(mods, vk):
    """Why these keys are a bad idea, or ''. A shortcut is taken away from all other programs."""
    key = NAME.get(vk)
    if key is None:
        return "That key can't be used. Try another one."
    if key == "F12" and not mods:
        return "Windows keeps F12 for itself. Try another one."
    if not mods and key not in ALONE:
        return "Add Ctrl, Alt or Shift, or use a key like F8."
    if mods == 4 and key not in ALONE or mods == 2 and (len(key) == 1 or key in ("Home", "End", "Insert", "Delete", "Left", "Right", "Up", "Down")):
        return "Other programs need those keys. Add one more, like Ctrl+Alt."
    if mods == 1 and key in ("F4", "Space") or mods & 3 == 3 and key == "Delete" or mods & 8:
        return "Windows needs those keys. Try others."
    return ""


class Keys(threading.Thread):
    """press(name) is called from this thread. Windows sends the keys to the thread that asked for them."""
    HOTKEY, AGAIN = 0x0312, 0x8001

    def __init__(self, press, api=None):
        super().__init__(daemon=True)
        self.press, self.jobs, self.up, self.id, self.names = press, queue.Queue(), threading.Event(), None, {}
        self.api = api
        if api is None and os.name == "nt":
            import ctypes
            self.api = ctypes.WinDLL("user32", use_last_error=True)
        if self.api:
            self.start()
            self.up.wait(5)

    def run(self):
        import ctypes

        class Msg(ctypes.Structure):
            _fields_ = [("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint), ("w", ctypes.c_size_t), ("l", ctypes.c_ssize_t),
                        ("time", ctypes.c_uint32), ("x", ctypes.c_long), ("y", ctypes.c_long), ("more", ctypes.c_uint32)]
        msg = Msg()
        self.api.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)     # makes the message line for this thread
        self.id = threading.get_native_id()
        self.up.set()
        while self.api.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == self.HOTKEY and msg.w in self.names:
                self.press(self.names[msg.w])
            elif msg.message == self.AGAIN:
                wanted, answer = self.jobs.get()
                for i in self.names:
                    self.api.UnregisterHotKey(None, i)
                self.names, taken = {}, set()
                for i, (name, text) in enumerate(wanted.items(), 1):
                    combo = read(text)
                    if combo is None:
                        continue
                    if self.api.RegisterHotKey(None, i, combo[0] | 0x4000, combo[1]):       # 0x4000: no repeats while held
                        self.names[i] = name
                    else:
                        taken.add(name)
                answer.put(taken)

    def set(self, wanted):
        """{'mute': 'Ctrl+Alt+M'}. Returns the names whose keys another program already uses."""
        if not self.api or not self.id:
            return set()
        answer = queue.Queue()
        self.jobs.put((wanted, answer))
        self.api.PostThreadMessageW(self.id, self.AGAIN, 0, 0)
        try:
            return answer.get(timeout=3)
        except queue.Empty:
            return set()
