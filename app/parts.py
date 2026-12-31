"""The looks: colors, fonts, the logo, icons, switches and buttons."""
import html, math, os, re, time
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QPainter, QPainterPath, QPainterPathStroker, QPen,
                           QPixmap, QPolygonF)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

import keys

HERE = Path(__file__).resolve().parent

# Two designs. "soft" is round and blue, "metro" is black with flat tiles. Everything asks for its colors here at the moment it is drawn,
# so the design and the accent color can change while the app runs.
SOFT = dict(BG="#10162A", SURF="#192143", RAISED="#232D57", LINE="#2E3A6B", EDGE="#5B6CB4", TEXT="#F1F3FB", DIM="#9DA8CC", MINE="#2F4088", ASK="#37341F",
            DONE="#6B79AE", START="#FFD84D")
FLAT = dict(BG="#000000", SURF="#171717", RAISED="#262626", LINE="#3A3A3A", EDGE="#6A6A6A", TEXT="#F4F4F4", DIM="#9A9A9A", MINE="#242424", ASK="#1A0A0D",
            DONE="#6A6A6A", START="#E5142B")
RED, BAD = "#FF6B72", "#FF9CA1"
COLORS = [("Red", "#E5142B"), ("Orange", "#F26B1D"), ("Yellow", "#FFD84D"), ("Green", "#35B855"), ("Teal", "#14B0A2"), ("Blue", "#2F7BFF"), ("Purple", "#8E5BFF"),
          ("Pink", "#FF4FA0")]
BREAK = "\u200b"                                # invisible, a line may end here
METRO, BG, SURF, RAISED, LINE, EDGE, TEXT, DIM, MINE, ASK, DONE, START = False, *[""] * 11       # set_look fills these


def bright(color):
    """0 (black) to 1 (white), the way eyes see it."""
    c = [x / 12.92 if x <= 0.04 else ((x + 0.055) / 1.055) ** 2.4 for x in QColor(color).getRgbF()[:3]]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def mix(a, b, part):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * part) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def lighter(color):
    return mix(color, "#FFFFFF", 0.22)


def set_look(metro, accent=""):
    """accent: "#RRGGBB", or "" for the color the design comes with. A very dark one gets lighter, so it can still be seen."""
    global METRO, ACCENT, INK, SOFT_ACCENT, STYLE
    METRO = bool(metro)
    look = FLAT if METRO else SOFT
    globals().update(look)
    accent = QColor(accent if QColor(accent).isValid() else START).name()
    while (bright(accent) + 0.05) / (bright(BG) + 0.05) < 2.6:
        accent = mix(accent, "#FFFFFF", 0.12)
    ACCENT, INK = accent, "#1A1A24" if bright(accent) > 0.3 else "#FFFFFF"          # INK: the text on the accent color
    if METRO:
        globals()["ASK"] = mix("#000000", accent, 0.12)
    SOFT_ACCENT = accent                        # for text: always easy to read
    while (bright(SOFT_ACCENT) + 0.05) / (bright(BG) + 0.05) < 5:
        SOFT_ACCENT = mix(SOFT_ACCENT, "#FFFFFF", 0.12)
    STYLE = metro_style() if METRO else soft_style()


def round_(px):
    """The corners. The flat design has none."""
    return 0 if METRO else px


def say(text):
    """Titles and buttons are lowercase in the flat design."""
    return text.lower() if METRO else text


def box_style(padding="6px 8px"):
    """For the places to type in."""
    return f"background: {'#0B0B0B' if METRO else BG}; border: {2 if METRO else 1}px solid {LINE}; border-radius: {round_(10)}px; padding: {padding};"


def pick_style():
    return (f"QComboBox {{ background: {RAISED}; border: none; border-radius: {round_(10)}px; padding: 7px 12px; }}"
            "QComboBox::drop-down { border: none; width: 26px; }"
            f"QComboBox::down-arrow {{ image: url({(HERE / 'look' / 'down.png').as_posix()}); width: 12px; }}"
            f"QComboBox QAbstractItemView {{ background: {RAISED}; selection-background-color: {ACCENT if METRO else LINE}; }}")


def soft_style():
    return f"""
* {{ color: {TEXT}; outline: none; }}
QWidget#root, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; border: none; }}
QMenu {{ background: {SURF}; border: 1px solid {LINE}; padding: 5px; }} QMenu::item {{ padding: 7px 26px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {RAISED}; }} QMenu::item:disabled {{ color: {DIM}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 5px 8px; }}
QToolTip {{ background: {RAISED}; border: 1px solid {LINE}; padding: 5px 8px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 3px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: {EDGE}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }} QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QTextEdit, QLineEdit {{ background: transparent; border: none; selection-background-color: {ACCENT}; selection-color: {INK}; }}
QFrame#card {{ background: {SURF}; border-radius: 16px; }}
QFrame#ask {{ background: {ASK}; border-radius: 16px; }}
QFrame#asked {{ background: transparent; border: none; }}
QPushButton[look="pick"] {{ background: {RAISED}; border-radius: 11px; padding: 9px 14px; text-align: left; }}
QPushButton[look="pick"]:hover {{ background: {ACCENT}; color: {INK}; }}
QFrame#mine {{ background: {MINE}; border-radius: 16px; border-bottom-right-radius: 5px; }}
QFrame#composer {{ background: {SURF}; border: 1px solid {LINE}; border-radius: 22px; }}
QFrame#composer[focus="true"] {{ border-color: {EDGE}; }}
QFrame#field {{ background: {BG}; border: 1px solid {LINE}; border-radius: 10px; }}
QFrame#choice {{ background: {SURF}; border: 1px solid {LINE}; border-radius: 16px; }}
QFrame#choice[on="true"] {{ background: {RAISED}; border: 2px solid {ACCENT}; }}
QFrame#choice:hover {{ background: {RAISED}; border-color: {EDGE}; }}
QPushButton {{ background: {RAISED}; border: none; border-radius: 11px; padding: 9px 16px; }}
QPushButton:hover {{ background: {LINE}; }} QPushButton:pressed {{ background: {SURF}; }}
QPushButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton:disabled {{ color: {DIM}; }}
QPushButton[look="main"] {{ background: {ACCENT}; color: {INK}; }}
QPushButton[look="main"]:hover {{ background: {lighter(ACCENT)}; }}
QPushButton[look="chip"] {{ background: transparent; border: 1px solid {LINE}; border-radius: 17px; padding: 8px 15px; }}
QPushButton[look="chip"]:hover {{ background: {SURF}; border-color: {EDGE}; }}
QPushButton[look="tab"] {{ background: transparent; color: {DIM}; border-radius: 9px; padding: 7px 10px; }}
QPushButton[look="tab"]:hover {{ background: {SURF}; color: {TEXT}; }}
QPushButton[look="tab"][on="true"] {{ background: {RAISED}; color: {TEXT}; }}
QPushButton[look="yolo"] {{ background: {RED}; color: #1A1A24; border-radius: 8px; padding: 4px 8px; }}
QPushButton[look="yolo"]:hover {{ background: {lighter(RED)}; }}
QPushButton[look="link"] {{ background: transparent; color: {DIM}; padding: 6px 0; text-align: left; }}
QPushButton[look="link"]:hover {{ color: {TEXT}; }}
"""


def metro_style():
    shine = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #202020, stop:0.5 #171717, stop:1 #121212)"
    return f"""
* {{ color: {TEXT}; outline: none; }}
QWidget#root, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; border: none; }}
QMenu {{ background: #1A1A1A; border: 1px solid {LINE}; }} QMenu::item {{ padding: 8px 28px 8px 16px; }}
QMenu::item:selected {{ background: {ACCENT}; color: {INK}; }} QMenu::item:disabled {{ color: {EDGE}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 0; }}
QToolTip {{ background: #1E1E1E; border: 1px solid {LINE}; padding: 4px 7px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }} QScrollBar::handle:vertical {{ background: {LINE}; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }} QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QTextEdit, QLineEdit {{ background: transparent; border: none; selection-background-color: {ACCENT}; selection-color: {INK}; }}
QFrame#card {{ background: {shine}; border: none; border-top: 1px solid #343434; }}
QFrame#ask {{ background: {ASK}; border: 2px solid {ACCENT}; }}
QFrame#asked {{ background: transparent; border: none; }}
QPushButton[look="pick"] {{ background: {RAISED}; padding: 8px 12px; text-align: left; }}
QPushButton[look="pick"]:hover {{ background: {ACCENT}; color: {INK}; border-color: {ACCENT}; }}
QFrame#mine {{ background: {MINE}; }}
QFrame#composer {{ background: {SURF}; border: 2px solid {LINE}; }}
QFrame#composer[focus="true"] {{ border-color: {ACCENT}; background: #0B0B0B; }}
QFrame#choice {{ background: {shine}; border: 2px solid #262626; }}
QFrame#choice[on="true"] {{ border-color: {ACCENT}; }}
QFrame#choice:hover {{ border-color: {EDGE}; }}
QPushButton {{ background: {RAISED}; border: 2px solid transparent; padding: 8px 15px; }}
QPushButton:hover {{ border-color: {EDGE}; }} QPushButton:pressed {{ background: {ACCENT}; color: {INK}; }}
QPushButton:focus {{ border-color: {TEXT}; }}
QPushButton:disabled {{ color: {EDGE}; }}
QPushButton[look="main"] {{ background: {ACCENT}; color: {INK}; }}
QPushButton[look="chip"] {{ background: {SURF}; padding: 9px 14px; }}
QPushButton[look="chip"]:hover {{ border-color: {ACCENT}; }}
QPushButton[look="tab"] {{ background: transparent; color: {EDGE}; padding: 4px 5px; border: none; }}
QPushButton[look="tab"]:hover {{ color: {TEXT}; }}
QPushButton[look="tab"][on="true"] {{ color: {SOFT_ACCENT}; border-bottom: 2px solid {ACCENT}; }}
QPushButton[look="yolo"] {{ background: {ACCENT}; color: {INK}; padding: 4px 9px; }}
QPushButton[look="link"] {{ background: transparent; color: {DIM}; padding: 6px 0; text-align: left; border: none; }}
QPushButton[look="link"]:hover {{ color: {SOFT_ACCENT}; }}
"""


def load_fonts():
    for f in (HERE / "look").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))


def font(px, kind="Text"):
    """kind: Text, Medium, Semi or Bold. Letters it does not have come from Windows."""
    if METRO:
        f = QFont(["Segoe UI Variable Display" if px > 19 else "Segoe UI", "Segoe UI", "Open Sans"])
        f.setPixelSize(px)
        f.setWeight(QFont.Weight(300 if px > 19 else {"Text": 400, "Medium": 400, "Semi": 600, "Bold": 600}[kind]))
        return f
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
    """The app icon: the logo on a tile in the accent color."""
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(QRectF(0, 0, px, px), round_(px * 0.24), round_(px * 0.24))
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
            p.setPen(QPen(QColor("#1A1A24"), max(1.0, px / 16)))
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

    def __init__(self, px, color="", parent=None):
        super().__init__(parent)
        self.setFixedSize(px, px)
        self.color, self.mode, self.level, self.moves = color or ACCENT, "rest", 0.0, [0.0, 0.0, 0.0]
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


def icon_pixmap(name, px, color, ratio=1.0, thick=1.9):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{thick}" '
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

    def __init__(self, name, tip, press, px=38, color="", back=None, parent=None):
        super().__init__(parent)
        self.setFixedSize(px, px)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(press)
        self.set(name, tip, color, back)

    def set(self, name, tip, color="", back=None):
        self.name, self.color, self.back = name, color or DIM, back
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
        p.drawRect(self.rect()) if METRO else p.drawEllipse(self.rect())
        if self.hasFocus():
            p.setPen(QColor(ACCENT))
            p.setBrush(Qt.NoBrush)
            (p.drawRect if METRO else p.drawEllipse)(self.rect().adjusted(1, 1, -2, -2))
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
        now = QColor(mix(LINE, ACCENT, self.at))
        if METRO:                               # a frame, a filled bar and a white block, like the old switches
            p.fillRect(self.rect(), QColor(TEXT if self.hasFocus() else EDGE))
            p.fillRect(self.rect().adjusted(2, 2, -2, -2), QColor(BG))
            p.fillRect(self.rect().adjusted(4, 4, -4, -4), now)
            p.fillRect(QRectF((self.width() - 12) * self.at, 0, 12, self.height()), QColor("#FFFFFF"))
            return
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(TEXT) if self.hasFocus() else Qt.NoPen)
        p.setBrush(now)
        p.drawRoundedRect(QRectF(1, 1, 42, 24), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(INK) if self.at > 0.5 else QColor(TEXT))
        p.drawEllipse(QRectF(4 + 18 * self.at, 4, 18, 18))


def pretty(text):
    """The few marks AIs like to write, as real formatting: **bold**, `code`, lists and headings. '' if there are none."""
    if not re.search(r"\*\*\S|`[^`\n]+`|(?m:^\s*(?:[-*\u2022]|\d+[.)])\s+\S)|(?m:^#{1,4} \S)", text):
        return ""
    out = []
    for line in html.escape(text, quote=False).splitlines():
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        line = re.sub(r"`([^`]+)`", r"<span style='font-family: Consolas, monospace'>\1</span>", line)
        item = re.match(r"(\s*)([-*\u2022]|\d+[.)])\s+(.*)", line)
        head = re.match(r"#{1,4} (.*)", line)
        if item:
            mark = "\u2022" if item[2] in "-*\u2022" else item[2]
            out.append(f"<table cellspacing='0' cellpadding='0' style='margin-top: 3px'><tr><td width='{18 + 10 * min(3, len(item[1]) // 2)}'>{mark}</td><td>{item[3]}</td></tr></table>")
        else:
            out.append(f"<div style='margin-top: 3px'><b>{head[1]}</b></div>" if head else f"<div>{line or '&nbsp;'}</div>")
    return "".join(out)


def breakable(text, metrics, most):
    """Long addresses and paths have no spaces, so they get invisible places where a line may end."""
    def cut(m):
        word, out, line = m[0], "", ""
        if metrics.horizontalAdvance(word) <= most:
            return word
        for c in word:
            if line and metrics.horizontalAdvance(line + c) > most:
                out, line = out + line + BREAK, ""
            line += c
        return out + line
    return re.sub(r"\S+", cut, text.replace(BREAK, ""))


def loose(text):
    """The same for texts that fill the whole width: a word that is very long may end anywhere."""
    return re.sub(r"[^\s*`]{29,}", lambda m: BREAK.join(m[0][i:i + 6] for i in range(0, len(m[0]), 6)), text)


def clean_copy():
    """Without those places when the text is copied."""
    c = QGuiApplication.clipboard()
    if c.ownsClipboard() and BREAK in c.text():
        c.setText(c.text().replace(BREAK, ""))


class Words(QLabel):
    """Text that wraps and can be selected."""

    def __init__(self, text="", px=14, kind="Text", color="", select=False, parent=None):
        super().__init__(text, parent)
        self.setFont(font(px, kind))
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setStyleSheet(f"color: {color or TEXT}; background: transparent;")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        if select:
            self.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.setCursor(Qt.IBeamCursor)

    def rich(self):
        """Shows **bold**, lists and so on as they are meant."""
        good = pretty(self.text())
        if good:
            self.setTextFormat(Qt.RichText)
            self.setText(good)
        return self

    def fit(self, most):
        """As narrow as the text allows, for the bubbles. Asks the label itself how high it gets, so no word is ever cut off."""
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self.setText(breakable(self.text(), self.fontMetrics(), most - 6))
        high = self.heightForWidth(most)
        words = re.split(rf"[\s{BREAK}]+", self.text())
        least, wide = min(most, max(math.ceil(self.fontMetrics().horizontalAdvance(x)) for x in words) + 2), most       # one word alone does not get higher, it gets cut
        while least < wide:
            half = (least + wide) // 2
            least, wide = (least, half) if self.heightForWidth(half) <= high else (half + 1, wide)
        wide = min(most, wide + 2)
        self.setFixedSize(wide, max(high, self.heightForWidth(wide)))


def button(text, press, look="", px=14):
    b = QPushButton(say(text))
    b.setFont(font(px, "Semi" if look != "link" and not METRO else "Medium"))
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
        self.setText(say("Press the keys") if self.wait else self.combo or say("None"))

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
        p.setBrush(QColor(LINE if METRO else BG))
        p.drawRoundedRect(r, round_(5), round_(5))
        p.setBrush(QColor(ACCENT))
        if self.part is None:
            x = (time.time() * 0.55) % 1.35 - 0.35
            path = QPainterPath()
            path.addRoundedRect(r, round_(5), round_(5))
            p.setClipPath(path)
            p.drawRoundedRect(QRectF(r.width() * x, 0, r.width() * 0.35, r.height()), round_(5), round_(5))
        else:
            self.shown += (self.part - self.shown) * 0.15
            p.drawRoundedRect(QRectF(0, 0, max(10.0, r.width() * min(1, self.shown)), r.height()), round_(5), round_(5))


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


class Swatch(QAbstractButton):
    """One accent color to pick."""

    def __init__(self, name, color, on, press):
        super().__init__()
        self.color, self.on = color, on
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(name)
        self.setAccessibleName(name + (", in use" if on else ""))
        self.clicked.connect(lambda: press(color))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ring = self.on or self.underMouse() or self.hasFocus()
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        p.setPen(QPen(QColor(TEXT if self.on or self.hasFocus() else EDGE), 2) if ring else Qt.NoPen)
        p.setBrush(Qt.NoBrush)
        draw = p.drawRect if METRO else p.drawEllipse
        draw(r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color))
        draw(r.adjusted(3.5, 3.5, -3.5, -3.5))

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()


set_look(False)
