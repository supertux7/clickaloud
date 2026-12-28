"""The looks: colors, fonts, the logo, icons, switches and buttons."""
import math, os, time
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPainterPathStroker, QPen,
                           QPixmap, QPolygonF)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import keys

BG, SURF, RAISED, LINE = "#10162A", "#192143", "#232D57", "#2E3A6B"
TEXT, DIM, YELLOW, INK = "#F1F3FB", "#9DA8CC", "#FFD84D", "#1A1A24"
MINE, RED, ASK = "#2F4088", "#FF6B72", "#37341F"
HERE = Path(__file__).resolve().parent

STYLE = f"""
* {{ color: {TEXT}; outline: none; }}
QWidget#root, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; border: none; }}
QMenu {{ background: {SURF}; border: 1px solid {LINE}; padding: 5px; }} QMenu::item {{ padding: 7px 26px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {RAISED}; }} QMenu::item:disabled {{ color: {DIM}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 5px 8px; }}
QToolTip {{ background: {RAISED}; border: 1px solid {LINE}; padding: 5px 8px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 3px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: #41508C; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }} QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QTextEdit, QLineEdit {{ background: transparent; border: none; selection-background-color: {YELLOW}; selection-color: {INK}; }}
QFrame#card {{ background: {SURF}; border-radius: 16px; }}
QFrame#ask {{ background: {ASK}; border-radius: 16px; }}
QFrame#mine {{ background: {MINE}; border-radius: 16px; border-bottom-right-radius: 5px; }}
QFrame#composer {{ background: {SURF}; border: 1px solid {LINE}; border-radius: 22px; }}
QFrame#composer[focus="true"] {{ border-color: #5B6CB4; }}
QFrame#field {{ background: {BG}; border: 1px solid {LINE}; border-radius: 10px; }}
QFrame#choice {{ background: {SURF}; border: 1px solid {LINE}; border-radius: 16px; }}
QFrame#choice[on="true"] {{ background: {RAISED}; border: 2px solid {YELLOW}; }}
QFrame#choice:hover {{ background: {RAISED}; border-color: #5B6CB4; }}
QPushButton {{ background: {RAISED}; border: none; border-radius: 11px; padding: 9px 16px; }}
QPushButton:hover {{ background: {LINE}; }} QPushButton:pressed {{ background: {SURF}; }}
QPushButton:focus {{ border: 1px solid {YELLOW}; }}
QPushButton:disabled {{ color: {DIM}; }}
QPushButton[look="main"] {{ background: {YELLOW}; color: {INK}; }}
QPushButton[look="main"]:hover {{ background: #FFE27A; }}
QPushButton[look="chip"] {{ background: transparent; border: 1px solid {LINE}; border-radius: 17px; padding: 8px 15px; }}
QPushButton[look="chip"]:hover {{ background: {SURF}; border-color: #5B6CB4; }}
QPushButton[look="tab"] {{ background: transparent; color: {DIM}; border-radius: 9px; padding: 7px 10px; }}
QPushButton[look="tab"]:hover {{ background: {SURF}; color: {TEXT}; }}
QPushButton[look="tab"][on="true"] {{ background: {RAISED}; color: {TEXT}; }}
QPushButton[look="yolo"] {{ background: {RED}; color: {INK}; border-radius: 8px; padding: 4px 8px; }}
QPushButton[look="yolo"]:hover {{ background: #FF8A8F; }}
QPushButton[look="link"] {{ background: transparent; color: {DIM}; padding: 6px 0; text-align: left; }}
QPushButton[look="link"]:hover {{ color: {TEXT}; }}
"""


def load_fonts():
    for f in (HERE / "look").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))


def font(px, kind="Text"):
    """kind: Text, Medium, Semi or Bold. Letters it does not have come from Windows."""
    f = QFont(f"VB {kind}")
    f.setPixelSize(px)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


# ---- the logo: a pointer with a sound wave cut out of it ----
def pointer():
    points = [(0, 0), (0, 78), (22, 56), (56, 54)]
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(20 + x * 1.12, 7 + y * 1.12) for x, y in points]))
    p.closeSubpath()
    pen = QPainterPathStroker()
    pen.setWidth(18)
    pen.setJoinStyle(Qt.RoundJoin)
    return p.united(pen.createStroke(p)).simplified()


POINTER = pointer()
BARS = ((32, 54, 25, 44), (45, 54, 18, 32), (58, 56, 10, 17))       # x, middle, height at rest, most


def draw_logo(p, box, color, moves=(0, 0, 0)):
    """moves: how far each bar is stretched, 0 (at rest) to 1. Below 20 pixels the bars would only be dirt."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(box.topLeft())
    b = POINTER.boundingRect()                  # the whole pointer, centered in the box
    p.scale(box.width() / b.height() * 0.98, box.height() / b.height() * 0.98)
    p.translate(-b.left() + b.height() * 0.51 - b.width() / 2, -b.top() + b.height() * 0.01)
    shape = POINTER
    if box.width() >= 13:
        cut = QPainterPath()
        wide = 8.5 if box.width() > 24 else 9.5
        for (x, mid, rest, most), m in zip(BARS, moves):
            h = rest + (most - rest) * max(-0.6, min(1, m))
            cut.addRoundedRect(QRectF(x - wide / 2, mid - h / 2, wide, h), wide / 2, wide / 2)
        shape = POINTER.subtracted(cut)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(shape)
    p.restore()


def tile(px):
    """The app icon: the logo on a yellow tile."""
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(YELLOW))
    p.drawRoundedRect(QRectF(0, 0, px, px), px * 0.24, px * 0.24)
    s = px * (0.62 if px > 24 else 0.7)
    draw_logo(p, QRectF((px - s) / 2 + px * 0.03, (px - s) / 2, s, s), INK)
    p.end()
    return pm


def tray_icon(dot=None):
    """The small icon next to the clock. The dot shows that the microphone is off, or that it waits for you."""
    icon = QIcon()
    for px in (16, 20, 24, 32, 48):
        pm = tile(px)
        if dot:
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(INK), max(1.0, px / 16)))
            p.setBrush(QColor(dot))
            s = px * 0.5
            p.drawEllipse(QRectF(px - s - 0.5, px - s - 0.5, s, s))
            p.end()
        icon.addPixmap(pm)
    return icon


def app_icon():
    icon = QIcon()
    for px in (16, 20, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(tile(px))
    return icon


class Logo(QWidget):
    """The living logo. Its bars follow your voice, ripple while it thinks, and rest otherwise."""

    def __init__(self, px, color=YELLOW, parent=None):
        super().__init__(parent)
        self.setFixedSize(px, px)
        self.color, self.mode, self.level, self.moves = color, "rest", 0.0, [0.0, 0.0, 0.0]
        self.timer = QTimer(self, interval=33, timeout=self.tick)

    def set_mode(self, mode):
        """rest, listen, think or talk"""
        self.mode = mode
        self.wake()

    def hear(self, level):
        self.level = level
        if self.mode == "listen" and level > 0.04:
            self.wake()

    def wake(self):
        if not self.timer.isActive() and self.isVisible():
            self.timer.start()

    def showEvent(self, e):
        self.wake()

    def tick(self):
        t = time.time()
        if self.mode == "listen":
            goal = [min(1, self.level * g) for g in (1.0, 1.3, 0.9)]
        elif self.mode == "think":
            goal = [0.5 * math.sin(t * 5.2 - i * 0.95) for i in range(3)]
        elif self.mode == "talk":
            goal = [0.45 + 0.45 * math.sin(t * (9 + 2.3 * i) + i * 2) for i in range(3)]
        else:
            goal = [0, 0, 0]
        self.moves = [m + (g - m) * (0.45 if g > m else 0.22) for m, g in zip(self.moves, goal)]
        self.update()
        if not self.isVisible() or self.mode in ("rest", "listen") and max(map(abs, self.moves)) < 0.01 and max(goal) < 0.01:
            self.timer.stop()

    def paintEvent(self, e):
        p = QPainter(self)
        draw_logo(p, QRectF(self.rect()), self.color, self.moves)


# ---- icons, drawn on a 24 by 24 grid ----
ICONS = {
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    "mic_off": '<path d="M9 9.5V11a3 3 0 0 0 5 2.2M15 10.5V6a3 3 0 0 0-5.8-1M5.5 11a6.5 6.5 0 0 0 10.4 5.2M18.5 11a6.5 6.5 0 0 1-.6 2.7M12 17.5V21M4 4l16 16"/>',
    "sound": '<path d="M4 9.5v5h3.5L12.5 19V5L7.500 9.5H4z"/><path d="M16 9a4.500 4.500 0 0 1 0 6M18.700 6.500a8 8 0 0 1 0 11"/>',
    "sound_off": '<path d="M4 9.5v5h3.5L12.5 19V5L7.500 9.5H4z"/><path d="M16.500 9.700l4.600 4.600M21.100 9.700l-4.600 4.600"/>',
    "settings": '<path d="M4 7.500h9M18.500 7.500H20M4 16.500h1.500M11 16.500h9"/><circle cx="15.700" cy="7.500" r="2.600"/><circle cx="8.200" cy="16.500" r="2.600"/>',
    "new": '<path d="M12 5.500v13M5.500 12h13"/>',
    "send": '<path d="M12 19V5.500M6 11.500l6-6 6 6"/>',
    "stop": '<rect x="7.500" y="7.500" width="9" height="9" rx="1.800" fill="COLOR"/>',
    "hide": '<path d="M6 7.500l6 6 6-6M5.500 18.500h13"/>',
    "back": '<path d="M14.500 5.500L8 12l6.500 6.500"/>',
}


def icon_pixmap(name, px, color, ratio=1.0):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.9" '
           f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name].replace("COLOR", color)}</svg>')
    pm = QPixmap(round(px * ratio), round(px * ratio))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


class IconButton(QAbstractButton):
    """A round button with one icon."""

    def __init__(self, name, tip, press, px=38, color=DIM, back=None, parent=None):
        super().__init__(parent)
        self.setFixedSize(px, px)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(press)
        self.set(name, tip, color, back)

    def set(self, name, tip, color=DIM, back=None):
        self.name, self.color, self.back = name, color, back
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.update()

    def sizeHint(self):
        return QSize(self.width(), self.height())

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        over = self.underMouse()
        back = QColor(self.back) if self.back else QColor(RAISED if over else "#00000000")
        if self.back and over:
            back = back.lighter(112)
        if self.isDown():
            back = back.darker(115)
        p.setBrush(back)
        p.drawEllipse(self.rect())
        if self.hasFocus():
            p.setPen(QColor(YELLOW))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(self.rect().adjusted(1, 1, -2, -2))
        s = 20
        color = TEXT if over and not self.back and self.color == DIM else self.color
        p.drawPixmap(QPointF((self.width() - s) / 2, (self.height() - s) / 2),
                     icon_pixmap(self.name, s, color, self.devicePixelRatioF()))


class Switch(QAbstractButton):
    def __init__(self, on, change, name, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(44, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name)
        self.at = 1.0 if on else 0.0
        self.timer = QTimer(self, interval=16, timeout=self.slide)
        self.toggled.connect(lambda v: (self.timer.start(), change(v)))

    def slide(self):
        goal = 1.0 if self.isChecked() else 0.0
        self.at += (goal - self.at) * 0.35
        if abs(goal - self.at) < 0.02:
            self.at = goal
            self.timer.stop()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        off, on = QColor(LINE), QColor(YELLOW)
        mix = QColor(*(round(a + (b - a) * self.at) for a, b in zip(off.getRgb()[:3], on.getRgb()[:3])))
        p.setPen(QColor(TEXT) if self.hasFocus() else Qt.NoPen)
        p.setBrush(mix)
        p.drawRoundedRect(QRectF(1, 1, 42, 24), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(INK) if self.at > 0.5 else QColor(TEXT))
        p.drawEllipse(QRectF(4 + 18 * self.at, 4, 18, 18))


class Words(QLabel):
    """Text that wraps and can be selected."""

    def __init__(self, text="", px=14, kind="Text", color=TEXT, select=False, parent=None):
        super().__init__(text, parent)
        self.setFont(font(px, kind))
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setStyleSheet(f"color: {color}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        if select:
            self.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.setCursor(Qt.IBeamCursor)

    def fit(self, most):
        """As narrow as the text allows, for the bubbles."""
        r = self.fontMetrics().boundingRect(0, 0, most, 100000, Qt.TextWordWrap, self.text())
        self.setFixedWidth(min(most, r.width() + 3))


def button(text, press, look="", px=14):
    b = QPushButton(text)
    b.setFont(font(px, "Semi" if look != "link" else "Medium"))
    b.setProperty("look", look)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: press())
    return b


class KeyBox(QPushButton):
    """Click it, then press the new keys. Esc leaves it as it was, Backspace removes the shortcut."""
    listening = Signal(bool)

    def __init__(self, text, name, change):
        super().__init__()
        self.combo, self.change, self.wait = text, change, False
        self.setFont(font(13, "Medium"))
        self.setMinimumWidth(128)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name)
        self.clicked.connect(lambda: self.listen(True))
        self.draw()

    def draw(self):
        self.setText("Press the keys" if self.wait else self.combo or "None")

    def listen(self, on):
        if on != self.wait:
            self.wait = on
            self.draw()
            self.listening.emit(on)

    def event(self, e):
        if self.wait and e.type() == QEvent.ShortcutOverride:
            e.accept()
            return True
        if self.wait and e.type() == QEvent.KeyPress:           # here, because Tab never gets to keyPressEvent
            self.pressed_key(e)
            return True
        return super().event(e)

    def pressed_key(self, e):
        k, m = e.key(), e.modifiers()
        if e.isAutoRepeat() or k in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_AltGr, Qt.Key_Shift, Qt.Key_Meta):
            return
        mods = sum(b for q, b in ((Qt.ControlModifier, 2), (Qt.AltModifier, 1), (Qt.ShiftModifier, 4), (Qt.MetaModifier, 8)) if m & q)
        if not mods and k in (Qt.Key_Escape, Qt.Key_Backspace):
            self.listen(False)
            if k == Qt.Key_Backspace:
                self.change("")
            return
        vk = e.nativeVirtualKey() if os.name == "nt" else 111 + k - Qt.Key_F1 + 1 if Qt.Key_F1 <= k <= Qt.Key_F24 else int(k)
        why = keys.problem(mods, vk)
        self.listen(False)
        self.change(None if why else keys.write(mods, vk), why)

    def focusOutEvent(self, e):
        self.listen(False)
        super().focusOutEvent(e)


def column(parent=None, margins=(0, 0, 0, 0), gap=8):
    v = QVBoxLayout(parent) if parent is not None else QVBoxLayout()
    v.setContentsMargins(*margins)
    v.setSpacing(gap)
    return v


def row(parent=None, margins=(0, 0, 0, 0), gap=8):
    h = QHBoxLayout(parent) if parent is not None else QHBoxLayout()
    h.setContentsMargins(*margins)
    h.setSpacing(gap)
    return h


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class Bar(QWidget):
    """How far a download is. None means it does not know, then a light runs through it."""

    def __init__(self):
        super().__init__()
        self.part, self.shown = None, 0.0
        self.setFixedHeight(10)
        self.timer = QTimer(self, interval=33, timeout=self.update)
        self.timer.start()

    def set(self, part):
        self.part = part

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        r = QRectF(self.rect())
        p.setBrush(QColor(BG))
        p.drawRoundedRect(r, 5, 5)
        p.setBrush(QColor(YELLOW))
        if self.part is None:
            x = (time.time() * 0.55) % 1.35 - 0.35
            path = QPainterPath()
            path.addRoundedRect(r, 5, 5)
            p.setClipPath(path)
            p.drawRoundedRect(QRectF(r.width() * x, 0, r.width() * 0.35, r.height()), 5, 5)
        else:
            self.shown += (self.part - self.shown) * 0.15
            p.drawRoundedRect(QRectF(0, 0, max(10.0, r.width() * min(1, self.shown)), r.height()), 5, 5)


class Choice(QFrame):
    """A big card you can press."""
    pressed = Signal()

    def __init__(self, title, text, on=False):
        super().__init__()
        self.setObjectName("choice")
        self.setProperty("on", on)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(title)
        v = column(self, (18, 15, 18, 16), 4)
        v.addWidget(Words(title, 16, "Semi"))
        v.addWidget(Words(text, 13, color=DIM))

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()):
            self.pressed.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Space):
            self.pressed.emit()
