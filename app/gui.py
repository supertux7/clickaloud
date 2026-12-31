"""The window. Start this one."""
import base64, ctypes, getpass, os, re, subprocess, sys, threading, time, traceback

os.environ.pop("PYTHONHOME", None)              # only our own start needs it, not the programs that get opened from here

from PySide6.QtCore import QEvent, QLockFile, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QPainterPath, QPixmap, QShortcut, QTextCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QBoxLayout, QColorDialog, QComboBox, QFileDialog, QFrame, QLineEdit, QMenu, QPushButton, QScrollArea,
                               QSizePolicy, QStackedWidget, QSystemTrayIcon, QTextEdit, QWidget)

from pathlib import Path

import browser
import cursor
import engine
import keys
import main
import questions
import storage
import update
import metro
import parts as P
from parts import (Bar, Choice, IconButton, KeyBox, Logo, Swatch, Switch, Words, app_icon, button, clear, column, font, load_fonts, row, say,
                   tray_icon)

CALL = "Clickaloud-" + getpass.getuser()          # a second start uses this to wake up the first one
IDEAS = ["What can you do?", "Open YouTube and find lofi music", "How full is my drive?", "Open Notepad and write a poem about rain"]
TABS = ["General", "Browser", "Voice", "Memory", "Rules", "Keys", "AI"]
HOW_MUCH = ["Rarely", "When unsure", "Often"]


def clock(s):
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def clock_words(s):
    return f"{s / 3600:.1f} hours" if s > 5400 else f"{max(1, round(s / 60))} minutes" if s > 90 else "a minute"


def soft(w):
    """Repaint a widget's style after a property changed."""
    w.style().unpolish(w)
    w.style().polish(w)


class Picture(QWidget):
    """What the AI is looking at, with rounded corners."""

    def __init__(self):
        super().__init__()
        self.pm = None
        self.hide()

    def set(self, data):
        pm = QPixmap()
        if data and pm.loadFromData(base64.b64decode(data)):
            self.pm = pm
            self.fit()

    def fit(self):
        if self.pm:
            self.setFixedHeight(min(250, round(self.width() * self.pm.height() / self.pm.width())))
            self.update()

    def resizeEvent(self, e):
        self.fit()

    def paintEvent(self, e):
        if not self.pm:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), P.round_(10), P.round_(10))
        p.setClipPath(path)
        h = self.width() * self.pm.height() / self.pm.width()
        p.drawPixmap(QRectF(0, 0, self.width(), h), self.pm, QRectF(self.pm.rect()))


class Work(QFrame):
    """The card that shows one task while it runs, and shrinks to one line when it is done."""

    def __init__(self, cfg, save):
        super().__init__()
        self.setObjectName("card")
        self.cfg, self.save, self.steps, self.count, self.started, self.open = cfg, save, [], 0, time.time(), False
        v = column(self, (16, 14, 16, 12), 8)
        top = row(gap=10)
        self.logo = Logo(20)
        self.logo.set_mode("think")
        self.now = Words("One moment", 14, "Medium")
        self.time = Words("0:00", 12, color=P.DIM)
        self.time.setWordWrap(False)
        self.top = top
        top.addWidget(self.logo, 0, Qt.AlignTop)
        top.addWidget(self.now, 1)
        top.addWidget(self.time, 0, Qt.AlignTop)
        v.addLayout(top)
        self.progress = Words("", 13, color=P.DIM)
        self.progress.hide()
        v.addWidget(self.progress)
        self.picture = Picture()
        v.addWidget(self.picture)
        self.list = Words("", 12, color=P.DIM, select=True)
        self.list.hide()
        v.addWidget(self.list)
        self.bar = row(gap=14)
        self.more = button("Show steps", self.toggle, "link", 12)
        self.see = button("", self.toggle_picture, "link", 12)
        self.more.hide()
        self.see.hide()
        self.bar.addWidget(self.more)
        self.bar.addWidget(self.see)
        self.bar.addStretch(1)
        v.addLayout(self.bar)

    def step(self, text):
        number, _, rest = text.partition(". ")
        if number.isdigit():
            self.count = int(number)
        else:
            rest = text
        rest = rest[:1].upper() + rest[1:]
        self.now.setText(rest[:220])
        self.steps = (self.steps + [text])[-150:]
        self.more.show()
        self.label()
        if self.open:
            self.list.setText("\n".join(self.steps))

    def label(self):
        n = self.count or len(self.steps)
        self.more.setText(say("Hide steps" if self.open else f"Show {n} step" + "s" * (n != 1) if self.logo.mode == "think" else "Show steps"))

    def set_progress(self, text):
        self.progress.setText(text)
        self.progress.setVisible(bool(text))

    def photo(self, data):
        self.picture.set(data)
        self.see.show()
        self.draw_picture()

    def draw_picture(self):
        on = self.cfg["show_picture"]
        self.picture.setVisible(on and self.logo.mode == "think" and self.picture.pm is not None)
        self.see.setText(say("Hide what it sees" if on else "Show what it sees"))

    def toggle_picture(self):
        self.save(show_picture=not self.cfg["show_picture"])
        self.draw_picture()

    def toggle(self):
        self.open = not self.open
        self.list.setText("\n".join(self.steps))
        self.list.setVisible(self.open)
        self.label()

    def tick(self):
        self.time.setText(clock(time.time() - self.started))

    def finish(self, word="Done"):
        """Shrinks to one line: Done in 4 steps, show, 0:12."""
        self.tick()
        self.logo.set_mode("rest")
        self.logo.color = P.DONE
        self.logo.update()
        self.picture.hide()
        self.see.hide()
        self.progress.hide()
        n = self.count or len(self.steps) or 1
        self.now.setText(f"{word} {'in' if word == 'Done' else 'after'} {n} step" + "s" * (n != 1))
        self.now.setFont(font(13, "Medium"))
        self.layout().setContentsMargins(16, 7, 16, 7)
        self.label()
        self.top.setAlignment(self.logo, Qt.AlignVCenter)
        self.top.setAlignment(self.time, Qt.AlignVCenter)
        self.bar.removeWidget(self.more)
        self.top.insertWidget(2, self.more, 0, Qt.AlignVCenter)
        self.now.setStyleSheet(f"color: {P.DIM}; background: transparent;")


class Composer(QFrame):
    """The box you type in."""
    sent = Signal(str)

    class Box(QTextEdit):
        enter, focus = Signal(), Signal(bool)
        last, at = [], None                     # what was sent before, the up key brings it back

        def recall(self, way):
            at = len(self.last) if self.at is None else self.at
            at = max(0, at + way)
            self.at = at if at < len(self.last) else None
            self.setPlainText(self.last[self.at] if self.at is not None else "")
            self.moveCursor(QTextCursor.End)

        def keyPressEvent(self, e):
            if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers() & Qt.ShiftModifier:
                self.enter.emit()
            elif e.key() == Qt.Key_Up and self.last and self.toPlainText() in ("", self.last[self.at] if self.at is not None else ""):
                self.recall(-1)
            elif e.key() == Qt.Key_Down and self.at is not None and self.toPlainText() == self.last[self.at]:
                self.recall(1)
            else:
                super().keyPressEvent(e)

        def focusInEvent(self, e):
            super().focusInEvent(e)
            self.focus.emit(True)

        def focusOutEvent(self, e):
            super().focusOutEvent(e)
            self.focus.emit(False)

    def __init__(self, mic, stop):
        super().__init__()
        self.setObjectName("composer")
        self.stop, self.busy = stop, False
        h = row(self, (6, 5, 6, 5), 4)
        self.mic = IconButton("mic", "Set up microphone", mic)
        self.box = Composer.Box()
        self.box.setFont(font(15))
        self.box.setAcceptRichText(False)
        self.box.setPlaceholderText("Tell it what to do")
        self.box.document().setDocumentMargin(2)
        self.box.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.box.setAccessibleName("Message")
        self.go = IconButton("send", "Send", self.press, color=P.INK, back=P.ACCENT)
        h.addWidget(self.mic, 0, Qt.AlignBottom)
        h.addWidget(self.box, 1, Qt.AlignVCenter)
        h.addWidget(self.go, 0, Qt.AlignBottom)
        self.box.textChanged.connect(self.changed)
        self.box.enter.connect(self.send)
        self.box.focus.connect(lambda on: (self.setProperty("focus", on), soft(self)))
        self.changed()

    def changed(self):
        lines = min(130, max(24, round(self.box.document().size().height())))
        self.box.setFixedHeight(lines)
        self.box.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if lines == 130 else Qt.ScrollBarAlwaysOff)
        self.draw()

    def resizeEvent(self, e):
        QTimer.singleShot(0, self.changed)

    def draw(self):
        typed = bool(self.box.toPlainText().strip())
        if self.busy and not typed:
            self.go.set("stop", "Stop", *((P.INK, P.ACCENT) if P.METRO else ("#FFFFFF", "#C8414B")))
        else:
            self.go.set("send", "Send", P.INK if typed else P.DIM, P.ACCENT if typed else P.RAISED)

    def set_busy(self, busy):
        self.busy = busy
        self.hold("")
        self.draw()

    def hold(self, text):
        """What is written in the empty box."""
        self.box.setPlaceholderText(text or ("Add something, like \"skip question 5\"" if self.busy else "Tell it what to do"))

    def press(self):
        if self.busy and not self.box.toPlainText().strip():
            self.stop()
        else:
            self.send()

    def send(self):
        text = self.box.toPlainText().strip()
        if text:
            Composer.Box.last = [x for x in self.box.last if x != text][-49:] + [text]
            self.box.at = None
            self.box.clear()
            self.sent.emit(text)


class Chat(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        inside = QWidget()
        self.v = column(inside, (0, 10, 12, 14) if P.METRO else (18, 10, 14, 14), 12)
        self.v.addStretch(1)
        self.setWidget(inside)
        self.bubbles, self.stick, self.link = [], True, None
        bar = self.verticalScrollBar()
        bar.rangeChanged.connect(lambda lo, hi: bar.setValue(hi) if self.stick else None)
        bar.valueChanged.connect(lambda v: setattr(self, "stick", v >= bar.maximum() - 60))

    def add(self, w, side=None):
        self.v.addWidget(w, 0, side) if side else self.v.addWidget(w)
        while self.v.count() > 260:             # long days must not fill the memory
            old = self.v.takeAt(1).widget()
            if old:
                self.bubbles = [b for b in self.bubbles if b[0].parent() is not old]
                old.deleteLater()

    def mine(self, text):
        f = QFrame()
        f.setObjectName("mine")
        t = Words(text, 15, select=True)
        column(f, (14, 9, 14, 10)).addWidget(t)
        self.bubbles.append((t, 0.82))
        t.fit(self.most(0.82))
        self.stick = True
        self.add(f, Qt.AlignRight)

    def theirs(self, text, color=""):
        w = Words(P.loose(text), 15 if not P.METRO or not color else 13, color=color, select=True).rich()
        if P.METRO and not color:               # its answers have a line in the accent color
            w.setStyleSheet(f"color: {P.TEXT}; background: transparent; border: 0 solid {P.ACCENT}; border-left-width: 3px; padding: 4px 0 4px 14px;")
        self.add(w)

    def problem(self, text, details):
        """What went wrong in plain words. The technical part only shows up when somebody wants it."""
        f = QFrame()
        v = column(f, gap=0)
        v.addWidget(Words(P.loose(text), 15 if not P.METRO else 13, color=P.BAD, select=True))
        if details:
            more = Words(P.loose(details), 11, color=P.DIM, select=True)
            more.hide()
            h = row(gap=14)

            def show():
                more.setVisible(more.isHidden())
                b.setText(say("Details" if more.isHidden() else "Hide details"))

            def copy():
                QApplication.clipboard().setText(f"{text}\n{details}\nClickaloud {main.VERSION}")
                c.setText(say("Copied"))
            b, c = button("Details", show, "link", 12), button("Copy", copy, "link", 12)
            h.addWidget(b)
            h.addWidget(c)
            h.addStretch(1)
            v.addLayout(h)
            v.addWidget(more)
        self.add(f)

    def offer(self, text, press):
        """A small link below the last message, like Undo. Only the newest one stays."""
        self.no_offer()
        self.link = button(text, press, "link", 12)
        self.add(self.link, Qt.AlignLeft)

    def no_offer(self):
        if self.link:
            try:
                self.link.hide()
                self.link.deleteLater()
            except RuntimeError:
                pass
            self.link = None

    def most(self, part):
        return max(120, int((self.viewport().width() - 40) * part) - 28)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for t, part in self.bubbles:
            t.fit(self.most(part))


class Window(QWidget):
    came = Signal(str, object)

    def __init__(self, cfg, place):
        super().__init__()
        self.cfg, self.place = cfg, place
        self.said, self.tiles, self.restyle, self.body = [], None, False, None       # said: the chat, to draw it again in the other design
        self.app = self.speech = self.ears = self.stream = self.sd = self.voice = self.work = self.asking = None
        self.muted = self.busy = self.ready = self.talking = False
        self.pace, self.name, self.trouble = "", "brave", ""
        self.open_ears, self.offered, self.update_note = False, "", None
        self.picked, self.start_get, self.getting = threading.Event(), threading.Event(), None
        self.engine = cfg["engine"] = engine.Engine(cfg)
        self.setObjectName("root")
        self.setWindowTitle("Clickaloud")
        self.setMinimumSize(390, 640 if P.METRO else 520)
        self.moving, self.move_text, self.taken, self.look, self.changing, self.fresh, self.ticked = False, None, set(), None, "", False, 0.0
        self.tray, self.undone, self.restart = None, None, False
        self.build()
        self.make_tray()
        self.draw_state()
        self.came.connect(self.handle)
        self.keys = keys.Keys(lambda name: self.show_it("key", name))
        self.set_keys()
        for combo, press in (("Esc", self.escape), ("Ctrl+N", self.new_chat), ("Ctrl+,", self.open_settings)):
            QShortcut(QKeySequence(combo), self, press)
        self.timer = QTimer(self, interval=60, timeout=self.tick)
        self.timer.start()
        threading.Thread(target=self.prepare, daemon=True).start()

    # ---- layout ----
    def build(self):
        """Makes everything in the window. Also used again when the design changes."""
        if self.body:
            self.body.hide()
            self.body.deleteLater()
        else:
            column(self, gap=0)
        self.body = QWidget(objectName="root")
        self.layout().addWidget(self.body)
        self.pages = QStackedWidget()
        self.build_metro() if P.METRO else self.build_soft()
        self.build_pages()
        self.draw_sound()

    def build_metro(self):
        """The flat design: a big thin name on top, tiles, and the chat next to them or below."""
        v = column(self.body, (30, 12, 30, 20), 10)
        top = row(gap=0)
        self.title = Words("clickaloud", 52)
        self.title.setWordWrap(False)
        self.status = Words("starting", 17, color=P.SOFT_ACCENT)
        self.status.setWordWrap(False)
        self.status.setContentsMargins(0, 0, 0, 13)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.title)
        top.addSpacing(18)
        top.addWidget(self.status, 1, Qt.AlignBottom)
        self.yolo = button("yolo", self.end_yolo, "yolo", 12)
        self.yolo.setToolTip("YOLO mode is on: it never asks. Click to turn it off")
        top.addWidget(self.yolo, 0, Qt.AlignVCenter)
        top.addSpacing(8)
        hide = button("hide", self.hide_it, "", 13)
        hide.setToolTip("It keeps running next to the clock")
        top.addWidget(hide, 0, Qt.AlignVCenter)
        v.addLayout(top)
        self.tiles = metro.Tiles(self)
        self.logo = self.tiles.core
        self.sound = self.gear = None
        self.split = QBoxLayout(QBoxLayout.LeftToRight)
        self.split.addWidget(self.tiles, 0, Qt.AlignTop)
        self.split.addWidget(self.pages, 1)
        v.addLayout(self.split, 1)
        self.fit_tiles()

    def fit_tiles(self):
        """Next to the chat if there is room, else above it."""
        big, side = self.width() >= metro.WIDE, 30 if self.width() >= metro.WIDE else 16
        self.body.layout().setContentsMargins(side, 12 if big else 6, side, 20 if big else 12)
        self.split.setDirection(QBoxLayout.LeftToRight if big else QBoxLayout.TopToBottom)
        self.split.setSpacing(30 if big else 4)
        self.title.setFont(font(52 if big else 34))
        self.title.setMinimumWidth(self.title.sizeHint().width())
        self.status.setFont(font(17 if big else 13))
        self.status.setContentsMargins(0, 0, 0, 13 if big else 8)
        self.tiles.arrange(big, self.width() - 2 * side)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.tiles:
            self.fit_tiles()

    def build_soft(self):
        self.tiles = None
        v = column(self.body, gap=0)
        head = row(margins=(18, 14, 12, 8), gap=11)
        self.logo = Logo(30)
        names = column(gap=0)
        title = row(gap=6)
        title.addWidget(Words("Clickaloud", 15, "Semi"))
        if "beta" in main.VERSION:
            title.addWidget(Words("beta", 11, color=P.DIM), 0, Qt.AlignBottom)
        title.addStretch()
        names.addLayout(title)
        self.status = Words("Starting", 12, color=P.DIM)
        names.addWidget(self.status)
        self.sound = IconButton("sound", "", self.toggle_sound)
        self.gear = IconButton("settings", "Settings", self.open_settings)
        head.addWidget(self.logo)
        head.addLayout(names, 1)
        self.yolo = button("YOLO", self.end_yolo, "yolo", 11)
        self.yolo.setToolTip("YOLO mode is on: it never asks. Click to turn it off")
        head.addWidget(self.yolo)
        head.addWidget(IconButton("new", "New chat. It forgets what you talked about, but keeps what it learned", self.new_chat))
        head.addWidget(self.sound)
        head.addWidget(self.gear)
        head.addWidget(IconButton("hide", "Hide. It keeps running next to the clock", self.hide_it))
        v.addLayout(head)
        v.addWidget(self.pages, 1)

    def build_pages(self):
        # chat
        talk = QWidget(objectName="page")
        c = column(talk, gap=0)
        self.chat = Chat()
        self.empty = QWidget(objectName="page")
        e = column(self.empty, (30, 0, 30, 0), 10)
        e.addStretch(5)
        self.big = Logo(92)
        self.big.setVisible(not P.METRO)        # there the big tile does that
        e.addWidget(self.big, 0, Qt.AlignHCenter)
        e.addSpacing(12)
        title = Words(say("What should I do?"), 30 if P.METRO else 25, "Bold")
        title.setAlignment(Qt.AlignHCenter)
        e.addWidget(title)
        self.hint = Words("", 14, color=P.DIM)
        self.hint.setAlignment(Qt.AlignHCenter)
        e.addWidget(self.hint)
        e.addSpacing(16)
        for idea in IDEAS:
            e.addWidget(button(idea, lambda i=idea: self.send(i), "chip", 13), 0, Qt.AlignHCenter)
        e.addStretch(6)
        self.middle = QStackedWidget()
        self.middle.addWidget(self.empty)
        self.middle.addWidget(self.chat)
        c.addWidget(self.middle, 1)
        low = column(margins=(0, 8, 0, 0) if P.METRO else (14, 4, 14, 10), gap=7)
        self.composer = Composer(lambda: self.toggle_mute(), self.stop)
        self.composer.sent.connect(self.send)
        self.composer.mic.setVisible(not P.METRO)
        low.addWidget(self.composer)
        foot = row(margins=(0, 0, 0, 0) if P.METRO else (10, 0, 10, 0))
        self.model = Words(f"{self.engine.title}, on this PC", 11, color=P.DIM)
        self.speed = Words("", 11, color=P.DIM)
        self.speed.setAlignment(Qt.AlignRight)
        foot.addWidget(self.model, 1)
        foot.addWidget(self.speed, 1)
        low.addLayout(foot)
        c.addLayout(low)
        self.pages.addWidget(talk)
        # first start
        self.welcome = QWidget(objectName="page")
        self.w = column(self.welcome, (0, 4, 0, 8) if P.METRO else (26, 4, 26, 24), 12)
        self.pages.addWidget(self.welcome)
        # settings
        self.settings = QScrollArea(widgetResizable=True)
        self.settings.setFrameShape(QFrame.NoFrame)
        self.settings.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pages.addWidget(self.settings)

    def set_look(self):
        """Draws everything again after the design or the accent color changed. The chat stays."""
        if self.busy or self.asking or self.changing or self.moving:
            self.restyle = True                 # as soon as that is over
            return
        self.restyle = False
        use_look(self.cfg)
        open_, chat, hint = self.pages.currentWidget() is self.settings, self.middle.currentWidget() is self.chat, self.hint.text()
        where = self.settings.verticalScrollBar().value()
        self.work = None
        self.build()
        self.hint.setText(hint)
        for kind, text in self.said:
            self.draw_said(kind, text)
        self.middle.setCurrentWidget(self.chat if chat else self.empty)
        self.setMinimumSize(390, 640 if P.METRO else 520)
        self.look = None
        self.setWindowIcon(app_icon())
        self.tray.setIcon(tray_icon())
        self.color_frame()
        if open_:
            self.open_settings()
            QTimer.singleShot(30, lambda: self.settings.verticalScrollBar().setValue(where))
        self.draw_state()

    def change_look(self, on):
        """The switch in the settings. Each design remembers its own window size."""
        self.keep_place()
        self.save(metro=on)
        self.set_look()
        self.put_place()

    def change_accent(self, color):
        self.save(accent={**self.cfg["accent"], "metro" if self.cfg["metro"] else "soft": color})
        self.set_look()

    def other_color(self):
        now = QColorDialog.getColor(QColor(P.ACCENT), self, "Accent color")
        if now.isValid():
            self.change_accent(now.name())

    def color_frame(self):
        """A dark title bar in the color of the design. Windows 10 only knows dark."""
        if os.name == "nt":
            c, hwnd = QColor(P.BG), ctypes.c_void_p(int(self.winId()))
            for what, value in ((20, 1), (35, c.red() | c.green() << 8 | c.blue() << 16)):
                v = ctypes.c_int(value)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, what, ctypes.byref(v), 4)

    # ---- where the window is ----
    def keep_place(self):
        if not self.isMinimized() and not self.isMaximized():
            g = self.geometry()
            self.save(places={**self.cfg["places"], "metro" if P.METRO else "soft": [g.x(), g.y(), g.width(), g.height()]})

    def put_place(self):
        """Where it was last time, if that screen is still there."""
        old = self.cfg["places"].get("metro" if self.cfg["metro"] else "soft")
        if old:
            r = QRect(*old)
            if any(s.availableGeometry().intersected(r).width() > 150 and s.availableGeometry().contains(r.x() + r.width() // 2, r.y() + 10) for s in QGuiApplication.screens()):
                self.setGeometry(r)
                return
        room, bar = QGuiApplication.primaryScreen().availableGeometry(), 32
        wide, high = (min(1060, room.width() - 40), min(700, room.height() - bar - 8)) if self.cfg["metro"] else (460, room.height() - bar - 8)
        self.setGeometry(room.right() - wide - (12 if self.cfg["metro"] else 0), room.bottom() - high - 8, wide, high)

    # ---- hiding ----
    def make_tray(self):
        self.tray = QSystemTrayIcon(tray_icon(), self)
        self.menu = QMenu()
        self.menu.addAction("Open", self.bring_back)
        self.menu_mute = self.menu.addAction("Mute microphone", lambda: self.toggle_mute(True))
        self.menu_stop = self.menu.addAction("Stop the task", self.stop)
        self.menu.addSeparator()
        self.menu.addAction("Quit", self.close)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda why: why == QSystemTrayIcon.Trigger and self.bring_back())
        self.tray.messageClicked.connect(self.bring_back)
        self.tray.show()
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        self.server.newConnection.connect(lambda: (self.server.nextPendingConnection().close(), self.bring_back()))
        QLocalServer.removeServer(CALL)
        self.server.listen(CALL)

    def hide_it(self):
        if not self.tray.isSystemTrayAvailable():
            self.showMinimized()
            return
        self.hide()
        if not self.cfg.get("told_tray"):
            self.save(told_tray=True)
            self.tray.showMessage("Clickaloud is still running", "Click its icon next to the clock to open it. "
                                  "Windows may keep it behind the small arrow there.", tray_icon(), 6000)

    def pin(self):
        """Always on top of other windows, or not."""
        if os.name == "nt":
            place = ctypes.c_void_p(-1 if self.cfg["on_top"] else -2)
            ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(int(self.winId())), place, 0, 0, 0, 0, 0x13)      # not moved, not resized, not activated

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.pin)

    def bring_back(self):
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange and self.isMinimized() and self.isVisible() and self.tray.isSystemTrayAvailable():
            QTimer.singleShot(0, self.hide_it)

    def tell(self, title, text):
        """A Windows message, only while the window is hidden."""
        if not self.isVisible():
            self.tray.showMessage(title, text if len(text) < 200 else text[:197] + "...", tray_icon(), 8000)

    # ---- shortcuts ----
    def set_keys(self):
        self.taken = self.keys.set({**keys.DEFAULT, **self.cfg["keys"]})

    def key(self, name):
        if name == "mute":
            self.toggle_mute(True)
        elif name == "stop":
            self.stop()
        elif self.isVisible() and self.isActiveWindow():
            self.hide_it()
        else:
            self.bring_back()

    # ---- events from the other threads come in here ----
    def new_chat(self):
        """An empty chat, and the AI starts from zero too. Stops a running task first."""
        if self.busy:
            self.fresh = True
            self.stop()
            return
        self.fresh, self.work, self.said, old = False, None, [], self.chat
        self.chat = Chat()
        self.middle.addWidget(self.chat)
        self.middle.setCurrentWidget(self.empty)
        self.middle.removeWidget(old)
        old.deleteLater()
        self.speed.setText("")
        if self.app:
            self.app.forget()
        if self.pages.currentWidget() is self.settings:
            self.close_settings()

    def show_it(self, kind, text=""):
        self.came.emit(kind, text)

    def handle(self, kind, text):
        if kind in ("you", "ai", "error", "aside", "note") or kind == "step" and not self.busy:
            self.said = (self.said + [(kind, str(text))])[-120:]
        if kind == "you":
            self.chat.no_offer()
            self.middle.setCurrentWidget(self.chat)
            self.chat.mine(text)
            self.lift()
        elif kind == "ai":
            if text == "Stopped." and self.work and self.work.steps:
                self.end_work("Stopped")        # the card already says it
            else:
                self.end_work()
                self.middle.setCurrentWidget(self.chat)
                self.chat.theirs(text)
                self.tell("Clickaloud", text)
        elif kind == "error":
            details = getattr(text, "details", "")
            log(f"{text} {details}".strip())
            self.end_work()
            self.middle.setCurrentWidget(self.chat)
            self.chat.problem(str(text), details)
            self.tell("Clickaloud has a problem", str(text))
        elif kind == "aside":                   # said between tasks
            self.middle.setCurrentWidget(self.chat)
            self.chat.theirs(text, P.DIM)
            self.lift()
        elif kind == "note":
            self.end_work()
            self.middle.setCurrentWidget(self.chat)
            self.chat.theirs(text, P.DIM)
        elif kind == "step":
            if self.busy:
                self.need_work().step(text)
            else:
                self.chat.theirs(text, P.DIM)
        elif kind == "progress" and self.work:
            self.work.set_progress(text)
        elif kind == "photo" and text and self.busy:
            self.need_work().photo(text)
        elif kind == "speed":
            self.speed.setText(text)
        elif kind in ("question", "confirm", "confirm all"):
            self.ask(kind, text)
            self.tell("Clickaloud has a question", text)
        elif kind == "taught":
            self.taught(*text)
        elif kind == "dropped":
            self.dropped(*text)
        elif kind == "log":
            log(text)
        elif kind == "key":
            self.key(text)
        elif kind == "moving":
            self.show_move(text)
        elif kind == "answered":
            if self.asking:
                self.answered(self.asking)
                self.asking = None
                self.composer.hold("")
                self.lift()
        elif kind == "busy":
            self.busy = True
            self.speed.setText("")
            self.need_work()
            self.composer.set_busy(True)
        elif kind == "idle":
            if self.engine.speed and self.work:
                log(f"task: {self.work.count} looks, {self.speed.text()}, {self.engine.version}, way {self.engine.way}, "
                    f"layers on card {self.engine.on_card()}, last answer {self.engine.speed}")
            self.busy = False
            self.end_work()
            self.composer.set_busy(False)
            self.offer_undo()
            if self.fresh:
                QTimer.singleShot(0, self.new_chat)
            if self.restyle:
                QTimer.singleShot(0, self.set_look)
        elif kind == "new chat":
            self.new_chat()
        elif kind == "talking":
            self.talking = bool(text)
        elif kind == "open ears":
            self.open_ears = bool(text)
        elif kind == "update":
            self.offer_update(text)
        elif kind == "update note":
            try:
                if self.update_note and self.pages.currentWidget() is self.settings:
                    self.update_note.setText(text)
            except RuntimeError:                # the settings were closed and opened again
                pass
        elif kind == "engine":
            self.trouble = text
        elif kind == "get":
            self.page_get()
        elif kind == "get failed":
            self.page_get(text)
        elif kind == "model here":
            self.take_model(text)
        elif kind == "model failed":
            self.changing, self.getting = "", None
            self.open_settings()
            self.model_note.setText(text)
            self.model_note.show()
        elif kind == "got":
            self.show_get(text)
        elif kind == "pick":
            self.page_pick()
        elif kind == "setup":
            self.page_let_in(text)
        elif kind == "setup done":
            if self.pages.currentWidget() is self.welcome:
                self.page_mic() if self.speech is not None and not self.cfg["mic"] else self.pages.setCurrentIndex(0)
            if text and not self.busy:
                self.hint.setText(text)
        elif kind == "mic":
            self.mic_done(text)
        elif kind == "ready":
            self.ready = True
            self.composer.box.setFocus()
        self.draw_state()

    def draw_said(self, kind, text):
        self.chat.mine(text) if kind == "you" else self.chat.theirs(text, {"ai": "", "error": P.BAD}.get(kind, P.DIM))

    def need_work(self):
        if not self.work:
            self.work = Work(self.cfg, self.save)
            self.chat.add(self.work)
        return self.work

    def lift(self):
        """Keep the running task at the bottom, below new messages."""
        if self.work:
            self.chat.v.removeWidget(self.work)
            self.chat.v.addWidget(self.work)

    def end_work(self, word="Done"):
        if self.work:
            if self.work.steps:
                self.work.finish(word)
            else:
                self.work.hide()
                self.work.deleteLater()
            self.work = None

    def offer_undo(self):
        """A link to take the last thing back, if that is possible."""
        hands = self.app and self.app.hands
        last = hands.history[-1] if hands and hands.history else None
        if last and last is not self.undone and self.middle.currentWidget() is self.chat:
            self.chat.offer("Undo", lambda: (self.chat.no_offer(), self.send("undo that")))
        self.undone = last

    def escape(self):
        """Esc: stops the task, or goes back from the settings."""
        if self.busy:
            self.stop()
        elif self.pages.currentWidget() is self.settings:
            self.close_settings()

    # ---- new versions ----
    def look_for_updates(self, by_hand=False):
        """On its own thread. Looks a minute after the start and twice a day, and downloads what is new. It is only put in when the user says so."""
        def work():
            if not by_hand:
                time.sleep(60)
            while not engine.QUIT.is_set():
                if self.cfg["updates"] or by_hand:
                    try:
                        new = update.newest(main.VERSION)
                        if new and (by_hand or new["version"] != self.offered):
                            self.show_it("update note", f"Getting version {new['version']}...")
                            new["path"] = str(update.get(new, main.HERE / "update"))
                            self.offered = new["version"]
                            self.show_it("update", new)
                            self.show_it("update note", f"Version {new['version']} is ready, look in the chat.")
                        elif not new:
                            self.show_it("update note", "You have the newest version.")
                    except (OSError, ValueError, KeyError, engine.Problem) as e:
                        log(f"updates: {e!r}"[:300])
                        self.show_it("update note", "GitHub could not be reached. Try again later.")
                if by_hand:
                    return
                for _ in range(12 * 360):
                    if engine.QUIT.is_set():
                        return
                    time.sleep(10)
        threading.Thread(target=work, daemon=True).start()

    def offer_update(self, new):
        f = QFrame()
        f.setObjectName("ask")
        v = column(f, (16, 14, 16, 14), 11)
        v.addWidget(Words(f"Version {new['version']} is ready.", 15, "Medium", P.TEXT if P.METRO else "#FFE9A0"))
        note = Words("I close for about a minute and come back by myself. Your settings and the AI files stay.", 13, color=P.DIM if P.METRO else "#C9BD8D")
        v.addWidget(note)
        h = row()

        def go():
            if self.busy:
                note.setText("I'm still working on something. Press it again when that is done.")
                return
            try:
                update.install(new["path"])
            except OSError as e:
                note.setText(f"Setup did not start: {e}"[:200])
                return
            note.setText("Updating...")
            QTimer.singleShot(600, self.close)
        h.addWidget(button("Update now", go, "main"))
        h.addWidget(button("Later", lambda: (f.hide(), f.deleteLater()), ""))
        h.addStretch(1)
        v.addLayout(h)
        self.middle.setCurrentWidget(self.chat)
        self.chat.add(f)
        self.lift()
        self.tell("Clickaloud", f"Version {new['version']} is ready.")

    def ask(self, kind, text):
        f = QFrame()
        f.setObjectName("ask")
        v = column(f, (16, 14, 16, 14), 11)
        v.addWidget(Words(text, 15, "Medium", P.TEXT if P.METRO else "#FFE9A0", select=True))
        options = getattr(text, "options", ())
        if kind == "question" and options:
            low = column(gap=6)
            line, room = None, 0
            for x in options:                   # short ones next to each other, long ones below
                b = button(x, lambda x=x: self.app.heard(x, typed=True), "pick" if x != questions.YOU_PICK else "", 13)
                b.setText(x)                    # names keep their capital letters
                need = b.sizeHint().width() + 6
                if line is None or need > room:
                    line, room = row(gap=6), max(220, min(self.chat.viewport().width() - 70, 620))
                    low.addLayout(line)
                    line.addStretch(1)
                line.insertWidget(line.count() - 1, b)
                room -= need
            v.addLayout(low)
            v.addWidget(Words("Or type something else, or just say it.", 12, color=P.DIM if P.METRO else "#C9BD8D"))
        elif kind == "question":
            v.addWidget(Words("Type your answer, or just say it.", 13, color=P.DIM if P.METRO else "#C9BD8D"))
        else:
            h = row()
            answers = [("Yes", "yes", "main")] + [("Always for this task", "yes always", "")] * (kind == "confirm all") + \
                [("No", "no", "")]
            for label, answer, look in answers:
                h.addWidget(button(label, lambda a=answer: self.app.heard(a, typed=True), look))
            h.addStretch(1)
            v.addLayout(h)
        self.asking = f
        self.composer.hold("Type your answer" if kind == "question" else "")
        self.composer.box.setFocus()
        self.middle.setCurrentWidget(self.chat)
        self.pages.setCurrentIndex(0)
        self.chat.stick = True
        self.chat.add(f)
        QApplication.alert(self)

    @staticmethod
    def answered(f):
        """An answered question is only a quiet line from then on."""
        words, *rest = f.findChildren(Words)
        for x in rest + f.findChildren(QPushButton):
            x.hide()
        f.setObjectName("asked")
        f.layout().setContentsMargins(0, 0, 0, 0)
        words.setFont(font(13 if P.METRO else 14))
        words.setStyleSheet(f"color: {P.DIM}; background: transparent;")
        soft(f)

    def tick(self):
        level = self.ears.level if self.ears and self.stream and not self.muted else 0
        for logo in (self.logo, self.big):
            logo.hear(level)
        if self.work:
            self.work.tick()
        if self.tiles and self.isVisible() and time.time() - self.ticked > 1:      # the clock, and how much it learned
            self.ticked = time.time()
            self.tiles.refresh("", getattr(self, "mode", "rest"))
        if self.ears and self.ears.failed:
            self.show_it("error", main.Trouble("I can't hear you any more. Is the microphone still plugged in? Turn it off and on again here.", self.ears.failed))
            self.ears.failed = None

    def draw_state(self):
        hears = self.stream and not self.muted
        if self.trouble:
            text, mode = self.trouble, "think" if self.trouble.startswith(("Waking", "Finding")) else "rest"
        elif self.pages.currentWidget() is self.welcome:
            text, mode = "Setting up", "rest"
        elif self.asking:
            text, mode = "Waiting for you", "listen"
        elif self.talking:
            text, mode = "Talking", "talk"
        elif self.busy:
            text, mode = "Working", "think"
        elif not self.ready:
            text, mode = "Getting ready", "think"
        elif hears:
            text, mode = "Listening, just talk" if self.open_ears else f"Listening for \"{self.cfg['wake']}\"", "listen"
        else:
            text, mode = "Microphone is off" if self.stream else "Ready", "rest"
        self.status.setText(say(text))
        self.yolo.setVisible(self.cfg["yolo"])
        self.logo.set_mode(mode)
        self.big.set_mode(mode)
        self.mode = mode
        if self.tiles:
            self.tiles.refresh(text, mode)
        if self.ready:
            self.hint.setText(f"Say \"{self.cfg['wake']}\" and then what you want, or type it." if hears else
                              "Type it below." if self.stream else "Type it below, or press the microphone to talk.")
        if not self.stream:
            self.composer.mic.set("mic", "Set up microphone")
        else:
            self.composer.mic.set("mic_off" if self.muted else "mic", "Turn microphone on" if self.muted else "Mute",
                                  P.RED if self.muted else P.ACCENT)

        look = P.RED if self.stream and self.muted else "#FFFFFF" if self.asking else None
        if look != self.look:
            self.look = look
            self.tray.setIcon(tray_icon(look))
        self.tray.setToolTip(f"Clickaloud: {text}"[:120])
        self.menu_mute.setText("Turn microphone on" if self.muted else "Mute microphone")
        self.menu_mute.setEnabled(bool(self.stream))
        self.menu_stop.setEnabled(self.busy)

    # ---- things you press ----
    def save(self, **new):
        main.save(self.cfg, **new)

    def send(self, text):
        if not self.app:
            self.hint.setText("Still getting ready, one moment.")
            return
        self.app.heard(text, typed=True)

    def stop(self):
        if self.app and self.busy:
            self.app.halt()

    def toggle_mute(self, sound=False):
        """sound: play a short tone, for when the window may be hidden."""
        if not self.stream:
            self.bring_back()
            self.page_mic()
            return
        self.muted = not self.muted
        try:                                    # really turns the microphone off, not just ignores it
            self.stream.stop() if self.muted else self.stream.start()
        except Exception as e:
            self.show_it("error", main.Trouble("The microphone does not answer. Is it plugged in, and not used by another program?", e))
        if sound and not self.talking and self.cfg["speak"]:
            try:
                self.sd.play(self.voice.tone(not self.muted), 24000)
            except Exception as e:
                log(f"tone: {e!r}")
        self.draw_state()

    def toggle_sound(self):
        self.save(speak=not self.cfg["speak"])
        if not self.cfg["speak"] and self.sd:
            self.sd.stop()
        self.draw_sound()

    def draw_sound(self):
        on = self.cfg["speak"]
        if self.tiles:
            self.draw_state() if self.tray else None
            return
        self.sound.set("sound" if on else "sound_off", "Talks out loud. Press to silence it" if on else "Silent. Press to let it talk")

    # ---- first start ----
    def page(self, title, text=""):
        clear(self.w)
        self.w.addStretch(2)
        logo = Logo(48 if P.METRO else 60)
        self.w.addWidget(logo)
        self.w.addSpacing(6)
        self.w.addWidget(Words(say(title), 25, "Bold"))
        if text:
            self.w.addWidget(Words(text, 14, color=P.DIM))
        self.w.addSpacing(6)
        self.pages.setCurrentWidget(self.welcome)
        return logo

    # ---- the first start: getting the AI ----
    def page_get(self, problem=""):
        """Everything it needs is downloaded here, with a bar, and goes on where it was if it gets interrupted."""
        here = storage.folder(self.cfg)
        room = storage.free(here)
        now = engine.picked(self.cfg)
        gb = engine.MODELS[now]["gb"] + 1
        if self.cfg.pop("go", False) and not problem and room > gb + 2:      # it was all chosen in Setup already
            self.begin_get()
            return
        logo = self.page("One big download, then it's yours", "The AI runs on this PC, so it has to be here. No account and no monthly fee.")
        logo.set_mode("rest")
        for name, m in engine.MODELS.items():
            c = Choice(m["title"] + (", recommended" if name == "qwen4" else ""), f"{m['about']} {m['gb']} GB download.", name == now)
            c.pressed.connect(lambda n=name: (self.save(want=n, model=""), self.page_get()))
            self.w.addWidget(c)
        f = QFrame(objectName="card")
        v = column(f, (18, 15, 18, 16), 9)
        self.w.addWidget(f)
        self.where = Words(f"Goes in {here}\n{room:.0f} GB free there" + ("" if room >= gb else ". That is not enough, pick another place."),
                           13, color=P.DIM)
        v.addWidget(Words("Where to keep it", 14, "Medium"))
        v.addWidget(self.where)
        v.addWidget(button("Pick another folder", self.pick_first, "", 13), 0, Qt.AlignLeft)
        self.w.addWidget(Words("Use an SSD. You can change the AI and the folder later in Settings.", 12, color=P.DIM))
        if problem:
            self.w.addWidget(Words(problem, 13, color=P.BAD))
        go = button("Try again" if problem else "Download", self.begin_get, "main", 15)
        self.w.addWidget(go, 0, Qt.AlignLeft)
        QTimer.singleShot(0, go, go.setFocus)
        self.w.addStretch(3)

    def pick_first(self):
        picked = QFileDialog.getExistingDirectory(self, "Choose a folder for the AI files", str(storage.folder(self.cfg).parent))
        if picked:
            new = storage.inside(picked)
            try:
                storage.prepare(storage.folder(self.cfg), new) if not storage.same(new, storage.folder(self.cfg)) else None
                self.save(models="" if storage.same(new, main.HERE / "models") else str(new))
                self.page_get()
            except storage.Problem as e:
                self.page_get(str(e))

    def begin_get(self, change=""):
        """change: the name of an AI that is added later, from the settings."""
        logo = self.page(f"Getting {engine.MODELS[change]['title']}" if change else "Getting the AI",
                         f"It goes in {storage.folder(self.cfg)}. " * bool(change) +
                         "You can keep using your PC. If you close this or lose the internet, it goes on from there next time.")
        logo.set_mode("think")
        f = QFrame(objectName="card")
        v = column(f, (18, 16, 18, 17), 10)
        self.w.addWidget(f)
        self.get_title, self.get_bar, self.get_text = Words("Starting", 15, "Semi"), Bar(), Words("", 13, color=P.DIM)
        for x in (self.get_title, self.get_bar, self.get_text):
            v.addWidget(x)
        if change:
            self.w.addWidget(button("Cancel", engine.HOLD.set, "", 14), 0, Qt.AlignLeft)
        self.w.addStretch(3)
        self.getting = []                       # (time, GB) for the speed
        if not change:
            self.start_get.set()

    # ---- another AI, from the settings ----
    def use_model(self, name):
        """Changes to another AI. Downloads it first if it is not here yet, and keeps the old one until the new one is complete."""
        if self.busy or self.moving or self.changing:
            self.model_note.setText("One moment, something else is still running. Stop the task first.")
            self.model_note.show()
            return
        new = {**self.cfg, "model": name}
        if engine.complete(new):
            self.take_model(name)
            return
        room, gb = storage.free(storage.folder(self.cfg)), engine.MODELS[name]["gb"] + 1
        if room < gb:
            self.model_note.setText(f"That needs {gb} GB, but only {room:.0f} GB are free there. Move the AI files to another folder first, or delete something.")
            self.model_note.show()
            return
        self.changing = name
        engine.HOLD.clear()
        self.begin_get(name)

        def work():
            try:
                engine.get_all(new, lambda t, end="": self.show_it("got", t))
                self.show_it("model here", name)
            except (engine.Problem, storage.Problem) as e:
                self.show_it("model failed", str(e))
            except Exception as e:
                log(traceback.format_exc())
                self.show_it("model failed", f"The download stopped: {e}"[:260])
        threading.Thread(target=work, daemon=True).start()

    def take_model(self, name):
        self.changing, self.getting = "", None
        self.save(model=name, want=name, way="", look_s=None, slots=None)
        self.model.setText(f"{self.engine.title}, on this PC")
        self.pages.setCurrentIndex(0)

        def work():
            while self.busy:                    # a task that was started during the download
                time.sleep(0.5)
            with self.engine.lock:
                self.engine.stop()
            self.wake_engine()
        threading.Thread(target=work, daemon=True).start()

    def show_get(self, text):
        """One line from the download: a new part, or how far it is."""
        if self.getting is None:
            return
        try:
            self.draw_get(text)
        except RuntimeError:
            pass                                # another page is there now

    def draw_get(self, text):
        m = re.search(r"([\d.]+) of ([\d.]+) GB", text)
        if not m:
            if text.strip():
                self.get_title.setText(text.strip()[:160])
                self.get_bar.set(None)
                self.get_text.setText("")
                self.getting = []
            return
        now, whole = float(m[1]), float(m[2])
        self.getting = (self.getting + [(time.time(), now)])[-60:]
        t0, g0 = self.getting[0]
        speed = (now - g0) / max(0.1, time.time() - t0)
        left = (whole - now) / speed if speed > 0.0003 and len(self.getting) > 6 else 0
        self.get_bar.set(now / whole if whole else None)
        self.get_text.setText(f"{now:.1f} of {whole:.1f} GB" + (f", {speed * 1000:.0f} MB per second" if speed > 0.0003 and len(self.getting) > 6 else "") +
                              (f", about {clock_words(left)} left" if left else ""))

    def get_files(self):
        """On the starting thread. Comes back once everything is here."""
        failed, where = False, self.cfg.get("models")
        if where and self.cfg.get("model") and not Path(where).exists():
            failed = True                       # it is all there, but on a drive that is not plugged in or still locked
            self.show_it("get failed", f"The AI files should be in {where}, but that folder is not there. If it is on another drive, plug it in or "
                                       "unlock it and press Try again. Downloading again only makes sense if they are really gone.")
        while not engine.complete(self.cfg):
            if not failed:
                self.show_it("get")
            self.start_get.wait()
            self.start_get.clear()
            if engine.QUIT.is_set():
                return False
            try:
                self.save(**engine.get_all(self.cfg, lambda t, end="": self.show_it("got", t)))
            except (engine.Problem, storage.Problem) as e:
                if engine.QUIT.is_set():
                    return False
                self.problem = str(e)
            except Exception as e:
                log(traceback.format_exc())
                self.problem = f"The download stopped: {e}"[:260]
            else:
                continue
            self.show_it("get failed", self.problem)
            failed = True
        return True

    def page_pick(self):
        if not self.name:                       # only the default browser of Windows, so there is nothing to choose
            self.picked.set()
            self.page_mic() if not self.cfg["mic"] else self.pages.setCurrentIndex(0)
            return
        name = self.name.capitalize()
        self.page("Which browser should I use?")
        for title, text, own in (
                (f"My open {name}", f"I work in the {name} you already have open, with your logins. I ask before I send or buy "
                 "something, and stay out of banks.", True),
                ("A separate browser", "A clean one with none of your logins. The safest choice.", False)):
            c = Choice(title, text)
            c.pressed.connect(lambda o=own: self.pick(o))
            self.w.addWidget(c)
        if self.cfg["whole_pc"]:
            c = Choice("My default browser", "The one Windows opens links in, like Edge, Firefox or LibreWolf. Also with your logins.")
            c.pressed.connect(self.pick_default)
            self.w.addWidget(c)
        self.w.addStretch(3)

    def browser_lines(self, g, line, switch):
        """The settings that only Brave, Chrome and Chromium have."""
        line(g, "Use my open browser", "With your tabs and logins. Off means a separate, clean browser.",
             switch("own_browser", "Use my open browser", True))
        if self.cfg["whole_pc"]:
            line(g, "Join the open pages directly", "For your open browser. Better for very long quizzes and needed for rules between tasks. "
                 "The browser has to allow it, I show you how with your next task.", switch("direct", "Join the open pages directly", True))
        line(g, "Use my cookies and logins", "Off means a private window in your browser.",
             switch("use_cookies", "Use my cookies and logins", True))
        line(g, "Search my history", "So it can find pages you visited before.", switch("use_history", "Search my history", True))

    def pick_default(self):
        self.save(browser="default")
        self.name = self.cfg["browser_now"] = self.cfg["browser_exe"] = ""
        self.pick(True)

    def pick(self, own):
        self.save(own_browser=own, chosen=True)
        if self.app:
            self.app.reopen = True
        self.picked.set()
        if not own or self.cfg["whole_pc"] and not self.cfg["direct"]:
            self.page_mic() if not self.cfg["mic"] else self.pages.setCurrentIndex(0)

    def page_let_in(self, name):
        title, address = name.capitalize(), browser.switch_page(name)
        logo = self.page(f"Let me into {title}", f"{title} needs your permission once.")
        logo.set_mode("think")
        f = QFrame()
        f.setObjectName("card")
        v = column(f, (18, 16, 18, 16), 10)
        v.addWidget(Words(f"1.  In {title}, paste this into the address bar", 14, "Medium"))
        box = QFrame()
        box.setObjectName("field")
        h = row(box, (12, 5, 5, 5))
        h.addWidget(Words(address, 13, color=P.DIM, select=True), 1)
        copy = button("Copied", lambda: (QGuiApplication.clipboard().setText(address), copy.setText("Copied")), "", 12)
        h.addWidget(copy)
        QTimer.singleShot(2500, copy, lambda: copy.setText("Copy"))
        v.addWidget(box)
        v.addWidget(Words("2.  Tick \"Allow remote debugging for this browser instance\"", 14, "Medium"))
        v.addWidget(Words(f"3.  Press Allow when {title} asks", 14, "Medium"))
        self.w.addWidget(f)
        self.w.addWidget(Words("I'm watching for it and go on by myself. Other programs can ask to connect while it's ticked, so "
                               "untick it when you're done.", 13, color=P.DIM))
        self.w.addWidget(button("Use a separate browser instead", lambda: self.pick(False), "link", 13), 0, Qt.AlignLeft)
        self.w.addStretch(3)
        QGuiApplication.clipboard().setText(address)

    def page_mic(self):
        logo = self.page("Say something", "Press the button and talk normally for 5 seconds. I'll find the microphone that hears you best.")
        self.mic_logo = logo
        self.mic_go = button("Start", self.mic_check, "main")
        self.mic_note = Words("", 14, color=P.DIM)
        h = row()
        h.addWidget(self.mic_go)
        h.addWidget(button("Skip, I'll type", lambda: self.pages.setCurrentIndex(0), "link"))
        h.addStretch(1)
        self.w.addLayout(h)
        self.w.addWidget(self.mic_note)
        self.w.addStretch(3)

    def mic_check(self):
        if not self.speech:
            self.mic_note.setText("Voice is still loading, one moment." if not self.ready else "Voice is not working on this PC.")
            return
        self.mic_go.setEnabled(False)
        self.mic_go.setText("Listening...")
        self.mic_logo.set_mode("talk")

        def check():
            try:
                if self.stream:
                    self.stream.close()
                    self.stream = None
                best = self.voice.pick_mic(self.voice.record_all(self.sd, 5), self.speech)
                if best:
                    main.save(self.cfg, mic=best[0], mic_gain=best[1])
                if self.cfg["mic"]:
                    self.open_mic()
                self.show_it("mic", "" if best else "No microphone heard you. Check that it isn't muted, and that Windows Settings > "
                                                    "Privacy & security > Microphone allows desktop apps.")
            except Exception as e:
                self.show_it("mic", f"Microphone problem: {e}")

        threading.Thread(target=check, daemon=True).start()

    def mic_done(self, problem):
        if self.pages.currentWidget() is not self.welcome:
            return
        self.mic_logo.set_mode("rest")
        self.mic_go.setEnabled(True)
        self.mic_go.setText(say("Try again"))
        if problem:
            self.mic_note.setText(problem)
        else:
            self.mic_note.setText(f"I hear you through {self.cfg['mic'].split(',')[0]}.")
            QTimer.singleShot(1600, lambda: self.pages.setCurrentIndex(0))

    # ---- settings ----
    def open_settings(self):
        if self.pages.currentWidget() is self.settings:
            self.close_settings()
            return
        inside = QWidget()
        v = column(inside, (0, 0, 12, 20) if P.METRO else (18, 6, 16, 26), 10)
        top = row(gap=6)
        top.addWidget(IconButton("back", "Back", self.close_settings))
        top.addWidget(Words(say("Settings"), 30 if P.METRO else 20, "Bold"), 1)
        v.addLayout(top)
        chips, parts, now = {}, {}, [None]
        bar = row(gap=5)
        for name in TABS:
            chips[name] = button(name, lambda n=name: go(n), "tab", 12)
            bar.addWidget(chips[name])
        bar.addStretch(1)
        v.addLayout(bar)
        bar_ = QFrame()
        bar_.setObjectName("ask")
        h = row(bar_, (16, 9, 10, 9), 10)
        h.addWidget(Words("This needs a restart to take effect.", 13, "Medium", P.TEXT if P.METRO else "#FFE9A0"), 1)
        h.addWidget(button("Restart now", self.start_again, "main", 13))
        bar_.setVisible(self.restart)
        v.addWidget(bar_)

        def tab(name):
            parts[name] = QWidget(inside)
            now[0] = column(parts[name], gap=10)
            v.addWidget(parts[name])

        def go(name):
            self.tab = name
            for n in TABS:
                parts[n].setVisible(n == name)
                chips[n].setProperty("on", n == name)
                soft(chips[n])
            self.settings.verticalScrollBar().setValue(0)

        def group(title):
            v = now[0]
            v.addSpacing(4)
            v.addWidget(Words(say(title), 22 if P.METRO else 13, "Semi", P.TEXT if P.METRO else P.DIM))
            f = QFrame()
            f.setObjectName("card")
            g = column(f, (18, 6, 16, 6), 0)
            v.addWidget(f)
            return g

        def line(g, title, text, control=None):
            h = row(margins=(0, 11, 0, 11), gap=14)
            words = column(gap=2)
            words.addWidget(Words(title, 14, "Medium"))
            small = Words(text, 12, color=P.DIM)
            if not text:
                small.hide()
            words.addWidget(small)
            h.addLayout(words, 1)
            if control:
                h.addWidget(control, 0, Qt.AlignVCenter)
            g.addLayout(h)
            return small

        def paper(g, file, hint):
            """A text box that is kept in a file."""
            path = main.HERE / file
            box = QTextEdit()
            box.setFont(font(14))
            box.setAcceptRichText(False)
            box.setTabChangesFocus(True)
            box.setFixedHeight(110)
            box.setStyleSheet(P.box_style())
            box.setPlaceholderText(hint)
            box.setPlainText(path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else "")
            box.textChanged.connect(lambda: path.write_text(box.toPlainText(), encoding="utf-8"))
            g.addWidget(box)
            return box

        def again():
            """Something changed that only counts after a restart."""
            self.restart = True
            bar_.show()

        def switch(key, title, again_=False, state=False, start=False):
            def change(on):
                self.save(**{key: on})
                if start:
                    again()
                if state:
                    self.draw_state()
                    self.pin()
                if again_ and self.app:
                    self.app.reopen = True      # used from the next task on
            return Switch(self.cfg[key], change, title)

        tab("General")
        g = group("Look")
        line(g, "Flat design", "Black with flat tiles, thin letters and a soft shine. Off is the round blue one.",
             Switch(self.cfg["metro"], lambda on: QTimer.singleShot(180, lambda: self.change_look(on)), "Flat design"))
        now_color = self.cfg["accent"].get("metro" if self.cfg["metro"] else "soft", "")
        line(g, "Accent color", "For buttons, the logo and the pointer of the AI. Each design keeps its own.")
        h = row(gap=5)
        known = [c.lower() for _, c in P.COLORS]
        used = (now_color or P.START).lower()
        for name, c in P.COLORS + ([] if used in known else [("Your color", used)]):
            h.addWidget(Swatch(name, c, c.lower() == used, lambda c: QTimer.singleShot(0, lambda: self.change_accent(c))))
        h.addStretch(1)
        h.addWidget(button("Other", self.other_color, "", 13))
        g.addLayout(h)
        g.addSpacing(12)
        line(g, "Always on top", "This window stays in front. The AI does not see it and clicks right through it.", switch("on_top", "Always on top", state=True))
        line(g, "A bit of character", "Now and then it says something of its own. Off means only the facts.", switch("manner", "A bit of character", state=True))
        line(g, "Quick commands", "Small things like volume, scrolling, pause or opening one program happen at once. Off means the AI does everything.", switch("instant", "Quick commands"))
        g = group("What it may do")
        g.setContentsMargins(18, 6, 16, 14)
        line(g, "Use the whole PC", "Programs, files, settings and commands, with its own pointer. It asks before it deletes, sends, buys, installs or changes "
             "something. Off means only the browser.", switch("whole_pc", "Use the whole PC", start=True))
        line(g, "YOLO mode", "It never asks and just does it, also sending, deleting and installing. Only buying things and wiping disks stay off, and "
             "it still never types passwords. Stop it with the stop button or your shortcut.", switch("yolo", "YOLO mode", state=True))
        g.addSpacing(6)
        g.addWidget(Words("Places it must never open", 14, "Medium"))
        g.addWidget(Words("One per line, like D: or a folder name. Passwords, wallets and bank sites are always off limits.", 12, color=P.DIM))
        g.addSpacing(8)
        no = QTextEdit()
        no.setFont(font(14))
        no.setAcceptRichText(False)
        no.setTabChangesFocus(True)
        no.setFixedHeight(76)
        no.setStyleSheet(P.box_style())
        no.setPlaceholderText("My private folder")
        no.setPlainText(self.cfg["closed"])
        no.textChanged.connect(lambda: (self.save(closed=no.toPlainText()), again()))
        g.addWidget(no)
        g = group("Updates")
        g.setContentsMargins(18, 6, 16, 8)
        self.update_note = line(g, "Automatic updates", f"This is version {main.VERSION}. It looks for new ones by itself and asks before it puts one in.",
                                switch("updates", "Automatic updates"))
        h = row()
        h.addWidget(button("Look for updates now", lambda: (self.update_note.setText("Looking..."), self.look_for_updates(True)), "", 13))
        h.addStretch(1)
        g.addLayout(h)
        g.addSpacing(8)

        tab("Browser")
        g = group("Browser")
        found = list(browser.find_browsers())
        if not self.name:
            line(g, "Uses your default browser", "The one Windows opens links in, with your tabs and logins." + ("" if found else
                 " With Brave, Chrome or Chromium installed, I could also use a separate, clean browser."))
        else:
            self.browser_lines(g, line, switch)
        if found:
            pick = QComboBox()
            pick.setFont(font(13, "Medium"))
            pick.setStyleSheet(P.pick_style())
            pick.addItems([n.capitalize() for n in found] + ["My default"] * bool(self.cfg["whole_pc"]))
            pick.setCurrentText(self.name.capitalize() or "My default")
            pick.currentTextChanged.connect(lambda n: (self.save(browser="default" if n == "My default" else n.lower(), browser_path=""), again()))
            line(g, "Which one", "For everything it does on websites.", pick)

        tab("Voice")
        g = group("Voice")
        mic = self.cfg["mic"].split(",")[0] if self.cfg["mic"] else "None yet"
        line(g, "Microphone", mic, button("Change" if self.cfg["mic"] else "Set up", self.page_mic, "", 13))
        wake = QLineEdit(self.cfg["wake"])
        wake.setFont(font(13, "Medium"))
        wake.setMaxLength(30)
        wake.setFixedWidth(128)
        wake.setStyleSheet(P.box_style("7px 10px"))

        def new_wake():
            new = " ".join(wake.text().split())
            if new != self.cfg["wake"]:
                why = main.bad_wake(new)
                if not why:
                    self.save(wake=new)
                    self.draw_state()
                about_wake.setText(why or f"Saved. Now start with \"{new}\".")
            wake.setText(self.cfg["wake"])

        wake.editingFinished.connect(new_wake)
        about_wake = line(g, "Wake word", "Type any word you like. Say it first, then what you want.", wake)
        line(g, "Keep listening after an answer", "For 15 seconds you can go on without the wake word. It may then react to other people or the TV. "
             "For longer say \"let's talk\", and \"that's all\" at the end.", switch("converse", "Keep listening after an answer"))
        h = row(margins=(0, 11, 0, 11), gap=14)
        w = column(gap=2)
        w.addWidget(Words("Teach it your voice", 14, "Medium"))
        self.teach_note = Words("If it often misses the wake word, say it 3 times here.", 12, color=P.DIM)
        w.addWidget(self.teach_note)
        h.addLayout(w, 1)
        self.teach_button = button("Start", self.teach, "", 13)
        h.addWidget(self.teach_button, 0, Qt.AlignVCenter)
        g.addLayout(h)

        tab("Memory")
        g = group("Questions")
        much = QComboBox()
        much.setFont(font(13, "Medium"))
        much.setStyleSheet(P.pick_style())
        much.addItems(HOW_MUCH)
        much.setCurrentIndex(max(0, min(2, int(self.cfg["questions"]))))
        much.currentIndexChanged.connect(lambda i: self.save(questions=i))
        line(g, "How much it asks", "When unsure: it asks if something can mean different things, like which launcher or what a poem is about. "
             "It always asks before it deletes, sends or buys, no matter what is set here.", much)
        app = self.app
        picks = list(app.picks.all.items()) if app else []
        g = group("What you picked")
        for k, x in picks:
            name = app.picks.label(k)
            name = name.removeprefix("your ").removeprefix("the ")
            line(g, x[:1].upper() + x[1:], name[:1].upper() + name[1:] if not k.startswith("open ") else f"When you say {name}",
                 button("Forget", lambda k=k: (app.picks.set(k, None), self.settings_again()), "", 13))
        if not picks:
            line(g, "Nothing yet", "When it asks which program you want for something, it remembers your answer here.")
        g = group("What you told it")
        told = app.learned.told() if app else []
        for x in told:
            line(g, x, "", button("Forget", lambda x=x: (app.learned.forget(x), self.settings_again()), "", 13))
        if not told:
            line(g, "Nothing yet", "Say \"remember that my music folder is on the desktop\".")
        g = group("About you")
        g.setContentsMargins(18, 14, 16, 14)
        g.addWidget(Words("Facts it may use to answer questions about you. No passwords or card numbers.", 12, color=P.DIM))
        g.addSpacing(8)
        self.about = paper(g, "about_me.txt", "My favorite game is...")
        g = group("What it learned by itself")
        n = app.learned.count() - len(told) if app else 0

        def clean_slate():
            if sure.text() == say("Really?"):
                app.learned.clear()
                self.settings_again()
            else:
                sure.setText(say("Really?"))
        sure = button("Forget all", clean_slate, "", 13)
        sure.setEnabled(bool(n))
        line(g, f"{n} thing" + "s" * (n != 1), "Ways that worked, facts and lessons from mistakes. It gets faster with them. Forget them if it keeps doing something wrong.", sure)

        tab("Rules")
        g = group("Your rules")
        g.setContentsMargins(18, 14, 16, 6)
        g.addWidget(Words("One per line. It follows them on every page while it works.", 12, color=P.DIM))
        g.addSpacing(8)
        self.rules = paper(g, "my_rules.txt", "Always press Skip on a YouTube video")
        line(g, "Between tasks too", "When a button from a rule shows up in the tab it used last, it looks and presses it. "
             "Never one that buys, sends or deletes. In your open browser this needs \"Join the open pages directly\".", switch("watch", "Between tasks too"))

        g = group("Your shortcuts")
        g.setContentsMargins(18, 14, 16, 14)
        g.addWidget(Words("One per line: a name, a colon, then what to do. Say the name and it does all of it. Or say \"make a shortcut called gaming mode that "
                          "opens Steam and Discord\".", 12, color=P.DIM))
        g.addSpacing(8)
        paper(g, "my_shortcuts.txt", "gaming mode: open Steam, open Discord, volume 40")

        tab("Keys")
        g = group("Shortcuts")
        note = Words("They work everywhere, also while this window is hidden. Click one, then press the new keys. "
                     "Backspace removes it.", 12, color=P.DIM)
        boxes = {}

        def shortcut(name, title):
            def change(new, why=""):
                now = {**keys.DEFAULT, **self.cfg["keys"]}
                if new and new in [t for n, t in now.items() if n != name]:
                    new, why = None, "You already use those keys for something else here."
                if new is not None:
                    old = self.cfg["keys"]
                    self.save(keys={**now, name: new})
                    self.set_keys()
                    if name in self.taken:
                        self.save(keys=old)
                        new, why = None, "Another program already uses those keys. Try others."
                boxes[name].combo = {**keys.DEFAULT, **self.cfg["keys"]}[name]
                boxes[name].draw()
                self.set_keys()
                note.setText(why or "Saved.")

            box = boxes[name] = KeyBox({**keys.DEFAULT, **self.cfg["keys"]}[name], title, change)
            box.listening.connect(lambda on: self.keys.set({}) if on else self.set_keys())     # so the old keys can be pressed too
            line(g, title, "Taken by another program. Pick others." if name in self.taken else "", box)

        shortcut("mute", "Microphone on or off")
        shortcut("hide", "Hide or show this window")
        shortcut("stop", "Stop the task")
        g.addWidget(note)
        g.addSpacing(10)

        tab("AI")
        g = group("Which AI")
        used = engine.picked(self.cfg)
        for name, m in engine.MODELS.items():
            here = name == used or engine.complete({**self.cfg, "model": name})
            busy = name == self.changing        # it is being downloaded right now
            b = button("In use" if name == used else "Show" if busy else "Use it" if here else "Download",
                       (lambda: self.pages.setCurrentWidget(self.welcome)) if busy else lambda n=name: self.use_model(n), "", 13)
            b.setEnabled(name != used)
            line(g, m["title"] + ", recommended" * (name == "qwen4"), m["about"] + ("" if here else f" {m['gb']} GB download."), b)
        self.model_note = Words("", 12, color=P.BAD)
        self.model_note.hide()
        g.addWidget(self.model_note)
        g.addSpacing(8)
        g = group("AI")
        line(g, "Screenshot at every step", "Sees more, but slower. Off means it only looks when a task needs it or something did not work.",
             switch("every_picture", "Screenshot at every step"))
        line(g, "Careful mode", "Thinks before every step. Better answers, but much slower.", switch("careful", "Careful mode"))
        line(g, self.engine.title, f"About {self.cfg['look_s']} s for one look, setup \"{self.cfg.get('way')}\"." if self.cfg.get("look_s")
             else "Not tested yet.", button("Speed test", self.speed_test, "", 13))
        line(g, "Practice test", "30 questions, some with pictures. Shows how good it is.",
             button("Run", lambda: (self.close_settings(), self.app and self.app.practice()), "", 13))

        here = storage.folder(self.cfg)
        g = group("AI files")
        g.setContentsMargins(18, 14, 16, 8)
        self.move_text = Words(f"{here}\n{storage.size(here):.1f} GB. Keep them on an SSD, a hard disk makes the AI slow.", 12, color=P.DIM)
        self.move_button = button("Move to another folder", self.pick_folder, "", 13)
        self.move_button.setEnabled(not self.moving)
        g.addWidget(self.move_text)
        g.addSpacing(10)
        g.addWidget(self.move_button, 0, Qt.AlignLeft)
        g.addSpacing(6)
        old = [(*x, "downloaded, but not in use") for x in storage.spare_models(self.cfg) if not self.changing] + [(*x, "not used any more") for x in storage.old_models(self.cfg)]
        for name, gb, files, why in old:
            text = f"{gb:.1f} GB, {why}." + ("" if files else " Keep it if another program uses it too.")
            b = button("Delete", lambda: None, "", 13)
            small = line(g, name, text, b)
            b.clicked.connect(lambda _=0, w=(b, small, name, files): self.drop_old(*w))

        v.addStretch(1)
        go(getattr(self, "tab", TABS[0]))
        self.settings.setWidget(inside)
        self.pages.setCurrentWidget(self.settings)

    def settings_again(self):
        """Draws the settings again, at the same place."""
        at = self.settings.verticalScrollBar().value()
        self.pages.setCurrentIndex(0)
        self.open_settings()
        QTimer.singleShot(0, lambda: self.settings.verticalScrollBar().setValue(at))

    def start_again(self):
        """Closes the app and opens it again."""
        exe = main.HERE / "Clickaloud.exe"
        what = [str(exe)] if exe.exists() else [sys.executable, str(main.HERE / "gui.py")]
        try:
            subprocess.Popen(what + ["--again"], cwd=str(main.HERE), close_fds=True)
        except OSError as e:
            self.show_it("error", main.Trouble("I could not restart. Close me and open me again.", e))
            return
        self.close()

    def drop_old(self, b, small, name, files):
        """Deletes a model from an earlier version, after a second press."""
        if b.text() == say("Delete"):
            b.setText(say("Really delete?"))
            small.setText("This can't be undone. Press again to delete it.")
            return
        b.setEnabled(False)
        b.setText(say("Deleting"))

        def work():
            try:
                storage.delete_old(name, files)
                self.show_it("dropped", (b, small, "Deleted. The space is free again."))
            except storage.Problem as e:
                self.show_it("dropped", (b, small, str(e)))
            except Exception as e:
                self.show_it("dropped", (b, small, f"That did not work: {e!r}"[:200]))

        threading.Thread(target=work, daemon=True).start()

    def dropped(self, b, small, text):
        try:
            small.setText(text)
            b.setText(say("Gone" if text.startswith("Deleted") else "Delete"))
            b.setEnabled(not text.startswith("Deleted"))
        except RuntimeError:
            pass                                # the settings were closed

    def teach(self):
        if not self.app or not self.stream or self.muted or self.busy:
            self.teach_note.setText("Stop the task first." if self.busy else "Turn the microphone on first.")
            return
        self.app.teaching = []
        self.teach_button.setEnabled(False)
        self.teach_note.setText(f"Say \"{self.cfg['wake']}\" now.")

    def taught(self, count, note):
        if not self.app or self.app.teaching is None:
            return
        if count < 3:
            self.teach_note.setText(f"{note} {3 - count} more.")
            return
        new = [s for s in self.app.teaching if s]
        self.app.teaching = None
        word, known = " ".join(main.plain(self.cfg["wake"])), self.cfg["taught"]
        known = known if isinstance(known, dict) else {}
        self.save(taught={**known, word: sorted({*known.get(word, []), *new})})
        self.teach_note.setText(f"{note} Done.")
        self.teach_button.setEnabled(True)

    def speed_test(self):
        if self.busy or self.moving or self.changing or self.trouble:
            return
        self.close_settings()
        threading.Thread(target=self.wake_engine, args=(True,), daemon=True).start()

    def pick_folder(self):
        old = storage.folder(self.cfg)
        picked = QFileDialog.getExistingDirectory(self, "Choose a folder for the AI files", str(old.parent))
        if not picked or self.moving or self.changing:
            return
        new = storage.inside(picked)
        if storage.same(new, old):
            return
        self.moving = True
        self.show_move("Starting to move the files")
        threading.Thread(target=self.move, args=(old, new), daemon=True).start()

    def show_move(self, text):
        self.moving = text[:1] != "!"           # a '!' in front means it is over
        try:
            self.move_text.setText(text.lstrip("!"))
            self.move_button.setEnabled(not self.moving)
        except (RuntimeError, AttributeError):
            pass                                # the settings were closed
        if not self.moving:
            self.tell("Clickaloud", text.lstrip("!"))

    def move(self, old, new):
        """Copies first and switches over after that, so the AI keeps working if something goes wrong."""
        c, before = self.cfg, self.cfg.get("models", "")
        if self.app:
            self.app.paused = True              # no looking out for buttons while the AI moves
        try:
            files = storage.copy(old, new, lambda d, t: self.show_it("moving", f"Moving {d:.1f} of {t:.1f} GB. "
                                                                     "You can keep using it, but don't close it."))
            while self.busy:
                self.show_it("moving", "Copied. I switch over when this task is done.")
                time.sleep(1)
            self.show_it("moving", "Almost done, waking up the AI from the new folder")
            worked = self.engine.alive()
            self.engine.stop()
            self.save(models="" if storage.same(new, main.HERE / "models") else str(new))
            try:
                self.engine.start()
                if self.voice:
                    speech = self.voice.Speech(c["voice"], new)
                    self.speech = speech
                    if self.ears:
                        self.ears.speech = speech
            except Exception as e:
                if worked:                      # it ran from the old folder, so go back to that
                    self.engine.stop()
                    self.save(models=before)
                    self.engine.start()
                    raise storage.Problem(f"The AI did not start from there, so I went back to the old folder. {e}") from None
                self.show_it("moving", f"!The folder is now {new}\n{e}")
                return
            self.show_it("engine", "")
            left = storage.remove(old, files)
            self.show_it("moving", f"!Moved to {new}" + (f"\n{left} old files in {old} could not be deleted." if left else ""))
        except (storage.Problem, engine.Problem) as e:
            self.show_it("moving", f"!{e}")
        except Exception as e:
            log(traceback.format_exc())
            self.show_it("moving", f"!Something went wrong: {e!r}"[:300])
        finally:
            if self.app:
                self.app.paused = False

    def end_yolo(self):
        self.save(yolo=False)
        self.draw_state()
        if self.pages.currentWidget() is self.settings:
            self.pages.setCurrentIndex(0)
            self.open_settings()

    def close_settings(self):
        self.setFocus()                         # so a changed wake word is saved
        if self.app:
            self.app.teaching = None
        self.pages.setCurrentIndex(0)
        self.draw_state()

    # ---- starting up, away from the window's thread ----
    def prepare(self):
        try:
            if not self.get_files():
                return
            self.show_it("setup done", "")
            self.name, exe = main.pick_browser(self.cfg)
            self.cfg["browser_now"], self.cfg["browser_exe"] = self.name, exe
            if not self.cfg["chosen"]:
                self.show_it("pick")
            threading.Thread(target=self.wake_engine, daemon=True).start()
            threading.Thread(target=self.load_voice, daemon=True).start()
            if not self.cfg["chosen"]:
                self.picked.wait()

            def make():
                c = self.cfg
                return browser.Browser(main.HERE / f"{self.name}-profile", exe, c["search"], window=self.place,
                                       own=self.name if c["own_browser"] else None, cookies=c["use_cookies"],
                                       history=browser.data_folder(self.name) if c["use_history"] else None)

            self.app = main.App(self.cfg, make, self.speak, self.show_it)
            threading.Thread(target=self.app.loop, daemon=True).start()
            self.look_for_updates()
        except ValueError as e:
            self.show_it("engine", "Can't start")
            self.show_it("error", str(e))
        except Exception:
            log(traceback.format_exc())
            self.show_it("error", main.Trouble("Something went wrong while starting. Close me and open me again.", traceback.format_exc()[-900:]))

    def wake_engine(self, test=False):
        try:
            if test:
                self.show_it("aside", "I'm trying other setups and keep the fastest. It takes about 5 minutes. A task you send now starts after that. "
                                      "Close games and other programs that use the graphics card.")
                with self.engine.lock:          # so a task can't start a second engine in between
                    self.engine.stop()
                    name, took = engine.try_it(self.cfg, lambda t: self.show_it("aside" if t[:1] == " " else "engine", t.strip()))
                    self.save(way=name, look_s=round(took, 1))
            self.show_it("engine", "Waking up the AI, this takes up to a minute")
            self.engine.start()
            if self.engine.way != self.cfg.get("way") or not self.cfg.get("ways"):      # so it does not try one that fails here every time
                self.save(way=self.engine.way, ways=2)
            if self.engine.slots != self.cfg.get("slots"):
                self.save(slots=self.engine.slots)
            self.show_it("engine", "")
            self.engine.warm(bool(self.app and self.app.by_hand))
        except engine.Problem as e:
            self.show_it("engine", "The AI is not running")
            self.show_it("error", str(e))
        except Exception as e:
            self.show_it("engine", "The AI is not running")
            self.show_it("error", main.trouble(e, "The AI did not start. Close me and open me again. If that does not help, restart the PC."))

    def load_voice(self):
        try:
            import sounddevice

            import voice
            self.sd, self.voice = sounddevice, voice
            self.speech = voice.Speech(self.cfg["voice"], storage.folder(self.cfg))
            if self.cfg["mic"]:
                self.open_mic()
        except Exception as e:                  # typing still works without sound
            self.show_it("error", main.Trouble("Voice is not working, but you can type. Closing me and opening me again often helps.", repr(e)))
        self.show_it("ready")

    def open_mic(self):
        if not self.ears:
            self.ears = self.voice.Ears(self.speech, lambda t: self.app and self.app.heard(t), self.cfg["mic_gain"],
                                        early=lambda t: bool(self.app and self.app.early(t)))
            self.ears.start()
        self.ears.gain = self.cfg["mic_gain"]
        self.stream = self.sd.InputStream(samplerate=self.voice.HZ, blocksize=self.voice.FRAME, channels=1,
                                          dtype="float32", device=self.cfg["mic"],
                                          callback=lambda x, n, t, s: self.ears.feed(x[:, 0].copy()))
        self.stream.start()
        self.muted = False

    def speak(self, text):
        if not (self.speech and self.cfg["speak"]):
            return
        try:
            sound = self.speech.make(text)
            if self.ears:
                self.ears.deaf_until = time.time() + len(sound) / self.speech.hz + 0.6
            self.show_it("talking", "1")
            self.sd.play(sound, self.speech.hz)
            end = time.time() + len(sound) / self.speech.hz
            while time.time() < end and not self.app.stop.is_set() and self.app.answers.empty() and self.cfg["speak"]:
                time.sleep(0.05)                # a click or a typed answer cuts it short
            self.sd.stop()
            if self.ears:
                self.ears.deaf_until = time.time() + 0.35
        except Exception as e:
            if self.ears:
                self.ears.deaf_until = 0.0
            self.show_it("error", main.Trouble("I could not play a sound. Is a speaker connected?", e))
        finally:
            self.show_it("talking", "")

    def closeEvent(self, e):
        self.keep_place()
        self.hide()
        self.tray.hide()
        self.server.close()
        self.picked.set()
        engine.QUIT.set()
        self.start_get.set()
        if self.app:
            self.app.running = False
            self.app.halt()
        engine.shut_down()
        self.engine.stop()
        for t in threading.enumerate():         # let the browser say goodbye, but not forever
            if getattr(t, "_target", None) == getattr(self.app, "loop", 0):
                t.join(3)
        e.accept()
        QApplication.quit()


def log(text):
    try:
        with open(main.HERE / "log.txt", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except OSError:
        pass


def delete_ai_files():
    """For the uninstaller: only what this app downloaded, also when it was moved to another drive."""
    import shutil

    import get_models
    home = storage.folder(main.load())
    for name in ["brain"] + [n for _, n in get_models.FILES]:
        p = home / name
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    storage.tidy(home)


def use_look(cfg):
    """The design and the accent color from the settings, for everything that is drawn from now on."""
    metro_, own = cfg["metro"], cfg["accent"].get("metro" if cfg["metro"] else "soft", "")
    P.set_look(metro_, own)
    qt = QApplication.instance()
    qt.setFont(font(14))
    qt.setStyleSheet(P.STYLE)
    cfg["pointer_now"] = own or (P.ACCENT if metro_ else cfg.get("pointer", "#FFC400"))
    cursor.paint(cfg["pointer_now"])


def start(make=Window):
    if "--delete-ai-files" in sys.argv:
        delete_ai_files()
        return
    if os.name == "nt" and Path(sys.executable).name.lower().startswith("python"):       # Clickaloud.exe has its own icon
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Clickaloud")
    qt = QApplication(sys.argv[:1])
    qt.clipboard().dataChanged.connect(P.clean_copy)
    load_fonts()
    cfg = main.load()
    use_look(cfg)
    qt.setWindowIcon(app_icon())
    qt.setQuitOnLastWindowClosed(False)         # it lives on next to the clock
    lock = QLockFile(str(main.HERE / "app.lock"))
    if not lock.tryLock(25000 if "--again" in sys.argv else 200):       # --again: the one before is still closing
        if os.name == "nt":                     # lets the first one come to the front
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        call = QLocalSocket()
        call.connectToServer(CALL)
        if call.waitForConnected(1500):
            return
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(None, "Clickaloud", "Clickaloud is already open.")
        return
    room = qt.primaryScreen().availableGeometry()
    wide = 460                                  # this window right, the browser left
    new = storage.from_setup(cfg)
    if new:
        cfg["go"] = not new.pop("bad", False)
        main.save(cfg, **new)
    window = make(cfg, (room.x(), room.y(), room.width() - wide - 4, room.height()))
    window.put_place()
    window.color_frame()
    if "--hidden" not in sys.argv or not window.tray.isSystemTrayAvailable():      # started together with Windows
        window.show()
    qt.exec()
    window.engine.stop()


if __name__ == "__main__":
    try:
        start()
    except Exception:
        log(traceback.format_exc())
        raise
    os._exit(0)                                 # background threads must not keep it alive
