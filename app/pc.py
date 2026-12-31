"""What the AI can see and do on this PC. Buttons are pressed through Windows itself (UI Automation),
so your mouse stays where it is. Only programs that ignore that get a real click, and then your mouse is put back."""
import base64, difflib, glob, json, os, re, subprocess, sys, tempfile, threading, time
from pathlib import Path
from urllib.parse import quote_plus

import cv2
import numpy as np

import closing
import limits
import programs
import screens
import winapi as w

HERE = Path(__file__).resolve().parent
NO_WINDOW = 0x08000000
ROLES = {50000: "button", 50002: "checkbox", 50003: "list box", 50004: "text box", 50005: "link", 50007: "list item", 50011: "menu item",
         50013: "option", 50015: "slider", 50016: "number box", 50019: "tab", 50024: "tree item", 50029: "data item", 50031: "button", 50030: "document",
         50035: "column"}
MAYBE = {50006: "picture", 50025: "thing", 50026: "group", 50020: "text", 50033: "area"}      # only if it can be pressed
TEXT, EDIT, DOCUMENT, TOOLBAR, WINDOW, GROUP = 50020, 50004, 50030, 50021, 50032, 50026
NAME, KIND, OFFSCREEN, PASSWORD, FOCUS, FOCUSABLE, ENABLED, AID = 30005, 30003, 30022, 30019, 30008, 30009, 30010, 30011
CAN = {"press": 30031, "toggle": 30041, "select": 30036, "expand": 30028, "value": 30043, "scroll": 30034}
VALUE, READONLY, TOGGLED, SELECTED, EXPANDED = 30045, 30046, 30086, 30079, 30070
PATTERN = {"press": (10000, "IUIAutomationInvokePattern"), "toggle": (10015, "IUIAutomationTogglePattern"), "value": (10002, "IUIAutomationValuePattern"),
           "select": (10010, "IUIAutomationSelectionItemPattern"), "expand": (10005, "IUIAutomationExpandCollapsePattern"),
           "scroll": (10004, "IUIAutomationScrollPattern"), "show": (10017, "IUIAutomationScrollItemPattern"),
           "default": (10018, "IUIAutomationLegacyIAccessiblePattern")}
POPUPS = {"#32768", "Xaml_WindowedPopupClass", "DropDown", "ComboLBox", "ToolbarWindow32"}
VIDEO = re.compile(r"\b\d+ (second|minute|hour)s?\W*$", re.I)      # links to videos end with how long they are
BROWSERS = {"chrome", "chromium", "brave", "msedge", "firefox", "librewolf", "opera", "vivaldi", "zen", "waterfox"}
DEAF = ("Chrome_WidgetWin", "MozillaWindowClass", "UnityWndClass", "SDL_app", "GLFW", "UnrealWindow", "ApplicationFrameWindow", "CoreWindow", "SunAwt",
        "LWJGL", "WinUIDesktop", "CabinetWClass", "Qt")       # these ignore clicks that are only sent as a message


# What closes a message, the safest first.
DISMISS = [re.compile(p) for p in (r"(?:close|dismiss|hide)(?: (?:the |this )?(?:pop-?up|dialog|modal|message|banner|window|tour|notification|ad|menu|overlay|tooltip))?|[x\u2715\u00d7\u2716\u2573]",
                                   r"no,? thanks|not now|(?:maybe |remind me )?later|skip(?: (?:tour|intro|for now|this))?|not interested|continue without .{2,40}",
                                   r"got it|dismiss all|reject(?: all)?|decline(?: all)?|only necessary|necessary only", r"ok(?:ay)?|done|cancel|no")]


FRAME = {"System", "Minimize", "Maximize", "Restore", "Minimise", "Maximise"}


class Refused(Exception):
    """Not allowed or not possible. The text is for the AI."""


class Several(Refused):
    """More than one thing has that name."""

    def __init__(self, names):
        super().__init__("there are several: " + ", ".join(f"\"{x[:50]}\"" for x in names[:6]))
        self.names = list(dict.fromkeys(names))


def tidy(s, most=90):
    s = " ".join("".join(c if c.isprintable() else " " for c in str(s or "")).split())
    return s if len(s) <= most else s[:most - 1] + "\u2026"


def later(f, seconds):
    """Runs f on its own thread, because some programs only answer once their window closes. Returns (finished, result)."""
    box, done = [], threading.Event()

    def go():
        w.dpi_aware()
        import comtypes
        comtypes.CoInitializeEx(0)
        try:
            box.append((True, f()))
        except Exception as e:
            box.append((False, e))
        finally:
            done.set()
    threading.Thread(target=go, daemon=True).start()
    if not done.wait(seconds):
        return False, None
    good, r = box[0]
    if not good:
        raise r
    return True, r


# windows of Windows itself: what people call them, and the file that opens them. Only ones that change nothing by being opened.
PANELS = {"network connections": "ncpa.cpl", "network adapters": "ncpa.cpl", "network adapter": "ncpa.cpl", "adapter": "ncpa.cpl", "adapters": "ncpa.cpl", "ncpa.cpl": "ncpa.cpl",
          "programs and features": "appwiz.cpl", "appwiz.cpl": "appwiz.cpl", "power options": "powercfg.cpl", "powercfg.cpl": "powercfg.cpl", "system properties": "sysdm.cpl", "sysdm.cpl": "sysdm.cpl",
          "sound devices": "mmsys.cpl", "mmsys.cpl": "mmsys.cpl", "firewall": "firewall.cpl", "windows firewall": "firewall.cpl", "firewall.cpl": "firewall.cpl"}


class PC:
    def __init__(self, cfg, cursor, log=print):
        self.cfg, self.cursor, self.log = cfg, cursor, log
        self.items, self.target, self.screen, self.view, self.hide = {}, None, 0, None, []
        self.failed = False
        self.known, self.known_for, self.top = {}, None, 0          # so a thing keeps its number while the window stays
        self.stopped = lambda: False
        self.uia = self.shell = None
        self.menu, self.menu_at, self.process = [], 0.0, None
        self.name_screens = False               # the task is about a certain screen
        self.literal = False                    # the user means the name exactly as he says it
        self.browser = ""                       # the one the user wants for this task
        self.shut = []                          # what was closed lately: (kind, title, address or path, when)
        self.undos = []                         # [(what it did, how to take it back)] of the task that is running
        self.shells = {}                        # the terminals it opened: kind -> (process, window)

    def start(self):
        """Call this on the thread that will use it."""
        w.dpi_aware()
        sys.coinit_flags = 0
        import comtypes
        import comtypes.client as cc
        comtypes.CoInitializeEx(0)
        try:
            self.m = m = cc.GetModule(self.cfg.get("uia_types") or "UIAutomationCore.dll")
            try:
                self.uia = cc.CreateObject(m.CUIAutomation8, interface=m.IUIAutomation2)
                self.uia.ConnectionTimeout, self.uia.TransactionTimeout = 1500, 5000
            except Exception:
                self.uia = cc.CreateObject(m.CUIAutomation, interface=m.IUIAutomation)
            self.want = self.uia.CreateCacheRequest()
            for p in (NAME, KIND, OFFSCREEN, PASSWORD, FOCUS, FOCUSABLE, ENABLED, AID, 30001, VALUE, READONLY, TOGGLED, SELECTED, EXPANDED, *CAN.values()):
                self.want.AddProperty(p)
            self.near = self.uia.CreateAndCondition(self.uia.ControlViewCondition, self.uia.CreatePropertyCondition(OFFSCREEN, False))
        except Exception as e:
            self.uia = None
            self.log(f"hands: reading buttons does not work, only pictures: {e!r}")
        threading.Thread(target=self.list_apps, daemon=True).start()

    def report(self):
        """One line for the log, to see that everything works on this PC."""
        t0 = time.time()
        front = next((x for x in self.windows() if not x["closed"]), None)
        self.target = front["hwnd"] if front else None
        n = self.look(False)["items"]
        t1 = time.time()
        photo = self.look(True)["photo"]
        self.target = None
        self.items = {}
        return (f"hands ready: buttons {'yes' if self.uia else 'NO'}, {len(w.screens())} screens, {n} things in the front window in {t1 - t0:.2f} s, "
                f"picture {'ok' if photo else 'FAILED'} in {time.time() - t1:.2f} s, pointer {'yes' if getattr(self.cursor, 'on', False) else 'NO'}")

    # ---- taking things back ----
    def can_undo(self, what, back):
        self.undos.append((what, back))

    def shortcut_in(self, h, combo, times=1):
        """Presses keys in that window again, if it is still there."""
        if not w.user32.IsWindow(h):
            raise Refused("that window is gone")
        self.target = h
        for _ in range(times):
            self.key(combo)
            time.sleep(0.2)

    def restore(self, paths):
        """Gets files back out of the recycle bin, to where they were."""
        import comtypes.client as cc
        left = {os.path.normcase(os.path.abspath(p)) for p in paths}
        bin_ = cc.CreateObject("Shell.Application", dynamic=True).NameSpace(10)
        items = bin_.Items()
        for x in [items.Item(i) for i in range(min(items.Count, 3000))]:
            place = os.path.normcase(os.path.join(str(x.ExtendedProperty("System.Recycle.DeletedFrom") or ""), os.path.basename(str(x.Name))))
            hit = next((p for p in left if p == place or os.path.splitext(p)[0] == place), None)       # Windows may hide the ending
            if hit:
                x.InvokeVerb("undelete")
                left.discard(hit)
        end = time.time() + 3
        while time.time() < end and not all(os.path.lexists(p) for p in paths):
            time.sleep(0.1)
        if not all(os.path.lexists(p) for p in paths):
            raise Refused("not everything came back, look in the recycle bin")

    # ---- windows ----
    def list_apps(self):
        """Everything in the start menu."""
        try:
            r = self.shell_out("Get-StartApps | ForEach-Object { $_.Name + \"`t\" + $_.AppID }", 40)
            menu = [tuple(x.split("\t", 1)) for x in r.splitlines() if "\t" in x]
            self.menu = menu + programs.found(menu, self.cfg["closed_drives"], self.log)      # also games, and what is not in the start menu
            self.menu_at = time.time()
        except Exception as e:
            self.log(f"hands: start menu: {e!r}")

    def downloads(self):
        """{file: when} in the Downloads folder, to see if a download really arrived."""
        place = Path.home() / "Downloads"
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                place = Path(os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
        except (ImportError, OSError):
            pass
        try:
            return {} if limits.closed(str(place), self.cfg["closed_drives"]) else {x.name: x.stat().st_mtime for x in os.scandir(place) if x.is_file()}
        except OSError:
            return {}

    def folders(self):
        """{window: folder} of the open Explorer windows, so closed places are noticed."""
        out = {}
        try:
            import comtypes.client as cc
            self.shell = self.shell or cc.CreateObject("Shell.Application", dynamic=True)
            ws = self.shell.Windows()
            for i in range(ws.Count):
                x = ws.Item(i)
                if x is not None:
                    from urllib.parse import unquote
                    out[int(x.HWND)] = out.get(int(x.HWND), "") + " " + unquote(str(x.LocationURL or "")).replace("file:///", "").replace("/", "\\")
        except Exception as e:
            self.shell = None
            self.log(f"hands: folders: {e!r}") if not getattr(self, "told", False) else None
            self.told = True
        return out

    def is_closed(self, title, app, folder=""):
        d = self.cfg["closed_drives"]
        return limits.closed(title, d) or limits.closed(app) or limits.closed(folder, d)

    def windows(self):
        """[{hwnd, title, app, closed}] from front to back, without the desktop, the taskbar and this app itself."""
        out, me, folders = [], os.getpid(), None
        for h in w.all_windows():
            title, cls = w.text_of(h), w.class_of(h)
            style = w.user32.GetWindowLongW(h, -20)
            if not title or title == "PopupHost" or cls in ("Progman", "WorkerW", "Shell_TrayWnd", "Windows.UI.Core.CoreWindow") or w.pid_of(h) == me or \
                    (style & 0x80 and not style & 0x40000):
                continue
            _, _, ww, hh = w.rect_of(h)
            if (ww < 40 or hh < 40) and not w.user32.IsIconic(h):
                continue
            if cls == "CabinetWClass" and folders is None:
                folders = self.folders()
            out.append({"hwnd": h, "title": tidy(title, 80), "app": w.app_of(h), "closed": self.is_closed(title, w.app_of(h), (folders or {}).get(h, ""))})
        return out

    def info(self, hwnd):
        title, app = w.text_of(hwnd), w.app_of(hwnd)
        folder = self.folders().get(hwnd, "") if w.class_of(hwnd) == "CabinetWClass" else ""
        return {"hwnd": hwnd, "title": tidy(title, 80), "app": app, "closed": self.is_closed(title, app, folder)}

    def now(self):
        """The window it works in. A dialog that opened on top of it counts as that window."""
        h = self.target
        if not h or not w.user32.IsWindow(h) or w.cloaked(h):
            self.target = None
            return None
        top = w.user32.GetLastActivePopup(w.user32.GetAncestor(h, 3) or h)
        if top and top != h and w.user32.IsWindowVisible(top) and w.text_of(top) and not w.user32.IsWindowEnabled(h):
            self.target = top
        return self.target

    # ---- seeing ----
    def look(self, picture=True):
        """Returns {head, lines, photo, win, key, items, windows, screens}. photo is a data url or None."""
        ws = self.windows()
        h = self.now()
        self.items, self.view, lines, hide = {}, None, [], []
        win = next((x for x in ws if x["hwnd"] == h), None) or (self.info(h) if h else None)
        if win and win["closed"]:
            self.target = None
            return self.nothing(ws)
        if win:
            lines, hide, shut = self.read(h, win)
            self.hide = hide
            if shut:
                self.target = None
                return self.nothing(ws)
        front = w.user32.GetForegroundWindow()
        head, all_ = "", w.screens()
        called = screens.names(all_)

        def place(h):
            """On which screen it is, if there are several."""
            return "" if len(all_) < 2 else ", minimized" if w.user32.IsIconic(h) else f", {called[screens.of(w.rect_of(h), all_)]} screen"
        if win:
            head = f"Window you work in: \"{win['title']}\" ({win['app']}{place(h)})" + (", minimized" if len(all_) < 2 and w.user32.IsIconic(h) else "") + "\n"
        shown = [f"w{i} \"{x['title'][:50]}\" ({x['app']}{place(x['hwnd'])})" + (" in front" if x["hwnd"] == front else "")
                 for i, x in enumerate(ws, 1) if not x["closed"] and x["hwnd"] != h][:9]
        self.order = [x["hwnd"] if not x["closed"] else None for x in ws]
        n = len(all_)
        if self.name_screens and n > 1:
            head += "Screens: " + ", ".join(f"{i} {x}" for i, x in enumerate(called, 1)) + "\n"
        head += ("Other windows: " if win else "Open windows: ") + ("; ".join(shown) or "none") + "\n"
        head += "" if win else f"The picture shows screen {self.screen + 1} of {n}" + (f", the {called[self.screen]} one" if n > 1 and self.screen < n else "") + ".\n" if picture else ""
        photo = self.picture(h, win, ws, hide) if picture else None
        if win and w.user32.IsHungAppWindow(h):
            lines = ["(this program does not answer right now, it may still be loading. Do not wait for it more than once)"]
        if win and not lines:
            lines = ["(nothing could be read in this window, use the picture and click_at)"]
        return {"head": head, "lines": lines, "photo": photo, "win": win, "key": (h if win else None, (win or {}).get("app")), "items": len(self.items),
                "windows": [i for i, x in enumerate(ws, 1) if not x["closed"] and x["hwnd"] != h][:9], "screens": n}

    def nothing(self, ws):
        self.items, self.view = {}, None
        self.order = [x["hwnd"] if not x["closed"] else None for x in ws]
        return {"head": "That place is off limits. Do not try to look at it. Use something else or stop.\n", "lines": [], "photo": None, "win": None,
                "key": "closed", "items": 0, "windows": [i for i, x in enumerate(ws, 1) if not x["closed"]][:9], "screens": len(w.screens())}

    def use_front(self, best=(), task=""):
        """Start in the window that the task names, or in the front one of these programs, or in the one the user has in front."""
        ws = [x for x in self.windows()]
        said = {x for x in re.findall(r"[a-z0-9]{4,}", task.lower())} - {"window", "windows", "close", "open", "page", "click", "with", "this", "that", "from", "back"}
        named = next((x for x in ws if not x["closed"] and (x["app"].replace("webhelper", "") in said or
                                                            {q for q in re.findall(r"[a-z0-9]{4,}", x["title"].lower())} & said)), None) if said else None
        x = named or next((x for x in ws if x["app"] in best and not x["closed"]), None) or next(iter(ws), None)
        self.target = x["hwnd"] if x and not x["closed"] and not w.user32.IsIconic(x["hwnd"]) else None
        return bool(named)

    def nodes(self, hwnd):
        if not self.uia or w.user32.IsHungAppWindow(hwnd):
            return []

        def go():
            e = self.uia.ElementFromHandle(hwnd)
            a = e.FindAllBuildCache(4, self.near, self.want)
            return [a.GetElement(i) for i in range(min(a.Length, 1500))] if a else []
        try:
            ok, r = later(go, 7)
            return r if ok else []
        except Exception as e:
            self.log(f"hands: reading a window failed: {e!r}")
            return []

    def read(self, hwnd, win):
        """The window as numbered lines. Also returns the places to paint over, and whether the whole window is off limits."""
        x0, y0, ww, hh = w.rect_of(hwnd)
        pid, groups = w.pid_of(hwnd), [(hwnd, (x0, y0, ww, hh))]
        for p in w.all_windows():
            if p != hwnd and w.pid_of(p) == pid and (w.class_of(p) in POPUPS or w.text_of(p) == "PopupHost"):
                groups.insert(0, (p, w.rect_of(p)))             # an open menu comes first
        lines, hide, said, size, drives = [], [], set(), 0, self.cfg["closed_drives"]
        every = []
        for h, area in groups:
            for e in self.nodes(h):
                try:
                    get, r = e.GetCachedPropertyValue, e.CachedBoundingRectangle
                    kind, name = get(KIND), tidy(get(NAME))
                    box = (r.left, r.top, r.right - r.left, r.bottom - r.top)
                    if box[2] < 3 or box[3] < 3 or box[0] >= area[0] + area[2] or box[1] >= area[1] + area[3] or box[0] + box[2] <= area[0] or \
                            box[1] + box[3] <= area[1]:
                        continue
                    secret = bool(get(PASSWORD))
                    value = "" if secret else str(get(VALUE) or "")
                    if limits.closed(name, drives) or limits.closed(value[:300], drives):
                        if kind in (EDIT, TOOLBAR) and win["app"] == "explorer":
                            return [], [], True
                        hide.append(box)
                        continue
                    if win["app"] in BROWSERS and kind == EDIT and limits.MONEY.search(value[:120]):
                        return [], [], True
                    if kind == DOCUMENT and not value and not secret and get(FOCUSABLE) and win["app"] not in BROWSERS:
                        value = self.text_in(e)
                        if limits.closed(value, drives):
                            value = ""
                    every.append((e, kind, name, value, box, secret, {k: bool(get(i)) for k, i in CAN.items()}))
                except Exception:
                    continue
        if self.known_for != hwnd or self.top > 700:
            self.known, self.known_for, self.top = {}, hwnd, 0
        count, row = {}, None
        if win["app"] in BROWSERS:              # first what is around the web page, row by row, from left to right
            pages = [x for x in every if x[1] == DOCUMENT and x[4][3] > hh * 0.4 and x[4][2] > ww * 0.3]
            top = min((x[4][1] for x in pages), default=0)
            bar = [x for x in every if x[4][1] + x[4][3] <= top + 6 and x[4][3] < 90] if pages else []
            if bar:
                ids, rows = {id(x) for x in bar}, []
                for x in sorted(bar, key=lambda x: x[4][1] + x[4][3] / 2):
                    middle = x[4][1] + x[4][3] / 2
                    rows[-1][1].append(x) if rows and middle - rows[-1][0] < 14 else rows.append((middle, [x]))
                names = {}
                for i, (_, r) in enumerate(rows):
                    r.sort(key=lambda x: x[4][0])
                    names[id(r[0])] = f"-- around the page, row {i + 1} of {len(rows)}, from left to right" + (" (right above the page)" if i == len(rows) - 1 else "")
                rest = [x for x in every if id(x) not in ids]
                every = [x for _, r in rows for x in r] + rest
                row = (names, id(rest[0]) if rest else None)
        for x in every:
            e, kind, name, value, box, secret, can = x
            if row and id(x) in row[0]:
                lines.append(row[0][id(x)])
            elif row and id(x) == row[1]:
                lines.append("-- the web page")
            get = e.GetCachedPropertyValue
            role = ROLES.get(kind)
            if name in FRAME and box[1] < y0 + 40 and box[3] < 60 and win["app"] not in BROWSERS:
                continue                        # the buttons of the window itself, there are actions for that
            lines_in = bool(get(FOCUSABLE)) and not get(READONLY)
            if kind == DOCUMENT and (not lines_in or win["app"] in BROWSERS and box[3] > hh * 0.5):
                role = None                     # the web page itself, not a place to type
            if not role and kind in MAYBE and (can["press"] or can["toggle"] or can["select"]) and (name or kind == 50006):
                role = MAYBE[kind]
            if role == "link" and win["app"] in BROWSERS and VIDEO.search(name):
                role = "video"
            if not role and kind == GROUP and lines_in and can["value"] and win["app"] in BROWSERS:
                role = "text box"
            if role and len(self.items) < 130 and size < 5200:
                who = role, name, str(get(AID))[:60]
                count[who] = count.get(who, 0) + 1
                if (*who, count[who]) not in self.known:
                    self.top += 1
                    self.known[(*who, count[who])] = self.top
                n = self.known[(*who, count[who])]
                state = []
                if role in ("text box", "number box", "document", "list box", "slider") and value and not secret:
                    state.append(f"has \"{tidy(value, 160)}\"")
                if can["toggle"]:
                    state.append({1: "on", 0: "off"}.get(get(TOGGLED), "half"))
                if can["select"] and get(SELECTED):
                    state.append("selected")
                if can["expand"] and get(EXPANDED) == 1:
                    state.append("open")
                if not get(ENABLED):
                    state.append("greyed out")
                if get(FOCUS):
                    state.append("has the cursor")
                if secret:
                    state.append("password, only the user types here")
                self.items[n] = {"el": e, "name": name, "role": role, "box": box, "can": can, "secret": secret, "value": value, "enabled": bool(get(ENABLED)),
                                 "lines": kind == DOCUMENT or box[3] > 70, "readonly": bool(get(READONLY)), "id": tidy(get(AID), 60)}
                line = f"[{n}] {role} \"{name}\"" + (" (" + ", ".join(state) + ")" if state else "")
                said.add(name)
            elif kind == TEXT and name and name not in said and size < 6500:
                said.add(name)
                line = tidy(name, 220)
            else:
                continue
            size += len(line)
            lines.append(line)
        return lines, hide, False

    def text_in(self, e):
        """What is written in an editor like Notepad."""
        try:
            p = e.GetCurrentPattern(10014)
            return str(p.QueryInterface(self.m.IUIAutomationTextPattern).DocumentRange.GetText(400) or "") if p else ""
        except Exception:
            return ""

    def picture(self, hwnd, win, ws, hide):
        try:
            if win and not w.user32.IsIconic(hwnd):
                rect = w.rect_of(hwnd)
                img = w.grab(rect) if w.in_view(hwnd) else self.hidden_picture(hwnd)
                if img is None:
                    return None
            else:
                all_ = w.screens()
                s = all_[min(self.screen, len(all_) - 1)]
                rect = s["left"], s["top"], s["width"], s["height"]
                img = w.grab(rect)
                hide = [w.rect_of(x["hwnd"]) for x in ws if x["closed"] and not w.user32.IsIconic(x["hwnd"])]
        except (OSError, ValueError) as e:
            self.log(f"hands: picture: {e!r}")
            return None
        x0, y0 = rect[:2]
        for x, y, a, b in hide:
            cv2.rectangle(img, (int(x - x0), int(y - y0)), (int(x - x0 + a), int(y - y0 + b)), (20, 20, 20), -1)
        k = min(1.0, (900 * 1024 / (img.shape[0] * img.shape[1])) ** 0.5)
        if k < 1:
            img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        for n, it in list(self.items.items())[:70]:
            x, y = int((it["box"][0] - x0) * k), int((it["box"][1] - y0) * k)
            a = 7 * len(str(n)) + 4
            x, y = max(0, min(img.shape[1] - a, x)), max(0, min(img.shape[0] - 12, y))
            cv2.rectangle(img, (x, y), (x + a, y + 12), (43, 20, 229), -1)
            cv2.putText(img, str(n), (x + 2, y + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (255, 255, 255), 1, cv2.LINE_AA)
        self.view = rect
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return "data:image/jpeg;base64," + base64.b64encode(jpg).decode()

    @staticmethod
    def hidden_picture(hwnd):
        """A window that others cover has to draw itself for us. A program that is loading or hangs may never answer."""
        if w.user32.IsHungAppWindow(hwnd):
            return None
        return later(lambda: w.grab_window(hwnd), 1.5)[1]

    # ---- helpers for doing ----
    def item(self, n):
        if n not in self.items:
            raise Refused(f"there is no [{n}] right now")
        return self.items[n]

    def box(self, it):
        """Where it is now, after the window may have moved."""
        try:
            r = it["el"].CurrentBoundingRectangle
            if r.right > r.left:
                return r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            pass
        return it["box"]

    def still_there(self, n):
        try:
            r = self.items[n]["el"].CurrentBoundingRectangle
            return n in self.items and r.right > r.left and w.user32.IsWindow(self.target)
        except Exception:
            return False

    def point(self, text):
        """'500,300 the play button' on the last picture, where both go from 0 to 1000."""
        m = re.match(r"\D*(\d+(?:\.\d+)?)\D+(\d+(?:\.\d+)?)[\s,;:)]*(.*)", text)
        if not m or not self.view:
            raise Refused("click_at needs a picture and text like \"500,300 play button\". Use look first")
        px, py = min(1000.0, float(m[1])), min(1000.0, float(m[2]))
        return self.view[0] + self.view[2] * px / 1000, self.view[1] + self.view[3] * py / 1000, m[3].strip()

    def under(self, x, y):
        """What is at this place: {name, role, closed}."""
        h = w.root(w.window_at(x, y))
        name = ""
        try:
            from ctypes.wintypes import POINT
            with w.ghost:
                name = tidy(self.uia.ElementFromPoint(POINT(int(x), int(y))).CurrentName)
        except Exception:
            pass
        i = self.info(h) if h else {"closed": False, "title": "", "app": "", "hwnd": None}
        return {"name": name, "role": "", "win": i, "closed": i["closed"] or limits.closed(name, self.cfg["closed_drives"])}

    def use(self, it, how):
        """Asks the program itself to do it. False if it can't."""
        number, kind = PATTERN[how]
        try:
            p = it["el"].GetCurrentPattern(number)
            return p.QueryInterface(getattr(self.m, kind)) if p else None
        except Exception:
            return None

    def message_click(self, x, y, button, count):
        """Old style programs take a click as a message, without a mouse."""
        from ctypes import byref
        from ctypes.wintypes import POINT
        h = w.window_at(x, y)
        cls = w.class_of(h) + " " + w.class_of(w.root(h))
        if not h or w.root(h) != self.target or any(d in cls for d in DEAF):
            return False
        p = POINT(int(x), int(y))
        w.user32.ScreenToClient(h, byref(p))
        at = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
        down, up, twice, mk = (0x204, 0x205, 0x206, 2) if button == "right" else (0x201, 0x202, 0x203, 1)
        before = self.tiny()
        for msg, k in [(0x200, 0), (down, mk), (up, 0)] + ([(twice, mk), (up, 0)] if count == 2 else []):
            w.user32.PostMessageW(h, msg, k, at)
        time.sleep(0.3)
        return self.differs(before, self.tiny())

    def tiny(self):
        """A small grey copy of the window, to notice changes."""
        try:
            h = self.target
            a = w.grab(w.rect_of(h)) if h and w.in_view(h) else self.hidden_picture(h) if h else w.grab(tuple(w.screens()[0][k] for k in ("left", "top", "width", "height")))
            return cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (240, 150), interpolation=cv2.INTER_AREA)
        except Exception:
            return np.zeros((150, 240), np.uint8)

    @staticmethod
    def differs(a, b):
        return int((cv2.absdiff(a, b) > 22).sum()) > 5

    def settle(self, least=0.15, most=2.5):
        """Waits until the window stops changing."""
        time.sleep(least)
        end, old = time.time() + most, self.tiny()
        while time.time() < end and not self.stopped():
            time.sleep(0.14)
            new = self.tiny()
            if not self.differs(old, new):
                return
            old = new

    def loaded(self, scene):
        """Is there something on the web page yet, or is it still empty?"""
        if not scene["win"] or scene["win"]["app"] not in BROWSERS or "-- the web page" not in scene["lines"]:
            return scene["items"] > 3 or not self.in_browser()
        return len(scene["lines"]) - scene["lines"].index("-- the web page") > 6

    def follow(self, before):
        """If something new opened, go on in there."""
        for x in self.windows():
            if x["hwnd"] not in before and not x["closed"]:
                self.target = x["hwnd"]
                return x
        front = w.user32.GetForegroundWindow()
        if front and front != self.target and w.pid_of(front) != os.getpid() and self.target and w.user32.IsWindow(self.target) and \
                w.pid_of(front) == w.pid_of(self.target) and w.text_of(front):
            self.target = front
        return None

    # ---- doing ----
    def in_browser(self):
        return bool(self.target) and w.app_of(self.target) in BROWSERS

    def click(self, n, button="left", count=1, real=False):
        """Returns how it was done: "quietly" or "with the mouse"."""
        it = self.item(n)
        if not it["enabled"]:
            raise Refused(f"[{n}] is greyed out")
        x, y, a, b = self.box(it)
        x, y = x + min(a / 2, 400), y + b / 2
        self.cursor.glide(x, y)
        self.cursor.click(button == "right")
        can, how = it["can"], []
        if button == "right":
            try:
                if not real and later(lambda: it["el"].QueryInterface(self.m.IUIAutomationElement3).ShowContextMenu(), 1.5) is not None:
                    return "quietly"
            except Exception:
                pass
        elif not real and it["role"] not in ("text box", "document"):
            if can["toggle"]:
                how.append(("toggle", lambda p: p.Toggle()))
            if can["select"] and count == 1 and not self.in_browser():     # web pages say yes to that and then do nothing
                how.append(("select", lambda p: p.Select()))
            if can["press"]:
                how.append(("press", lambda p: p.Invoke()))
            if can["expand"]:
                how.append(("expand", lambda p: p.Collapse() if it["el"].CurrentName is not None and p.CurrentExpandCollapseState == 1 else p.Expand()))
        for kind, f in how:
            p = self.use(it, kind)
            if p:
                try:
                    later(lambda: f(p), 1.5)     # a program that opens a dialog answers late, that is fine
                    return "quietly"
                except Exception:
                    continue
        if it["role"] in ("text box", "document"):
            try:
                it["el"].SetFocus()
            except Exception:
                pass
        if self.box(it) and self.message_click(x, y, button, count):
            return "quietly"
        self.real_click(x, y, button, count)
        return "with the mouse"

    def real_click(self, x, y, button="left", count=1):
        h = w.root(w.window_at(x, y))
        shell = w.class_of(h) in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "NotifyIconOverflowWindow", "XamlExplorerHostIslandWindow",
                                  "TopLevelWindowForOverflowXamlIsland") if h else True      # the taskbar and desktop can't come to the front
        with w.borrow(None if shell else self.target or h, stopped=self.stopped):
            hit = w.root(w.window_at(x, y))      # never click something that got in between
            if hit and self.info(hit)["closed"]:
                raise Refused("that window is off limits")
            w.click(x, y, button, count)

    def click_at(self, x, y, button="left", count=1):
        self.cursor.glide(x, y)
        self.cursor.click(button == "right")
        if self.target and self.message_click(x, y, button, count):
            return "quietly"
        self.real_click(x, y, button, count)
        return "with the mouse"

    def typing_ok(self, it=None):
        win = self.info(self.target) if self.target else None
        if not win:
            raise Refused("choose a window first")
        if win["closed"]:
            raise Refused("that window is off limits")
        if win["app"] in limits.TERMINALS or (win["title"].lower() == "run" and win["app"] == "explorer"):
            raise Refused("typing there is not allowed. Use terminal X, it types X into a terminal the user can see")
        if it and it["secret"]:
            raise Refused("this must be typed by the user, it is a password")
        return win

    def type(self, n, text, enter=False):
        how, h = self.type_in(n, text, enter), self.target
        if not enter:
            self.can_undo("took the text back", lambda: self.shortcut_in(h, "ctrl+z"))
        return how

    def type_in(self, n, text, enter):
        it = self.item(n)
        win = self.typing_ok(it)
        x, y, a, b = self.box(it)
        self.cursor.glide(x + min(a / 2, 120), y + b / 2)
        self.cursor.mode("type")
        try:
            whole = it["role"] == "document"     # a page of writing: add at the cursor, never replace everything
            was = self.text_in(it["el"]) if whole else ""
            if not enter and not whole and it["can"]["value"] and not it["readonly"]:
                p = self.use(it, "value")
                if p:
                    try:
                        later(lambda: p.SetValue(text), 2)
                        time.sleep(0.08)
                        if str(p.CurrentValue or "").strip()[:200] == text.strip()[:200]:
                            return "quietly"
                    except Exception:
                        pass
            with w.borrow(self.target, stopped=self.stopped):
                try:
                    it["el"].SetFocus()
                    time.sleep(0.05)
                    if not it["el"].CurrentHasKeyboardFocus:
                        raise OSError
                except Exception:
                    w.click(x + min(a / 2, 120), y + min(b / 2, 60))
                    time.sleep(0.05)
                self.no_password()
                if not whole:
                    w.press("ctrl+a")
                    if not text:
                        w.press("backspace")
                line = "enter" if whole and win["app"] not in BROWSERS | limits.CHATS else "shift+enter"
                if len(text) < 8 or not w.paste(text):
                    w.write(text, line)
                if enter:
                    time.sleep(0.06)
                    w.press("enter")
            if whole:
                time.sleep(0.15)
                now, same = self.text_in(it["el"]), lambda t: re.sub(r"\W+", "", t)[:250]
                if now and not was.strip() and same(text) != same(now) and len(text) < 3000:       # letters got lost or came twice
                    self.log("hands: it did not arrive as it was written, once more")
                    with w.borrow(self.target, stopped=self.stopped):
                        w.press("ctrl+a")
                        w.press("backspace")
                        w.paste(text) or w.write(text, line)
                    time.sleep(0.2)
                    now = self.text_in(it["el"])
                return f"it now contains \"{tidy(now, 200)}\"" if now else "with the keyboard"
            return "with the keyboard"
        finally:
            self.cursor.mode("work")

    def no_password(self):
        try:
            secret = self.uia.GetFocusedElement().CurrentIsPassword
        except Exception:
            return
        if secret:
            raise Refused("this must be typed by the user, it is a password")

    def close(self, n=0):
        """Closes one window the normal way, so the program can still ask to save."""
        h = (self.order[n - 1] if 0 < n <= len(getattr(self, "order", [])) else None) if n else self.target
        if not h or not w.user32.IsWindow(h):
            raise Refused(f"there is no window w{n}" if n else "choose which window: close N")
        return self.close_window(h)

    def close_window(self, h):
        info = self.info(h)
        if info["closed"]:
            raise Refused("that window is off limits")
        path, folder = w.path_of(h), self.folders().get(h, "").strip() if w.class_of(h) == "CabinetWClass" else ""
        x, y, a, b = w.rect_of(h)
        self.cursor.glide(x + a - 24, y + 16)
        self.cursor.click()
        w.user32.PostMessageW(h, 0x10, 0, 0)
        end = time.time() + 2.5
        while time.time() < end and not self.stopped():
            if not w.user32.IsWindow(h) or not w.user32.IsWindowVisible(h) or w.cloaked(h):
                self.target = None if self.target == h else self.target
                self.note_shut("window", info["title"], folder if folder and os.path.isdir(folder) else path)
                if folder or path:              # what was not saved in there does not come back
                    self.can_undo(f"opened {info['app'] or 'it'} again", lambda: os.startfile(folder if os.path.isdir(folder) else path))
                return f"closed \"{info['title'][:60]}\""
            time.sleep(0.05)
        self.target = h
        return f"started it, but \"{info['title'][:60]}\" is still open, maybe it asks something"

    def key(self, combo, inside=None):
        """inside: the thing that gets the key, if it does not have the cursor yet."""
        if combo.lower().replace(" ", "") == "alt+f4":
            return self.close()
        side = re.fullmatch(r"(?:win\+shift|shift\+win)\+(left|right)", combo.lower().replace(" ", ""))
        if side and self.target and len(w.screens()) > 1:
            all_, now = w.screens(), self.screen_now()
            order = sorted(range(len(all_)), key=lambda i: all_[i]["left"])
            i = order.index(now) + (1 if side[1] == "right" else -1)
            self.move(str(order[i % len(order)] + 1))
            return "quietly"
        size = {"win+up": "maximize", "win+down": "minimize"}.get(combo.lower().replace(" ", ""))
        if size and self.target:                # exactly, and also if that window is not in front
            self.size(size)
            return "quietly"
        codes = w.key_codes(combo)
        if len(codes) == 1 and codes[0] in w.MEDIA:             # play, pause, louder: works from anywhere
            w.press(combo)
            return "quietly"
        if combo.lower().replace(" ", "") in limits.START:
            raise Refused("use open X to start something, or start_menu X if it has to be the start menu")
        if combo.lower().replace(" ", "") in limits.NEVER:
            raise Refused("that shortcut is not allowed. Use open or run instead")
        if 0x5B not in codes:
            self.typing_ok()
        with w.borrow(None if 0x5B in codes else self.target, keep=combo.lower() in ("alt+tab",), stopped=self.stopped):
            if inside is not None:
                try:
                    inside.SetFocus()
                    time.sleep(0.05)
                except Exception:
                    pass
            self.no_password() if len(codes) == 1 and codes[0] >= 0x30 and codes[0] < 0x5B else None
            w.press(combo)
        return "with the keyboard"

    def popup(self):
        """Closes the small window or message that is in the way. Returns what it did."""
        scene = self.look(False)
        if not scene["win"]:
            raise Refused("choose a window first")
        x0, y0, ww, hh = w.rect_of(self.target)
        page = scene["lines"].index("-- the web page") if "-- the web page" in scene["lines"] else -1
        inside = {int(m[1]) for line in scene["lines"][page + 1:] if (m := re.match(r"\[(\d+)\]", line))}
        best = []
        for n, it in self.items.items():
            name = re.sub(r"\s+", " ", it["name"].lower()).strip(" .!")
            rank = next((i for i, p in enumerate(DISMISS) if p.fullmatch(name)), None)
            if rank is None or n not in inside or not it["enabled"] or it["role"] not in ("button", "link", "image", "text", "menu item"):
                continue
            if page < 0 and it["box"][1] < y0 + 44 and it["box"][0] > x0 + ww * 0.8 and ww > 700:
                continue                        # the X of the whole window
            best.append((rank, n, it["name"]))
        for _, n, name in sorted(best)[:2]:
            before, was = self.tiny(), self.target
            self.click(n)
            self.settle()
            if not w.user32.IsWindow(was) or self.differs(before, self.tiny()):
                return f"pressed \"{name}\""
        before = self.tiny()
        self.key("escape")
        self.settle()
        if self.differs(before, self.tiny()):
            return "pressed escape and something changed. Look if it is gone"
        raise Refused("no button that closes it could be read, and escape did nothing. Look, then click_at exactly on its X or its button")

    def volume(self, text):
        """0 to 100, mute or unmute. Exactly, not by pressing keys and hoping."""
        t = text.lower().strip()
        m = re.search(r"\d+", t)
        if not m and "mute" not in t:
            raise Refused("volume needs a number from 0 to 100, or mute or unmute")
        level = min(100, int(m[0])) if m else None
        try:
            import sound
            was = sound.volume()
            now = sound.volume(level, None if "mute" not in t else "un" not in t)
            self.can_undo(f"the volume is {was[0]} percent again", lambda: sound.volume(*was))
            return f"the volume is {now[0]} percent" + (" and muted" if now[1] else "")
        except Exception as e:
            self.log(f"hands: volume: {e!r}")
        if level is None:
            w.press("volumemute")
            return "pressed the mute key"
        for _ in range(50):                     # all the way down, then up in steps of 2
            w.press("volumedown")
        for _ in range(level // 2):
            w.press("volumeup")
        return f"the volume is about {level} percent"

    def scroll(self, way, n=0, much=1.0):
        """way is -1 for down and 1 for up. much: 1 is most of what you see, 0.3 a bit, 99 all the way to the end."""
        it, x0 = self.items.get(n), w.rect_of(self.target) if self.target else None
        if not x0:
            raise Refused("choose a window first")
        x, y = (it["box"][0] + it["box"][2] / 2, it["box"][1] + it["box"][3] / 2) if it else (x0[0] + x0[2] * 0.55, x0[1] + x0[3] * 0.6)
        self.cursor.glide(x, y)
        self.cursor.scroll(-way)
        before = self.tiny()

        def quiet():
            """The scrollable part of the window with the biggest area."""
            c = self.uia.CreateAndCondition(self.uia.CreatePropertyCondition(CAN["scroll"], True), self.uia.CreatePropertyCondition(30058, True))
            a = self.uia.ElementFromHandle(self.target).FindAllBuildCache(7, c, self.want)
            best, most = None, 0
            for i in range(min(a.Length if a else 0, 40)):
                r = a.GetElement(i).CachedBoundingRectangle
                inside = it is None or r.left <= x <= r.right and r.top <= y <= r.bottom
                area = (r.right - r.left) * (r.bottom - r.top)
                if inside and area > most:
                    best, most = a.GetElement(i), area
            if best is None:
                return False
            p = best.GetCurrentPattern(10004).QueryInterface(self.m.IUIAutomationScrollPattern)
            if much > 20:
                p.SetScrollPercent(-1, 100 if way < 0 else 0)
            elif much < 0.6:                    # small steps, 4 and 1 are what the arrow keys do
                for _ in range(3):
                    p.Scroll(2, 4 if way < 0 else 1)
            else:
                for _ in range(max(1, min(12, round(much)))):
                    p.Scroll(2, 3 if way < 0 else 0)
            return True
        try:
            if self.uia and later(quiet, 3)[1]:
                time.sleep(0.2)
                if self.differs(before, self.tiny()):
                    return "scrolled"
        except Exception:
            pass
        with w.borrow(self.target, stopped=self.stopped):
            if much > 20:                       # the keys go to the real end, the wheel would take forever
                w.wheel(x, y, way * 2)
                w.press("ctrl+end" if way < 0 else "ctrl+home") if not it else w.wheel(x, y, way * 60, 0.004)
            else:
                w.wheel(x, y, way * max(1, round(6 * much)))
        time.sleep(0.25)
        if self.differs(before, self.tiny()):
            return "scrolled"
        if not it and much < 20:                # some programs only listen to the keyboard
            try:
                self.key("pagedown" if way < 0 else "pageup")
                time.sleep(0.25)
            except (Refused, OSError):
                pass
        return "scrolled" if self.differs(before, self.tiny()) else "nothing moved, this is the end"

    def keep_scrolling(self, way, slow=False, seconds=600):
        """Slowly and evenly, until the user says stop or the end comes."""
        if not self.target:
            raise Refused("choose a window first")
        x, y, a, b = w.rect_of(self.target)
        end, last, still = time.time() + seconds, self.tiny(), 0
        while time.time() < end and not self.stopped():
            try:
                with w.borrow(self.target, keep=True, stopped=self.stopped):
                    w.wheel(x + a * 0.55, y + b * 0.6, way)
            except OSError:
                break
            for _ in range(24 if slow else 10):
                if self.stopped():
                    break
                time.sleep(0.05)
            new = self.tiny()
            still = 0 if self.differs(last, new) else still + 1
            last = new
            if still >= 6:
                return "This is the end."
        return "Stopped scrolling."

    def scroll_to(self, text):
        """Scrolls until something with these words shows up. Most programs also tell about what is further down, so that is one jump."""
        if not self.target:
            raise Refused("choose a window first")
        want = text.strip().strip("\"'").strip()
        if len(want) < 2:
            raise Refused("scroll_to needs the words to look for")
        x0, y0, a, b = w.rect_of(self.target)

        def seen(e):
            r = e.CurrentBoundingRectangle
            return r.bottom > r.top and y0 + b * 0.08 < (r.top + r.bottom) / 2 < y0 + b * 0.95 and x0 <= (r.left + r.right) / 2 <= x0 + a

        def jump():
            c = self.uia.CreatePropertyConditionEx(NAME, want, 3)      # 3: also as a part of the name, in small or big letters
            found = self.uia.ElementFromHandle(self.target).FindAll(4, c)
            every = [found.GetElement(i) for i in range(min(found.Length if found else 0, 30))]
            every.sort(key=lambda e: len(e.CurrentName or ""))
            for e in every[:8]:
                if e.CurrentControlType in (WINDOW, DOCUMENT, 50019, 50004, 50003):       # the title of the page or a tab is not the place
                    continue
                if seen(e):
                    return tidy(e.CurrentName, 60)
                p = e.GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(self.m.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(0.4)
                    if seen(e):
                        return tidy(e.CurrentName, 60)
            return None
        end = time.time() + 25
        while time.time() < end and not self.stopped():
            try:
                ok, name = later(jump, 6)
            except Exception:
                name = None
            if name:
                x, y, a, b = w.rect_of(self.target)
                self.cursor.glide(x + a * 0.5, y + b * 0.5)
                return f"\"{name}\" is on the screen now"
            if self.scroll(-1, 0, 2.0).startswith("nothing"):
                break
        raise Refused(f"\"{want[:60]}\" did not show up anywhere on this page")

    # ---- tabs and videos in a browser ----
    def parts(self):
        """Everything in the window as (element, kind, name, box, chosen), and the box of the web page."""
        out = []
        for e in self.nodes(self.target) if self.target else []:
            try:
                r = e.CachedBoundingRectangle
                out.append((e, e.GetCachedPropertyValue(KIND), tidy(e.GetCachedPropertyValue(NAME), 160), (r.left, r.top, r.right - r.left, r.bottom - r.top),
                            bool(e.GetCachedPropertyValue(SELECTED))))
            except Exception:
                continue
        pages = [x[3] for x in out if x[1] == DOCUMENT and x[3][2] > 200 and x[3][3] > 200]
        return out, max(pages, key=lambda b: b[2] * b[3], default=None)

    def tabs(self):
        """The open tabs of the browser window it works in. Tabs inside the web page do not count."""
        every, page = self.parts()
        return [x for x in every if x[1] == 50019 and x[2] and not (page and page[0] <= x[3][0] and page[1] <= x[3][1] and x[3][1] + x[3][3] <= page[1] + page[3] + 4)]

    @staticmethod
    def meant(name, tabs):
        """The tabs that the user means with this name."""
        want = [x for x in re.findall(r"[a-z0-9]+", name.lower()) if x not in ("the", "my", "tab", "page", "website", "site", "one", "with", "called", "com", "www", "net", "org") and x not in BROWSERS]
        if not want:
            return []
        joined = "".join(want)
        if re.fullmatch(r"(?:blank|empty|new|unused)", " ".join(want)):       # "the blank tab"
            return [t for t in tabs if closing.BLANK.match(t[2].strip())]
        out = [t for t in tabs if joined in re.sub(r"[^a-z0-9]", "", t[2].lower()) or all(re.search(rf"\b{re.escape(x)}", t[2].lower()) for x in want)]
        if not out and len(joined) > 4:         # the ears may have spelled it a bit differently
            def near(t):
                ws = re.findall(r"[a-z0-9]+", t[2].lower())
                return max((difflib.SequenceMatcher(None, joined, "".join(ws[i:i + n])).ratio() for i in range(len(ws)) for n in (1, 2, 3)), default=0)
            best = max(tabs, key=near, default=None)
            out = [best] if best and near(best) > 0.8 else []
        return out

    def with_tab(self, name):
        """Goes to the browser window that has this tab. Returns the fitting tabs."""
        here = self.target
        order = ([here] if here and w.app_of(here) in BROWSERS else []) + [x["hwnd"] for x in self.windows() if x["app"] in BROWSERS and not x["closed"] and x["hwnd"] != here]
        for h in order[:6]:
            if w.user32.IsIconic(h):
                continue
            self.target = h
            found = self.meant(name, self.tabs())
            if found:
                return found
        self.target = here
        titles = [(None, 0, re.sub(r"\s[-\u2014]\s[^-\u2014]*$", "", x["title"]), x["hwnd"], True) for x in self.windows() if x["app"] in BROWSERS and not x["closed"]]
        hit = self.meant(name, titles)          # its tabs could not be read, but the window has the name of the tab in front
        if hit:
            self.target = hit[0][3]
            return [(None, 0, hit[0][2], w.rect_of(self.target), True)]
        raise Refused(f"there is no tab called \"{name[:50]}\"")

    def press_tab(self, tab, button="left"):
        x, y, a, b = tab[3]
        self.cursor.glide(x + min(a / 2, 90), y + b / 2)
        self.cursor.click()
        self.real_click(x + min(a / 2, 90), y + b / 2, button)

    def go_tab(self, name):
        """Switches to an open tab by its name."""
        found = self.with_tab(name)
        tab = next((x for x in found if x[4]), found[0])
        if limits.closed(tab[2], self.cfg["closed_drives"]) or limits.MONEY.search(tab[2]):
            raise Refused("that tab is off limits")
        if not tab[4]:
            old = w.text_of(self.target)
            p = self.use({"el": tab[0]}, "select")
            try:
                later(p.Select, 1.5) if p else None
                time.sleep(0.2)
            except Exception:
                pass
            if w.text_of(self.target) == old:
                self.press_tab(tab)
                time.sleep(0.2)
        w.front(self.target)
        return f"now in the tab \"{tab[2][:60]}\""

    def close_tab(self, name="", every=False, exactly=""):
        """Closes the tab in front, or the one with this name, without leaving the page that is open. exactly: its whole name, the user picked it."""
        if exactly:
            tab = None
            for h in [self.target] + [x["hwnd"] for x in self.windows() if x["app"] in BROWSERS and not x["closed"]]:
                self.target = h
                tab = next((x for x in self.tabs() if x[2] == exactly), None) if h else None
                if tab:
                    break
            if not tab:
                raise Refused(f"the tab \"{exactly[:50]}\" is gone")
            if tab[4]:
                return self.close_tab()
            many = len(self.tabs())
            self.press_tab(tab, "middle")
            time.sleep(0.35)
            if len(self.tabs()) >= many:
                raise Refused("the tab is still there")
            self.can_undo("the tab is back", lambda h=self.target: self.shortcut_in(h, "ctrl+shift+t"))
            return f"closed the tab \"{exactly[:60]}\""
        if not name:
            if not self.in_browser():
                self.use_front(BROWSERS)
            if not self.in_browser():
                raise Refused("there is no browser window")
            title = re.sub(r"\s[-\u2014]\s[^-\u2014]*$", "", w.text_of(self.target))
            h, whole, url, many = self.target, w.text_of(self.target), self.address(), len(self.tabs())
            self.key("ctrl+w")
            end = time.time() + 1.5
            while time.time() < end and w.user32.IsWindow(h) and w.user32.IsWindowVisible(h) and w.text_of(h) == whole:
                time.sleep(0.06)
            if w.user32.IsWindow(h) and w.user32.IsWindowVisible(h) and w.text_of(h) == whole and many and len(self.tabs()) >= many:      # two tabs can have the same name
                raise Refused("the tab is still there, maybe the page asks if you really want to leave")
            self.note_shut("tab", title, url)
            self.can_undo("the tab is back", lambda: self.shortcut_in(h, "ctrl+shift+t"))
            return f"closed the tab \"{tidy(title, 60)}\""
        gone = []
        if not every:                           # two different tabs with that name: the user has to say which
            here = self.target
            found = self.with_tab(name)
            if len({x[2] for x in found}) > 1:
                self.target = here
                raise Several([x[2] for x in found])
        for _ in range(20 if every else 1):
            try:
                found = self.with_tab(name)
            except Refused:
                if gone:
                    break
                raise
            tab, many = next((x for x in found if x[4]), found[-1]), len(self.tabs())
            if tab[4]:
                self.key("ctrl+w")
            else:
                self.press_tab(tab, "middle")   # closes it right where it is
            time.sleep(0.35)
            if w.user32.IsWindow(self.target) and w.user32.IsWindowVisible(self.target) and len(self.tabs()) >= many:
                self.press_tab(tab)
                time.sleep(0.25)
                self.key("ctrl+w")
                time.sleep(0.2)
            gone.append(tab[2][:50])
            self.can_undo("the tab is back", lambda h=self.target: self.shortcut_in(h, "ctrl+shift+t"))
        return f"closed the tab \"{gone[0]}\"" if len(gone) == 1 else f"closed {len(gone)} tabs"

    def press_part(self, part):
        """Presses something that parts() found: first through the program itself, then with the mouse."""
        x, y, a, b = part[3]
        self.cursor.glide(x + a / 2, y + b / 2)
        self.cursor.click()
        before = self.tiny()
        p = self.use({"el": part[0]}, "press")
        if p:
            try:
                later(p.Invoke, 1.5)
                time.sleep(0.35)
                if self.differs(before, self.tiny()):
                    return
            except Exception:
                pass
        self.real_click(x + a / 2, y + b / 2)

    def videos(self, every, page):
        """The videos on the page, in reading order, each once."""
        out, names = [], set()
        for x in every:
            e, kind, name, (a, b, c, d), _ = x
            if kind == 50005 and VIDEO.search(name) and c > 60 and not re.search(r"sponsored|\bad\b", name, re.I) and not (page and b + d / 2 > page[1] + page[3]):
                same = re.sub(r"[^a-z0-9]", "", name.lower())[:60]
                if same not in names:
                    names.add(same)
                    out.append(x)
        out.sort(key=lambda x: (round(x[3][1] / 90), x[3][0]))
        return out

    def video(self, what):
        """play, pause, mute, unmute, skip, full screen, next, or a number for that video on the page."""
        what = what.lower().strip()
        if not self.in_browser():
            self.use_front(BROWSERS)
        if not self.in_browser():
            raise Refused("there is no browser window")
        every, page = self.parts()

        def button(pattern):
            return next((x for x in every if x[1] in (50000, 50031, 50002, 50020) and re.match(pattern, x[2], re.I)), None)
        if what == "live":
            b = button(r"(skip ahead to |go |jump to |back to )?live\b|watching live")
            if not b:
                raise Refused("there is no live button on the page right now")
            if b[2].lower().startswith("watching"):
                return "it is live already"
            self.press_part(b)
            return "it is live now"
        number = re.match(r"\d+", what)
        play, pause = button(r"(play|replay|resume)( video)?( \(k\)|$| keyboard)"), button(r"pause( video)?( \(k\)|$| keyboard)")
        if what == "play" and pause:
            return "it is already playing"
        if what == "pause" and play and not pause:
            return "it is already paused"
        if what in ("play", "pause") and (play or pause):
            want, part = ("pause", play) if what == "play" else ("play|replay", pause)
            for go in range(2):
                self.press_part(part) if not go else self.real_click(part[3][0] + part[3][2] / 2, part[3][1] + part[3][3] / 2)
                end = time.time() + 1.6
                while time.time() < end:        # the button turns into the other one when it worked
                    if any(x[1] in (50000, 50031) and re.match(rf"({want})( video)?( \(k\)|$| keyboard)", x[2], re.I) for x in self.parts()[0]):
                        break
                    time.sleep(0.12)
                else:
                    continue
                break
            else:
                raise Refused(f"the {what} button was pressed, but the video did not react")
            return "the video plays" if what == "play" else "the video is paused"
        if what in ("mute", "unmute", "skip", "next") or what.startswith("full"):
            b = button({"mute": r"mute\b", "unmute": r"unmute\b", "skip": r"skip( ads?| video)?\W*$", "next": r"next( video)?( \(|$)"}.get(what, r"(enter )?full ?screen"))
            if b:
                self.press_part(b)
                return {"mute": "the video is muted", "unmute": "the video has sound again", "skip": "skipped it", "next": "went to the next video"}.get(what, "it is full screen")
            if what.startswith("full"):
                self.key("f11")
                return "it is full screen"
            raise Refused(f"there is no {what} button on the page right now")
        found = self.videos(every, page)
        n = int(number[0]) if number else 1
        if what in ("play",) or number:
            if len(found) < n:
                raise Refused("no video with that number is on the screen. Use look and click_at" if number else "no video could be read on this page. Use look and click_at")
            title = re.sub(r"\s*\d+ (second|minute|hour)s?.*$", "", found[n - 1][2])
            old = w.text_of(self.target)
            self.press_part(found[n - 1])
            self.page_opens(tidy(old, 80))
            return f"opened the video \"{title[:80]}\""
        raise Refused("video needs play, pause, mute, unmute, skip, next, live, full screen or a number")

    # ---- windows ----
    def size(self, how, h=None):
        h = h or self.target
        if not h or not w.user32.IsWindow(h):
            raise Refused("choose a window first")
        if self.info(h)["closed"]:
            raise Refused("that window is off limits")
        was = 6 if w.user32.IsIconic(h) else 3 if w.user32.IsZoomed(h) else 9
        w.user32.ShowWindowAsync(h, {"maximize": 3, "minimize": 6, "restore": 9}[how])
        self.can_undo("the window is as before", lambda: w.user32.ShowWindowAsync(h, was))
        time.sleep(0.25)
        return {"maximize": "the window is maximized", "minimize": "the window is minimized", "restore": "the window has its normal size"}[how]

    @staticmethod
    def box_of(h):
        return w.rect_of(h)

    def screen_now(self, h=None):
        return screens.of(w.rect_of(h or self.target), w.screens()) if h or self.target else 0

    def address(self):
        """The address of the page in front, or ''."""
        try:
            for e in self.nodes(self.target):
                if e.GetCachedPropertyValue(KIND) in (EDIT, 50003) and re.search(r"address|url|search with|adresse", str(e.GetCachedPropertyValue(NAME) or ""), re.I):
                    v = str(e.GetCachedPropertyValue(VALUE) or "").strip()
                    if re.match(r"(https?://)?[\w-]+(\.[\w-]+)+(:\d+)?([/?#]\S*)?$", v) and not limits.MONEY.search(v):
                        return v if v.startswith("http") else "https://" + v
        except Exception:
            pass
        return ""

    def note_shut(self, kind, title, place):
        self.shut = (self.shut + [(kind, title, place, time.time())])[-8:]

    def bring_back(self, name=""):
        """Opens something again that was closed lately."""
        lately = [x for x in self.shut if time.time() - x[3] < 7200]
        name = " ".join(x for x in re.findall(r"[\w'-]+", name) if x.lower() not in ("the", "my", "live", "stream", "video", "page", "tab", "window", "program", "game", "website", "youtube", "site"))
        hit = lately[-1:] if not name else [x for x in reversed(lately) if self.meant(name, [(None, 0, x[1], None, False)])][:1]
        if not hit or not hit[0][2]:
            raise Refused("that was not closed lately")
        kind, title, place, _ = hit[0]
        self.shut.remove(hit[0])
        self.open(("url", place, "") if kind == "tab" else ("path", place, ""))
        return f"\"{title[:60]}\" is open again"

    def drag(self, n, to):
        """Drags the thing with this number to another one, to a place on the picture, or to another screen."""
        it = self.item(n)
        x, y, a, b = self.box(it)
        x, y = x + min(a / 2, 90), y + b / 2
        m = re.match(r"\[?(\d+)\]?$", to.strip())
        if m and int(m[1]) in self.items:
            q, r, c, d = self.box(self.items[int(m[1])])
            x2, y2 = q + c / 2, r + d / 2
        elif re.match(r"\D*\d+\D+\d+", to):
            x2, y2, _ = self.point(to)
        else:
            all_ = w.screens()
            i = screens.pick(to, all_, self.screen_now())
            if i is None:
                raise Refused("drag needs where to: the number of a thing, a place like 500,300 or a screen like left")
            x2, y2 = all_[i]["left"] + all_[i]["width"] / 2, all_[i]["top"] + all_[i]["height"] * 0.4
        before = self.tiny()
        self.cursor.glide(x, y)
        with w.borrow(self.target, stopped=self.stopped):
            w.drag(x, y, x2, y2, self.stopped)
        self.settle(0.2)
        return "dragged it" if self.differs(before, self.tiny()) else "nothing on the screen changed"

    def move_tab(self, where, name=""):
        """Puts one tab on another screen, in a window of its own. The other tabs stay where they are."""
        if name:
            found = self.with_tab(name)
            tab = next((x for x in found if x[4]), found[0])
        else:
            if not self.in_browser():
                self.use_front(BROWSERS)
            if not self.in_browser():
                raise Refused("there is no browser window")
            tab = next((x for x in self.tabs() if x[4]), None)
        src, all_ = self.target, w.screens()
        if len(all_) < 2:
            raise Refused("there is only one screen")
        now = self.screen_now(src)
        to = screens.pick(where, all_, now)
        if to is None:
            raise Refused(f"there is no such screen. There are: {', '.join(screens.names(all_))}")
        called, many = screens.names(all_)[to], self.tabs()
        if len(many) == 1:                      # it is alone already, so the window goes
            return self.move(where, src)
        if tab and tab[0] is not None and not tab[4]:
            self.go_tab(tab[2])
            tab = next((x for x in self.tabs() if x[4]), tab)
        title, big, url = re.sub(r"\s[-\u2014]\s[^-\u2014]*$", "", w.text_of(src)), bool(w.user32.IsZoomed(src)), self.address()
        before, new = {x["hwnd"] for x in self.windows()}, None

        def fresh(seconds):
            end = time.time() + seconds
            while time.time() < end and not self.stopped():
                hit = next((x["hwnd"] for x in self.windows() if x["hwnd"] not in before and x["app"] in BROWSERS), None)
                if hit:
                    return hit
                time.sleep(0.1)
            return None
        if tab and tab[0] is not None:          # like a person: hold the tab and drag it over there
            x, y, a, b = tab[3]
            s = all_[to]
            self.cursor.glide(x + min(a / 2, 90), y + b / 2)
            try:
                with w.borrow(src, keep=True, stopped=self.stopped):
                    w.drag(x + min(a / 2, 90), y + b / 2, s["left"] + s["width"] * 0.4, s["top"] + s["height"] * 0.35, self.stopped)
                new = fresh(2.5)
            except OSError as e:
                self.log(f"hands: dragging the tab: {e!r}")
        if not new and url:                     # else a new window with the same page, and the old tab gets closed
            self.log("hands: the tab did not come off, so its page opens in a new window")
            subprocess.Popen([w.path_of(src), "--new-window", url], creationflags=NO_WINDOW)
            new = fresh(8)
            if new:
                self.target = src
                if w.text_of(src).startswith(title[:30]):
                    self.key("ctrl+w")
        if not new:
            raise Refused("the tab could not be taken out of its window")
        time.sleep(0.4)
        self.target = new
        if self.screen_now(new) != to:
            w.move_to(new, all_[to], all_[self.screen_now(new)])
        if big and not w.user32.IsZoomed(new):
            w.user32.ShowWindowAsync(new, 3)
        time.sleep(0.2)
        if self.screen_now(new) != to:
            raise Refused("the tab has its own window now, but that did not move")
        return f"the tab \"{title[:60]}\" is on the {called} screen now, in its own window"

    def move(self, where, h=None):
        """Puts a window on another screen: left, right, main, other, 2."""
        h, all_ = h or self.target, w.screens()
        if not h or not w.user32.IsWindow(h):
            raise Refused("choose a window first")
        if self.info(h)["closed"]:
            raise Refused("that window is off limits")
        if len(all_) < 2:                       # then left means the left half
            half = re.search(r"\b(left|right)\b", where, re.I)
            if not half:
                raise Refused("there is only one screen")
            self.target = h
            self.key(f"win+{half[1].lower()}")
            return f"moved it to the {half[1].lower()} half"
        now = self.screen_now(h)
        to = screens.pick(where, all_, now)
        if to is None:
            raise Refused(f"there is no such screen. There are: {', '.join(screens.names(all_))}")
        name = screens.names(all_)[to]
        if to == now:
            return f"it is on the {name} screen already"
        w.move_to(h, all_[to], all_[now])
        if self.screen_now(h) != to:
            raise Refused("the window did not move, maybe it runs as administrator")
        self.can_undo("moved the window back", lambda: w.move_to(h, all_[now], all_[to]))
        x, y, a, b = w.rect_of(h)
        self.cursor.glide(x + a / 2, y + min(40, b / 2))
        return f"moved it to the {name} screen"

    def guarded(self):
        """Is this the window of an administrator program, where Windows ignores us?"""
        return bool(self.target) and w.guarded(self.target)

    def seen_on(self, where, name=""):
        """The windows somebody can see on this screen, the front one first. What is all behind another one does not count. name: only those of this program."""
        all_ = w.screens()
        i = screens.pick(where, all_, self.screen_now()) if len(all_) > 1 else 0
        out, over = [], []
        for x in self.windows() if i is not None else []:
            if w.user32.IsIconic(x["hwnd"]) or screens.of(w.rect_of(x["hwnd"]), all_) != i:
                continue
            a, b, c, d = w.rect_of(x["hwnd"])
            hidden = any(p <= a + 12 and q <= b + 12 and p + r >= a + c - 12 and q + s >= b + d - 12 for p, q, r, s in over)
            over.append((a, b, c, d))
            if not x["closed"] and (name or not hidden):
                out.append(x)
        mine = {x["hwnd"] for x in self.open_window(name)} if name else ()
        return [x for x in out if x["hwnd"] in mine] if name else out

    def on_screen(self, where, apps=()):
        """The window that is on top on this screen, best one of these programs."""
        all_ = w.screens()
        i = screens.pick(where, all_, self.screen_now()) if len(all_) > 1 else None
        here = [x for x in self.windows() if not x["closed"] and not w.user32.IsIconic(x["hwnd"]) and screens.of(w.rect_of(x["hwnd"]), all_) == i] if i is not None else []
        return next((x["hwnd"] for x in here if x["app"] in apps), None) or (here[0]["hwnd"] if here and not apps else None)

    def browser_window(self, has="", other=False):
        """A browser window: the one with this tab or title, or another one than the one in front."""
        found = [x for x in self.windows() if x["app"] in BROWSERS and not x["closed"]]
        if has:
            old = self.target
            try:
                self.with_tab(has)
                return self.target
            except Refused:
                self.target = old
            hit = self.meant(has, [(None, 0, x["title"], x["hwnd"], False) for x in found])
            return hit[0][3] if hit else None
        return next((x["hwnd"] for x in found[1:]), None) if other else found[0]["hwnd"] if found else None

    def open_window(self, name):
        """The open windows that the user means with this name, the front one first."""
        want = re.findall(r"[a-z0-9]+", name.lower())
        joined, out = "".join(want), []
        same = {"fileexplorer": "explorer", "files": "explorer", "vscode": "code", "visualstudiocode": "code", "edge": "msedge", "microsoftedge": "msedge", "googlechrome": "chrome",
                "word": "winword", "powerpoint": "powerpnt", "terminal": "windowsterminal", "obs": "obs64", "obsstudio": "obs64"}.get(joined)
        for x in self.windows():
            if same and x["app"] == same and not x["closed"] and (same != "explorer" or w.class_of(x["hwnd"]) == "CabinetWClass" and not re.search(r"control panel|network connections", x["title"], re.I)):
                out.append(x)
                continue
            app, title = re.sub(r"[^a-z0-9]", "", x["app"].replace("webhelper", "")), x["title"].lower()
            last = re.split(r"\s[-\u2014]\s", title)[-1]
            if want and not x["closed"] and (joined == app or joined == re.sub(r"[^a-z0-9]", "", last) or len(joined) > 3 and all(re.search(rf"\b{re.escape(q)}\b", last) for q in want)):
                out.append(x)
        return out

    def type_here(self, text):
        """Types where the cursor is, in the window that the user has in front. For dictation."""
        front = w.user32.GetForegroundWindow()
        mine = not front or w.pid_of(front) == os.getpid()
        x = next((x for x in self.windows() if mine or x["hwnd"] == front), None)
        if not x:
            raise Refused("click into the text box you want first")
        self.target = x["hwnd"]
        self.typing_ok()
        if limits.SECRET.search(text):
            raise Refused("that looks like a secret, so please type it yourself")
        self.cursor.mode("type")
        try:
            with w.borrow(self.target, keep=True, stopped=self.stopped):
                self.no_password()
                if len(text) < 8 or not w.paste(text):
                    w.write(text, "enter" if x["app"] not in BROWSERS | limits.CHATS else "shift+enter")
        finally:
            self.cursor.mode("")
        self.can_undo("took the text back", lambda h=self.target: self.shortcut_in(h, "ctrl+z"))
        return "typed it"

    def untype(self, count):
        """Takes the last letters back, after "scratch that"."""
        self.typing_ok()
        with w.borrow(self.target, keep=True, stopped=self.stopped):
            for _ in range(min(count, 1500)):
                w.send(w.key(8, 14), w.key(8, 14, 2))
                time.sleep(0.004)
        return "took it back"

    def window(self, n):
        h = self.order[n - 1] if 0 < n <= len(getattr(self, "order", [])) else None
        if not h or not w.user32.IsWindow(h):
            raise Refused(f"there is no window w{n}")
        if self.info(h)["closed"]:
            raise Refused("that window is off limits")
        self.target = h
        if w.user32.IsIconic(h):
            w.user32.ShowWindowAsync(h, 4)       # show it without taking your keyboard away
            time.sleep(0.3)
        x, y, a, b = w.rect_of(h)
        self.cursor.glide(x + a / 2, y + min(40, b / 2))
        return self.info(h)["title"]

    def see_screen(self, n):
        all_ = w.screens()
        if not 1 <= n <= len(all_):
            raise Refused(f"there are only {len(all_)} screens")
        self.screen, self.target = n - 1, None
        s = all_[n - 1]
        self.cursor.glide(s["left"] + s["width"] / 2, s["top"] + s["height"] / 2)

    # ---- opening things ----
    def find_app(self, name, literal=False):
        """(name, id) of the start menu entry that fits best. literal: the user means the one that is really called that, not the one picked for it."""
        if literal or self.literal:
            hit = programs.exact(name, self.menu)
            if hit:
                return hit
        want = " ".join(re.findall(r"[a-z0-9+#]+", name.lower()))
        mine = programs.picked(name, self.menu)
        if mine:
            return mine
        best, score = None, 0.0
        for title, app in self.menu:
            have = " ".join(re.findall(r"[a-z0-9+#]+", title.lower()))
            s = 1.0 if have == want else 0.93 - len(have) / 1000 if want and re.search(rf"\b{re.escape(want)}\b", have) else \
                difflib.SequenceMatcher(None, want, have).ratio() * 0.95
            if re.search(r"uninstall|readme|help|website|documentation", have) and not re.search(r"uninstall|help", want):
                s -= 0.4
            if s > score:
                best, score = (title, app), s
        if score < 1:                           # Minecraft is started with its launcher, whichever is there
            best, score = (hit, 1) if (hit := programs.other(name, self.menu)) else (best, score)
        return best if score >= 0.74 else None

    def is_site(self, t):
        """minecraft.net is the website, even if a game called Minecraft is installed. Battle.net is a program, if one has exactly that name."""
        if not re.match(r"[\w-]+(\.[\w-]+)*\.[a-z]{2,}(:\d+)?([/?#]\S*)?$", t, re.I):
            return False
        if re.search(r"\.(exe|lnk|bat|cmd|msi|txt|pdf|docx?|xlsx?|pptx?|csv|json|png|jpe?g|gif|webp|mp[34]|wav|mkv|zip|rar|7z|html?|py|js|md|log|ini)$", t, re.I):
            return False
        return not any(re.search(rf"(?<![\w.]){re.escape(t.lower())}(?!\w)", title.lower()) for title, _ in self.menu)

    def plan_open(self, text):
        """What open would do: (kind, target, question or '')."""
        t = os.path.expandvars(text.strip().strip("\"'"))
        d = self.cfg["closed_drives"]
        if limits.closed(t, d):
            raise Refused("that place is off limits")
        if re.match(r"ms-settings:[\w-]*$", t, re.I):
            return "uri", t, ""
        panel = PANELS.get(re.sub(r"[^a-z]+", " ", re.sub(r"\b(?:the|my|window|settings|control|properties)\b", " ", t.lower())).strip()) or PANELS.get(t.lower())
        if panel:                               # old windows of Windows itself that no start menu lists
            return "panel", str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / panel), ""
        t = re.sub(r"^([\w -]+)\.exe$", r"\1", t, flags=re.I)                  # notepad.exe is notepad
        if re.match(r"(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(/\S*)?$", t, re.I):     # something on this PC or in the home network
            t = "http://" + t
        path = Path(os.path.expanduser(t))
        if re.match(r"([a-z]:[\\/]|~|\\\\)", t, re.I):
            if t.startswith("\\\\"):
                raise Refused("network places are off limits")
            if not path.exists() and path.suffix.lower() in (".exe", ".lnk", ""):
                app = next((a for a in (self.find_app(x) for x in (path.parent.name, path.stem) if len(x) > 2) if a), None) if path.suffix else None
                if app and not limits.closed(app[0]):
                    return "app", app, ""
            if not path.exists():
                raise Refused(f"{t} does not exist. Use find to look for it")
            real = str(path.resolve())
            if limits.closed(real, d):
                raise Refused("that place is off limits")
            return "path", real, f"Should I run {path.name}?" if path.is_file() and path.suffix.lower() in limits.PROGRAMS else ""
        if re.match(r"https?://", t, re.I) or self.is_site(t):
            url = t if re.match(r"https?://", t, re.I) else "https://" + t
            if limits.MONEY.search(url.split("?")[0]):
                raise Refused("money sites are off limits")
            return "url", url, ""
        app = self.find_app(t)
        if not app and time.time() - self.menu_at > 60:
            self.list_apps()
            app = self.find_app(t)
        if app:
            if limits.closed(app[0]):
                raise Refused("that program is off limits")
            return "app", app, ""
        home = Path.home()
        for base in (home / "Desktop", home, home / "Documents", home / "Downloads"):
            p = base / t
            if t and "\\" not in t and p.exists():
                return self.plan_open(str(p))
        close = difflib.get_close_matches(t.lower(), [a.lower() for a, _ in self.menu], 4, 0.4)
        raise Refused(f"nothing called \"{t}\" was found" + (f". Similar: {', '.join(close)}" if close else ""))

    def open(self, plan, inside=None):
        """inside: the browser window that a website should open in."""
        kind, what, _ = plan
        if inside and kind == "url" and w.user32.IsWindow(inside) and w.app_of(inside) in BROWSERS:
            w.front(inside)                     # browsers open links in the window that was used last
            time.sleep(0.2)
            path = w.path_of(inside)
        else:
            path = ""
        browser = path or self.browser or self.cfg.get("browser_exe")
        before = {x["hwnd"] for x in self.windows()}
        front = w.user32.GetForegroundWindow()
        old = w.text_of(front)
        game = kind == "app" and what[1].startswith(programs.RUN + "steam:")
        if kind == "app" and what[1].startswith(programs.RUN):
            place = what[1][len(programs.RUN):]
            if place.lower().endswith(".exe"):  # some programs only find their files from their own folder
                os.startfile(place, cwd=os.path.dirname(place))
            else:
                os.startfile(place)
        elif kind == "app":
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + what[1]], creationflags=NO_WINDOW)
        elif kind == "url" and browser:     # the browser that was picked, not the one Windows would take
            subprocess.Popen([browser, what], creationflags=NO_WINDOW)
        else:
            os.startfile(what)
        self.arrive(kind, what, before, front, old)
        if not self.target and game:
            return f"{what[0]} is starting. A game takes a while until its window shows up, that is normal"
        if not self.target:
            return "started it, but no window showed up yet"
        if kind == "url":                       # until the page has a name, like "YouTube - Chromium" instead of "Chromium"
            end = time.time() + 4
            while time.time() < end and not self.stopped() and not re.search(r"\S [-\u2014] \S", w.text_of(self.target)):
                time.sleep(0.1)
        self.settle(0.3, 5)
        if self.info(self.target)["closed"]:
            self.target = None
            raise Refused("that window is off limits")
        x, y, a, b = w.rect_of(self.target)
        self.cursor.glide(x + a / 2, y + min(60, b / 2))
        h, title = self.target, w.text_of(self.target)

        def shut():
            if h not in before:
                self.close_window(h)
            elif kind == "url" and w.user32.IsWindow(h):
                self.target = h
                self.close_tab("" if w.text_of(h) == title else re.split(r"\s[-\u2014]\s", title)[0])
            else:
                raise Refused("it was open before already")
        self.can_undo(f"closed \"{tidy(title, 40)}\"", shut)
        return f"opened, the window is \"{tidy(w.text_of(self.target), 60)}\""

    def arrive(self, kind, what, before, front, old):
        """Waits for the window of something that was just started and works in there from now on."""
        # A folder window is not the program, so that never counts as opened.
        folder = kind == "app" and not re.search(r"explorer|this pc|control panel|recycle", what[0], re.I)

        def wrong(h):
            return folder and w.class_of(h) == "CabinetWClass"
        # A link often opens in a browser that is there already, maybe without any visible change.
        start, end = time.time(), time.time() + (3 if kind == "url" else 12)
        while time.time() < end and not self.stopped():
            time.sleep(0.15)
            if kind == "app" and time.time() - start > 2.5:         # it was open already and only stays as it is
                name = what[0].lower()
                there = next((x for x in self.windows() if x["hwnd"] in before and not x["closed"] and x["app"] not in BROWSERS and (name in x["title"].lower() or x["app"] == name.replace(" ", ""))), None)
                if there:
                    self.target = there["hwnd"]
                    break
            new = next((x for x in self.windows() if x["hwnd"] not in before and not wrong(x["hwnd"])), None)
            now = w.user32.GetForegroundWindow()
            if new:
                self.target = new["hwnd"]
                break
            if now and w.pid_of(now) != os.getpid() and (now != front or w.text_of(now) != old) and w.text_of(now) and not wrong(now) and w.class_of(now) not in (
                    "Shell_TrayWnd", "Progman", "WorkerW", "ForegroundStaging", "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow"):
                self.target = now                # an open browser or program came to the front
                break
        else:
            hit = [x for x in self.windows() if kind == "url" and x["app"] in BROWSERS or kind == "app" and (what[0].lower() in x["title"].lower() or x["app"] in what[0].lower().replace(" ", "")) and x["app"]]
            self.target = hit[0]["hwnd"] if hit else None

    def start_menu(self, text):
        """Opens the start menu, types the name and presses Enter, like a person would."""
        if limits.closed(text, self.cfg["closed_drives"]):
            raise Refused("that is off limits")
        app = self.find_app(text, literal=True)
        if not app or limits.closed(app[0]):
            raise Refused(f"there is no program called \"{text[:60]}\" in the start menu")
        s, was = w.screens()[0], set(w.all_windows())
        self.cursor.glide(s["left"] + s["width"] / 2, s["top"] + s["height"] - 24)
        self.cursor.click()

        hosts = ("startmenuexperiencehost", "searchhost", "searchapp", "searchui", "shellexperiencehost")
        usual = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "CabinetWClass", "Button", "tooltips_class32", "TaskListThumbnailWnd",
                 "Desktop User Picture")        # the picture on top of a classic start menu is a window of its own, a click on it opens a folder

        def menu():
            """The open start menu: the one of Windows, or a classic one like StartAllBack, which belongs to the Explorer."""
            for h in w.all_windows():
                a, c = w.app_of(h), w.class_of(h)
                if a in hosts and (h == w.user32.GetForegroundWindow() or w.text_of(h)) or c == "DV2ControlHost" or a == "explorer" and h not in was and c not in usual:
                    return h
            return None

        def click_start():
            """The start button of a classic taskbar is a window of its own."""
            for h in w.all_windows():
                x, y, a, b = w.rect_of(h)
                if w.app_of(h) == "explorer" and w.class_of(h) == "Button" and a > 8 and s["left"] <= x < s["left"] + s["width"] and s["top"] <= y < s["top"] + s["height"]:
                    w.click(x + a / 2, y + b / 2)
                    return
        try:
            with w.borrow(None, stopped=self.stopped):      # keeps the menu in front until Enter is pressed
                w.user32.AllowSetForegroundWindow(-1)           # the menu may come to the front
                tray, here = w.user32.FindWindowW("Shell_TrayWnd", None), None
                # A program that runs as administrator swallows the Windows key, so there are other ways too. One after the other,
                # and only while no menu is there, because a second one would close it again.
                for name, way in (("key", lambda: w.press("win")), ("taskbar", lambda: w.user32.PostMessageW(tray, 0x112, 0xF130, 0)), ("button", click_start)):
                    try:
                        way()
                    except OSError:
                        continue
                    end = time.time() + 1.3
                    while not here and time.time() < end and not self.stopped():
                        time.sleep(0.05)
                        here = menu()
                    if here:
                        break
                self.log(f"hands: start menu: {name + ', ' + w.app_of(here) + ', ' + w.class_of(here) if here else 'none'}")
                if not here or w.user32.GetForegroundWindow() != here and not w.front(here):      # else the letters would land in some other window
                    raise LookupError
                self.cursor.mode("type")
                time.sleep(0.25)
                w.write(app[0])
                time.sleep(0.5)
                w.press("escape")               # the search may have something else on top, so it is started by its name instead
                time.sleep(0.1)
                if menu():
                    w.press("escape")
        except LookupError:
            self.log("hands: no start menu. Windows: " + ", ".join(f"{w.app_of(h)}/{w.class_of(h)[:30]}" for h in w.all_windows()[:8]))
            return "the start menu did not come up, so it was opened directly: " + self.open(("app", app, ""))
        finally:
            self.cursor.mode("work")
        return self.open(("app", app, "")).replace("opened,", "opened with the start menu,")

    def use_browser(self, name):
        """Links open in this browser from now on."""
        self.browser = w.browser_path(name) if name else ""
        if name:
            self.log(f"hands: browser for this task: {self.browser or name + ' was not found'}")

    def page_opens(self, old):
        """After Enter in the address bar: waits until the new page is there."""
        end = time.time() + 2.5
        while time.time() < end and not self.stopped() and tidy(w.text_of(self.target), 80) == old:
            time.sleep(0.08)
        self.settle(0.3, 3)

    def plan_delete(self, text):
        """(paths, question). Everything goes to the recycle bin."""
        t = text.strip().strip("\"'")
        t = re.sub(r"\$env:(\w+)", lambda m: os.environ.get(m[1], m[0]), t, flags=re.I)
        t = re.sub(r"^(\$home|~)(?=[\\/]|$)", lambda m: str(Path.home()), os.path.expandvars(t), flags=re.I)
        if limits.closed(t, self.cfg["closed_drives"]) or any(x.lower() in t.lower() + "\\" for x in self.cfg.get("own", ())):
            raise Refused("that place is off limits")
        if not re.match(r"[a-z]:[\\/]", t, re.I):
            raise Refused("delete needs the full path. Use find to get it")
        found = [t] if os.path.lexists(t) else sorted(glob.glob(t))[:501] if re.search(r"[*?]", Path(t).name) else []
        if not found:
            raise Refused(f"{t} does not exist. Use find to look for it")
        home = Path.home().resolve()
        keep = {home / x for x in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music", "AppData", "OneDrive")}
        for f in found:
            p = Path(f).resolve()
            if limits.closed(str(p), self.cfg["closed_drives"]):
                raise Refused("that place is off limits")
            if p == home or p in home.parents or p in keep or len(p.parts) < 3 and p.is_dir() or \
                    re.match(r"[a-z]:\\(windows|program files[^\\]*|programdata)(\\|$)", str(p), re.I):
                raise Refused("that is an important folder of Windows or of the user, it is never deleted")
        if len(found) > 500:
            raise Refused("that is more than 500 things at once, the user has to do that himself")
        one = Path(found[0])
        what = f"\"{one.name}\"" + (" and everything in it" if one.is_dir() else "") if len(found) == 1 else f"{len(found)} things in \"{one.parent.name}\""
        return found, f"Should I delete {what}? It goes to the recycle bin."

    def delete(self, paths):
        w.recycle([os.path.abspath(p) for p in paths])
        left = [p for p in paths if os.path.lexists(p)]
        if left:
            raise Refused(f"Windows did not delete {Path(left[0]).name}, it is probably in use")
        self.can_undo("it is back from the recycle bin", lambda: self.restore(paths))
        return "moved to the recycle bin"

    def search(self, text):
        return self.open(("url", self.cfg["search"] + quote_plus(text), ""))

    # ---- a terminal the user can see ----
    def terminal(self, cmd="", kind="powershell", new=False):
        """Types a command into a terminal window. Uses the one it opened before, if that is still there."""
        old = self.shells.get(kind)
        if new or not old or old[0].poll() is not None or not w.user32.IsWindow(old[1]):
            before = {x["hwnd"] for x in self.windows()}
            front = w.user32.GetForegroundWindow()
            p = subprocess.Popen(["cmd.exe"] if kind == "cmd" else ["powershell.exe", "-NoLogo", "-NoProfile"], creationflags=0x10, cwd=str(Path.home()))
            self.target = None
            self.arrive("terminal", kind, before, front, w.text_of(front))
            if not self.target:
                raise Refused("the terminal did not open")
            old = self.shells[kind] = (p, self.target)
        p, self.target = old
        if w.user32.IsIconic(self.target):
            w.user32.ShowWindowAsync(self.target, 4)
        x, y, a, b = w.rect_of(self.target)
        self.cursor.glide(x + min(a / 2, 260), y + min(b / 2, 120))
        if not cmd:
            return "a terminal is open"
        self.cursor.mode("type")
        try:
            r = self.console(p.pid, cmd)
        finally:
            self.cursor.mode("work")
        text = self.clean(r["text"])
        if r.get("cut") and limits.harmless(cmd) and '"' not in cmd:      # too long for the window, so get all of it once more
            try:
                text = self.clean(self.shell_out("cmd /c " + cmd if kind == "cmd" else cmd, 15)) or text
            except Refused:
                pass
        self.failed = bool(re.search(r"FullyQualifiedErrorId|CategoryInfo|is not recognized as", text))
        return ("the command FAILED: " if self.failed else "typed it, the terminal shows: ") + (text or "nothing new") + ("" if r["done"] else "\n(it is still running)")

    def console(self, pid, cmd, seconds=10):
        python = Path(sys.base_prefix) / "python.exe"
        p = subprocess.Popen([str(python), "-I", "-S", str(HERE / "console.py"), str(pid)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, creationflags=0x8)         # without a console of its own
        try:
            out, bad = p.communicate(json.dumps({"text": cmd, "seconds": seconds}).encode(), seconds + 15)
            return json.loads(out)
        except (subprocess.TimeoutExpired, ValueError):
            p.kill()
            self.log("hands: terminal helper: " + (bad.decode("utf-8", "replace")[-300:] if "bad" in locals() else "no answer"))
            raise Refused("the terminal did not take the text. Use run instead and tell the user the result") from None

    # ---- files and commands ----
    def find(self, text):
        """Files and folders whose name has these words, the best and newest first."""
        words = [x for x in re.findall(r"[\w.+#-]+", text.lower())]
        if not words:
            raise Refused("find needs a name")
        home, end, hits, d = Path.home(), time.time() + 6, [], self.cfg["closed_drives"]
        name = re.sub(r"\.exe$", "", text.strip().strip("\"'*"), flags=re.I)
        app = self.find_app(name) or self.find_app(programs.spaced(name))
        app = f"{app[0]} is installed as a program, start it with: open {app[0]}\n" if app and not limits.closed(app[0]) else ""
        skip = {"appdata", "node_modules", ".git", "__pycache__", "$recycle.bin", "windows", ".venv", "venv", "site-packages", "library"}
        spots = [home / "Desktop", home / "Documents", home / "Downloads", home / "Pictures", home / "Videos", home / "Music", home]
        seen = set()
        for spot in spots:
            for folder, dirs, files in os.walk(spot):
                if time.time() > end or self.stopped():
                    break
                if folder in seen:
                    dirs[:] = []
                    continue
                seen.add(folder)
                dirs[:] = [x for x in dirs if x.lower() not in skip and x[:1] != "." and not limits.closed(x, d)]
                for name in dirs + files:
                    fit = sum(x in name.lower() for x in words)
                    if fit and fit >= len(words) * 0.6 and not limits.closed(name, d):
                        p = os.path.join(folder, name)
                        try:
                            hits.append((fit, os.path.getmtime(p), p))
                        except OSError:
                            pass
        hits.sort(reverse=True)
        return app + "\n".join(p for *_, p in dict.fromkeys(hits[:15])) or "nothing found"

    def shell_out(self, cmd, seconds=60):
        script = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + cmd
        # The output goes to a file. With a pipe it would wait for programs that the command started, until they are closed.
        fd, name = tempfile.mkstemp(suffix=".txt")
        try:
            with os.fdopen(fd, "wb") as out:
                p = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.b64encode(script.encode("utf-16-le")).decode()],
                    stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, cwd=str(Path.home()))
            self.process = p
            try:
                p.wait(seconds)
            except subprocess.TimeoutExpired:
                self.kill()
                raise Refused(f"the command took longer than {seconds} seconds, so it was stopped") from None
            with open(name, "rb") as f:
                text = f.read(400000).decode("utf-8", "replace")
            self.failed = bool(re.search(r"FullyQualifiedErrorId|CategoryInfo|is not recognized as", text))       # the exit code says nothing
            return text
        finally:
            try:
                os.unlink(name)
            except OSError:
                pass                            # a program it started still holds the file

    def kill(self):
        p = self.process
        if p and p.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=NO_WINDOW)

    @staticmethod
    def unwrap(cmd):
        """The AI likes to write powershell -Command "..." although it already is in PowerShell. That breaks every $ in it."""
        for _ in range(3):
            m = re.match(r"""\s*(?:powershell|pwsh)(?:\.exe)?\s+(?:-(?:NoProfile|NonInteractive|NoLogo|(?:ExecutionPolicy|ep|WindowStyle|w)\s+\w+)\s+)*(?:-c(?:ommand)?\s+)?(["'])(.*)\1\s*$""",
                         cmd, re.I | re.S)
            if not m:
                break
            cmd = m[2].replace("\\$", "$").replace('\\"', '"').replace("`$", "$").replace('`"', '"')
        m = re.fullmatch(r"""\s*(["'])([A-Za-z]+-[A-Za-z]+\b.*)\1\s*""", cmd, re.S)     # the whole command in quotes would only print it
        return (m[2] if m and m[1] not in m[2] else cmd).strip()

    def just_open(self, cmd):
        """The program, if the command only starts one. Then open does it, which is faster and does not need a yes."""
        m = re.fullmatch(r"""(?:(?:start|start-process|saps|invoke-item|ii|explorer(?:\.exe)?)\s+(?:-filepath\s+)?)?["']?([^"'|;&<>$`]{2,200}?)["']?""", cmd.strip(), re.I)
        if not m or m[1].lstrip().startswith("-") or re.search(r"\s-\w", m[1]):
            return None
        name = re.sub(r"\.exe$", "", m[1].strip(), flags=re.I)
        name = {"taskmgr": "Task Manager", "calc": "Calculator", "mspaint": "Paint", "notepad": "Notepad", "control": "Control Panel", "cmd": None,
                "powershell": None, "pwsh": None, "wt": None}.get(name.lower(), name)
        starts = re.match(r"\s*(start|saps|invoke-item|ii\b|explorer)", cmd, re.I)
        return name if name and (starts or self.find_app(name)) and not re.match(r"[a-z]+-[a-z]+", name, re.I) else None

    def screenshot(self):
        """Saves a picture of the screen that is in use, like Windows does."""
        all_ = w.screens()
        s = all_[min(self.screen, len(all_) - 1)]
        if self.target:
            x, y, a, b = w.rect_of(self.target)
            s = next((q for q in all_ if q["left"] <= x + a / 2 < q["left"] + q["width"] and q["top"] <= y + b / 2 < q["top"] + q["height"]), s)
        folder = Path.home() / "Pictures" / "Screenshots"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / time.strftime("Screenshot %Y-%m-%d %H%M%S.png")
        ok, png = cv2.imencode(".png", w.grab((s["left"], s["top"], s["width"], s["height"])))
        path.write_bytes(png.tobytes())
        return f"saved as {path}"

    def check_command(self, cmd):
        """'' if it can just run, else the question for the user."""
        if limits.closed(cmd, self.cfg["closed_drives"]):
            raise Refused("that place is off limits")
        if limits.GUARD.search(cmd) or any(x.lower() in cmd.lower() for x in self.cfg.get("own", ())):
            raise Refused("changing the protection of this PC is not allowed")
        return "" if limits.harmless(cmd) else f"Should I run this command? {cmd[:600]}"

    def run(self, cmd):
        out = re.sub(r"\x1b\[[\d;]*m", "", self.shell_out(cmd))
        if out.lstrip().startswith("#< CLIXML"):
            out = " ".join(re.findall(r'<S S="Error">(.*?)</S>', out)).replace("_x000D__x000A_", "\n") or out
        return self.clean(out) or "done, it printed nothing"

    def clean(self, out):
        """Leaves out what is about places that are off limits."""
        d = self.cfg["closed_drives"]
        if any(x.lower() + "\\" in out.lower() or re.search(rf"(directory|path)\s*:.*{re.escape(x)}", out, re.I) for x in limits.EXTRA):
            return "the output was about a place that is off limits"
        out = "\n".join(x.rstrip() for x in out.splitlines() if x.strip() and not limits.closed(x, d))
        return out[:2500] + ("\n(and more)" if len(out) > 2500 else "")
