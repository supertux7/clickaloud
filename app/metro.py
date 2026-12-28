"""The tiles of the flat design: black, a soft shine, a faint reflection, and sound bars in the accent color."""
import math, time
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QAbstractButton, QGridLayout, QWidget

import parts as P

WIDE = 820                                      # from this window width on, the tiles are left of the chat


class Tile(QAbstractButton):
    """A flat tile with a faint shine. It sinks a little when pressed, and can draw itself upside down for the floor."""

    def __init__(self, title, icon=None, tip="", press=None):
        super().__init__()
        self.title, self.icon, self.value, self.hot, self.over, self.can = title, icon, "", False, False, bool(press)
        self.setAccessibleName(title)
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor if press else Qt.ArrowCursor)
        self.setFocusPolicy(Qt.TabFocus if press else Qt.NoFocus)
        if press:
            self.clicked.connect(lambda: press())

    def put(self, title=None, value=None, icon=None, hot=None, tip=None):
        new = tuple(b if a is None else a for a, b in zip((title, value, icon, hot), (self.title, self.value, self.icon, self.hot)))
        if tip is not None:
            self.setToolTip(tip)
        if new != (self.title, self.value, self.icon, self.hot):
            self.title, self.value, self.icon, self.hot = new
            self.setAccessibleName(f"{self.title} {self.value}".strip())
            self.update()
            return True
        return False

    def enterEvent(self, e):
        self.over = self.can
        self.update()

    def leaveEvent(self, e):
        self.over = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        if self.isDown():
            p.translate(self.width() * 0.02, self.height() * 0.02)
            p.scale(0.96, 0.96)
        self.draw(p, QRectF(self.rect()))
        if self.hasFocus():
            p.setPen(QPen(QColor(P.TEXT), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.rect()).adjusted(1, 1, -1, -1))

    def draw(self, p, r):
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(P.ACCENT if self.hot else "#232323"))
        g.setColorAt(1, QColor(P.mix(P.ACCENT, "#000000", 0.27) if self.hot else "#131313"))
        p.fillRect(r, g)
        w, h = r.width(), r.height()            # the shine: light falling in from the top left
        s = QLinearGradient(r.topLeft(), QPointF(r.left() + w * 0.6, r.top() + h * 0.9))
        s.setColorAt(0, QColor(255, 255, 255, 40 if self.hot else 26))
        s.setColorAt(1, QColor(255, 255, 255, 3))
        p.setPen(Qt.NoPen)
        p.setBrush(s)
        p.drawPolygon(QPolygonF([r.topLeft(), QPointF(r.left() + w * 0.86, r.top()), QPointF(r.left() + w * 0.34, r.bottom()), r.bottomLeft()]))
        p.fillRect(QRectF(r.left(), r.top(), w, 1), QColor(255, 255, 255, 46))
        self.inside(p, r)
        if self.over:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(P.INK if self.hot else P.ACCENT), 2))
            p.drawRect(r.adjusted(1, 1, -1, -1))

    def inside(self, p, r):
        ink, small = P.INK if self.hot else P.TEXT, r.height() < 100
        if self.icon:
            px = 26 if small else 34
            p.drawPixmap(QPointF(r.left() + 11, r.top() + 11), P.icon_pixmap(self.icon, px, ink, 2.0, 1.5))
        elif self.value:
            p.setFont(P.font(26 if small else 34))
            p.setPen(QColor(ink))
            p.drawText(r.adjusted(12, 4, -8, -28 if small else -30), Qt.AlignLeft | Qt.AlignVCenter, self.value)
        p.setFont(P.font(12 if small else 13))
        p.setPen(QColor(ink if self.hot else "#D8D8D8"))
        p.drawText(r.adjusted(11, 0, -4, -8), Qt.AlignLeft | Qt.AlignBottom, self.title)


class Core(Tile):
    """The big tile: sound as bars, mirrored below like on a glossy table. It is used like the logo of the other design."""
    N = 25

    def __init__(self):
        super().__init__("")
        self.levels, self.mode, self.level, self.loud = [0.0] * self.N, "rest", 0.0, 0.0
        self.timer = QTimer(self, interval=33, timeout=self.step)

    def set_mode(self, mode):
        self.mode = mode

    def hear(self, level):
        self.level = level

    def showEvent(self, e):
        self.timer.start()

    def hideEvent(self, e):
        self.timer.stop()

    def step(self):
        t = time.time()
        self.loud = max(min(1, self.level), self.loud * 0.82) if self.mode == "listen" else 0.75 if self.mode == "talk" else 0.0
        for i in range(self.N):
            x = abs(i - self.N // 2) / (self.N / 2)
            shape = (1 - x * x) * (0.55 + 0.45 * math.sin(t * (7 + i % 5) + i * 1.9))
            want = 0.14 + 0.3 * max(0, math.sin(t * 5 - i * 0.45)) if self.mode == "think" else \
                0.05 + 0.03 * math.sin(t * 1.4 + i * 0.35) if self.mode == "rest" else 0.05 + self.loud * shape
            self.levels[i] += (max(0.02, want) - self.levels[i]) * 0.35
        self.update()

    def inside(self, p, r):
        base, top, w = r.top() + r.height() * (0.50 if r.height() < 150 else 0.60), r.height() * 0.44, (r.width() - 40) / self.N
        dull = self.mode == "rest"
        up, down = QLinearGradient(0, base - top, 0, base), QLinearGradient(0, base, 0, base + top * 0.45)
        up.setColorAt(0, QColor(P.mix(P.ACCENT, "#000000", 0.5) if dull else P.lighter(P.ACCENT)))
        up.setColorAt(1, QColor(P.mix(P.ACCENT, "#000000", 0.6) if dull else P.ACCENT))
        for at, a in ((0, 40 if dull else 95), (1, 0)):
            c = QColor(P.ACCENT)
            c.setAlpha(a)
            down.setColorAt(at, c)
        for i, v in enumerate(self.levels):
            x, h = r.left() + 20 + i * w, max(2.0, v * top)
            p.fillRect(QRectF(x, base - h, w * 0.62, h), up)
            p.fillRect(QRectF(x, base + 3, w * 0.62, h * 0.45), down)
        small = r.height() < 150
        p.setFont(P.font(20 if small else 22))
        p.setPen(QColor(P.TEXT))
        p.drawText(r.adjusted(12 if small else 18, 0, -10, -7 if small else -13), Qt.AlignLeft | Qt.AlignBottom, self.title)


class Floor(QWidget):
    """The faint reflection of the lowest tiles."""

    def __init__(self, tiles):
        super().__init__()
        self.tiles = tiles
        self.setFixedHeight(30)

    def paintEvent(self, e):
        pm = QPixmap(self.size())
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        for t in self.tiles:
            p.save()
            p.translate(t.x(), t.height() + 3)
            p.scale(1, -1)
            t.draw(p, QRectF(t.rect()))
            p.restore()
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(0, 0, 0, 70))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(pm.rect(), g)
        p.end()
        QPainter(self).drawPixmap(0, 0, pm)


class Tiles(QWidget):
    """All tiles. big: the full board next to the chat, else two rows above it."""

    def __init__(self, win):
        super().__init__()
        self.win, self.big = win, None
        self.core = Core()
        self.mic = Tile("mic", "mic", "Your microphone", lambda: win.toggle_mute())
        self.voice = Tile("voice on", "sound", "", win.toggle_sound)
        self.time = Tile("")
        self.new = Tile("new chat", "new", "It forgets what you talked about, but keeps what it learned", win.new_chat)
        self.learned = Tile("learned", None, "Things it learned: ways that worked, facts and lessons from mistakes")
        self.gear = Tile("settings", "settings", "Settings", win.open_settings)
        self.stop = Tile("stop", "stop", "Stop the task", win.stop)
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setSpacing(8)
        self.floor = Floor([])

    def arrange(self, big, width):
        """Puts the tiles where they fit."""
        if big != self.big:
            self.big = big
            for t in (self.core, self.mic, self.voice, self.time, self.new, self.learned, self.gear, self.stop, self.floor):
                self.g.removeWidget(t)
            places = ((self.core, 0, 0, 2, 2), (self.mic, 0, 2, 1, 1), (self.voice, 1, 2, 1, 1), (self.time, 2, 0, 1, 2), (self.new, 2, 2, 1, 1),
                      (self.learned, 3, 0, 1, 1), (self.gear, 3, 1, 1, 1), (self.stop, 3, 2, 1, 1), (self.floor, 4, 0, 1, 3)) if big else \
                ((self.core, 0, 0, 1, 2), (self.mic, 0, 2, 1, 1), (self.voice, 0, 3, 1, 1), (self.learned, 1, 0, 1, 1), (self.new, 1, 1, 1, 1),
                 (self.gear, 1, 2, 1, 1), (self.stop, 1, 3, 1, 1), (self.floor, 2, 0, 1, 4))
            for t, *at in places:
                self.g.addWidget(t, *at)
            self.time.setVisible(big)
            self.floor.tiles = [self.learned, self.gear, self.stop] if big else [self.learned, self.new, self.gear, self.stop]
            self.floor.setFixedHeight(30 if big else 16)
        n, high = (3, 114) if big else (4, 84)
        one = 118 if big else max(70, (width - 24) // 4)
        for i in range(4):
            self.g.setColumnMinimumWidth(i, one if i < n else 0)
            self.g.setColumnStretch(i, 1 if i < n else 0)
            self.g.setRowMinimumHeight(i, high + 4 if big else high if i < 2 else 0)
        for t in (self.core, self.mic, self.voice, self.time, self.new, self.learned, self.gear, self.stop):
            t.setMinimumSize(10, 10)
            t.setSizePolicy(t.sizePolicy().Policy.Ignored, t.sizePolicy().Policy.Ignored)
        self.setFixedSize(n * one + (n - 1) * 8, (4 * 118 + 24 + 38) if big else 2 * 84 + 8 + 24)

    def refresh(self, text, mode):
        """Shows what the app is doing."""
        w, now = self.win, datetime.now()
        self.core.set_mode(mode)
        self.core.title = {"talk": "talking", "think": "working" if w.busy else "thinking", "listen": "waiting" if w.asking else "listening", "rest": "resting"}[mode]
        off, on = not w.stream, bool(w.stream) and not w.muted
        changed = [self.mic.put("set up mic" if off else "mic on" if on else "mic off", icon="mic" if on or off else "mic_off", hot=bool(w.stream) and w.muted),
                   self.voice.put("voice on" if w.cfg["speak"] else "voice off", icon="sound" if w.cfg["speak"] else "sound_off", hot=not w.cfg["speak"],
                                  tip="Talks out loud. Press to silence it" if w.cfg["speak"] else "Silent. Press to let it talk"),
                   self.time.put(now.strftime("%A, %B %d").replace(" 0", " ").lower(), now.strftime("%I:%M %p").lstrip("0")),
                   self.stop.put(hot=w.busy or w.talking), self.gear.put(hot=w.pages.currentWidget() is w.settings),
                   self.learned.put(value=str(w.app.learned.count()) if w.app else "-")]
        if any(changed):
            self.floor.update()
