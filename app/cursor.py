"""The AI's own pointer. It is only a picture on top of everything: it never moves your mouse and clicks go through it."""
import ctypes, math, os, queue, random, threading, time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

BOX, TIP = 260, 130                             # the picture, with the tip of the pointer in the middle
RED = QColor("#FF1F38")
BODY = ("#FF4B5F", "#EE1530", "#9C0A1C")           # light, middle and dark of the pointer
SHAPE = [(0, 0), (0, 23.5), (5.9, 18.2), (9.9, 27), (14.2, 25.1), (10.4, 16.7), (18.2, 16.3)]


def red(a, light=0):
    return QColor(min(255, RED.red() + light), min(255, RED.green() + light), min(255, RED.blue() + light), max(0, min(255, int(a))))


def paint(color):
    """Another color for the whole pointer."""
    global RED, BODY
    RED = QColor(color)
    BODY = (RED.lighter(125).name(), RED.name(), RED.darker(170).name())


def rounded(points, r):
    """A polygon with soft corners."""
    path, n = QPainterPath(), len(points)
    for i, p in enumerate(points):
        a, b = points[i - 1], points[(i + 1) % n]

        def near(q):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            k = min(r, d / 2) / d
            return QPointF(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)
        path.lineTo(near(a)) if i else path.moveTo(near(a))
        path.quadTo(QPointF(*p), near(b))
    path.closeSubpath()
    return path


class Look:
    """Everything that moves. Has no window, so it can be drawn anywhere."""

    def __init__(self, scale=1.0):
        self.scale, self.pos, self.anim, self.alpha = scale, None, None, 0.0
        self.rings, self.sparks, self.trail = [], [], []
        self.mode, self.active, self.press, self.wheel = "", 0.0, 0.0, None

    def go(self, x, y, now, done=None):
        if self.pos is None:
            self.pos = (x - 160, y + 110)
        x0, y0 = self.pos
        d = math.hypot(x - x0, y - y0)
        nx, ny = (-(y - y0) / d, (x - x0) / d) if d else (0, 0)
        bend = min(80, d * 0.13) * (1 if x > x0 else -1)
        self.anim = (now, min(0.42, 0.13 + d / 4600), (x0, y0), ((x0 + x) / 2 + nx * bend, (y0 + y) / 2 + ny * bend), (x, y), done)
        self.active = now

    def click(self, now, second=False):
        self.press, self.active = now, now
        self.rings += [(now, 1.0), (now + 0.07, 0.62)] + ([(now + 0.16, 0.8)] if second else [])
        self.sparks += [(now, random.uniform(0, 6.283), random.uniform(20, 46), random.uniform(1.1, 2.3)) for _ in range(9)]

    def step(self, now):
        """Moves everything on. True while something is moving."""
        if self.anim:
            t0, long, a, c, b, done = self.anim
            p = min(1.0, (now - t0) / long)
            e = p * p * (3 - 2 * p) * 0.35 + (1 - (1 - p) ** 3) * 0.65
            self.pos = tuple((1 - e) ** 2 * a[i] + 2 * (1 - e) * e * c[i] + e * e * b[i] for i in (0, 1))
            self.active = now
            if p >= 1:
                self.anim = None
                if done:
                    done.set()
        if self.pos:
            self.trail = [t for t in self.trail if now - t[0] < 0.24] + [(now, *self.pos)]
        self.rings = [r for r in self.rings if now - r[0] < 0.55]
        self.sparks = [s for s in self.sparks if now - s[0] < 0.45]
        if self.wheel and now - self.wheel[0] > 0.5:
            self.wheel = None
        shown = self.mode or now - self.active < 3.5
        self.alpha = min(1.0, self.alpha + 0.14) if shown else max(0.0, self.alpha - 0.05)
        return bool(self.anim or self.rings or self.sparks or self.wheel or self.mode or 0 < self.alpha < 1 or len(self.trail) > 1 and
                    math.hypot(self.trail[0][1] - self.trail[-1][1], self.trail[0][2] - self.trail[-1][2]) > 1)

    def draw(self, now):
        img = QImage(BOX, BOX, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        if not self.pos or self.alpha <= 0:
            return img
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self.alpha)
        p.translate(TIP, TIP)
        p.scale(self.scale, self.scale)
        x, y = self.pos
        pts = [((tx - x) / self.scale + 5, (ty - y) / self.scale + 9, t) for t, tx, ty in self.trail]
        for (ax, ay, t), (bx, by, _) in zip(pts, pts[1:]):       # a comet tail while it glides
            k = 1 - (now - t) / 0.24
            if math.hypot(bx - ax, by - ay) > 0.5 and k > 0:
                for wide, a in ((13 * k, 38 * k), (5 * k, 120 * k)):
                    p.setPen(QPen(red(a, 30), max(0.5, wide), Qt.SolidLine, Qt.FlatCap))
                    p.drawLine(QPointF(ax, ay), QPointF(bx, by))
        p.setPen(Qt.NoPen)
        breath = 0.5 + 0.5 * math.sin(now * 3.1)
        g = QRadialGradient(QPointF(7, 12), 34)
        g.setColorAt(0, red(105 + 35 * breath))
        g.setColorAt(0.45, red(38 + 14 * breath))
        g.setColorAt(1, red(0))
        p.setBrush(g)
        p.drawEllipse(QPointF(7, 12), 34, 34)
        for t0, size in self.rings:
            k = (now - t0) / 0.48
            if 0 <= k < 1:
                r = (5 + 38 * (1 - (1 - k) ** 3)) * size
                p.setBrush(red(46 * (1 - k)))
                p.setPen(QPen(red(235 * (1 - k), 40), 3.2 * (1 - k) + 0.6))
                p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(Qt.NoPen)
        for t0, angle, far, size in self.sparks:
            k = (now - t0) / 0.45
            r = far * (1 - (1 - k) ** 2)
            p.setBrush(red(230 * (1 - k), 70))
            p.drawEllipse(QPointF(math.cos(angle) * r, math.sin(angle) * r), size * (1 - k * 0.6), size * (1 - k * 0.6))
        if self.mode == "think":                                  # a small comet circles while it thinks
            for i in range(16):
                a = now * 5.4 - i * 0.17
                p.setBrush(red(240 * (1 - i / 16) ** 1.6, 50))
                s = 2.5 * (1 - i / 22)
                p.drawEllipse(QPointF(8 + math.cos(a) * 25, 13 + math.sin(a) * 25), s, s)
        p.save()
        k = (now - self.press) / 0.22
        if 0 <= k < 1:                                            # dips when it presses
            s = 1 - 0.2 * math.sin(math.pi * k)
            p.scale(s, s)
        body = rounded(SHAPE, 2.4)
        for off, a in ((3.4, 26), (2.2, 44), (1.2, 60)):          # soft shadow
            p.setBrush(QColor(0, 0, 0, a))
            p.drawPath(body.translated(off * 0.7, off))
        p.setPen(QPen(QColor("#FFFFFF"), 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(body)
        g = QLinearGradient(QPointF(0, 0), QPointF(12, 27))
        for at, c in zip((0, 0.5, 1), BODY):
            g.setColorAt(at, QColor(c))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(body)
        p.setClipPath(body)                                       # a faint reflection, like the tiles
        g = QLinearGradient(QPointF(0, 2), QPointF(10, 16))
        g.setColorAt(0, QColor(255, 255, 255, 120))
        g.setColorAt(1, QColor(255, 255, 255, 12))
        p.setBrush(g)
        p.drawPolygon(QPolygonF([QPointF(-1, -1), QPointF(-1, 24), QPointF(4.4, 18), QPointF(9.5, 9)]))
        p.restore()
        if self.mode == "type":                                   # a small text caret in a pill
            p.setBrush(QColor(14, 14, 14, 225))
            p.setPen(QPen(RED, 1.2))
            p.drawRoundedRect(QRectF(21, 17, 31, 15), 7.5, 7.5)
            p.setPen(Qt.NoPen)
            for i in range(3):
                up = max(0, math.sin(now * 9 - i * 0.9)) * 2.4
                p.setBrush(red(255, 60))
                p.drawEllipse(QPointF(29.5 + i * 7, 25 - up), 1.9, 1.9)
        if self.wheel:                                            # small arrows while it scrolls
            t0, way = self.wheel
            for i in range(3):
                k = (now - t0) / 0.5 - i * 0.12
                if 0 < k < 1:
                    cy = 14 + way * (8 + 26 * k)
                    p.setPen(QPen(red(255 * math.sin(math.pi * min(1, k)), 40), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    p.drawPolyline(QPolygonF([QPointF(27, cy - way * 4), QPointF(32, cy), QPointF(37, cy - way * 4)]))
        p.end()
        return img


class Cursor:
    """The window around it. All drawing happens on its own thread. Without Windows it only keeps the time."""

    def __init__(self, on=True, color=None):
        paint(color) if color else None
        self.q, self.ready, self.hwnd, self.on = queue.Queue(), threading.Event(), None, on and os.name == "nt"
        self.look = Look()
        if self.on:
            threading.Thread(target=self.run, daemon=True).start()
            self.ready.wait(4)

    # these can be called from any thread
    def glide(self, x, y):
        if self.on:
            done = threading.Event()
            self.q.put(("go", x, y, done))
            done.wait(0.7)

    def click(self, second=False):
        self.q.put(("click", second)) if self.on else None

    def scroll(self, way):
        self.q.put(("wheel", way)) if self.on else None

    def mode(self, name):
        """'think', 'type', 'work' (stay visible) or '' (fade away after a moment)."""
        self.q.put(("mode", name)) if self.on else None

    def run(self):
        try:
            self.window()
        except Exception as e:                  # no pointer is no reason to stop working
            self.on, self.error = False, repr(e)
        self.ready.set()

    def window(self):
        import winapi as w
        w.dpi_aware()
        inst = w.kernel32.GetModuleHandleW(None)
        self.proc = w.WNDPROC(lambda h, m, a, b: w.user32.DefWindowProcW(h, m, a, b))
        c = w.WNDCLASSW()
        c.lpfnWndProc, c.hInstance, c.lpszClassName = self.proc, inst, "HandsPointer"
        w.user32.RegisterClassW(ctypes.byref(c))
        # layered, lets clicks through, on top, not in the taskbar, never takes the focus
        self.hwnd = w.user32.CreateWindowExW(0x00080000 | 0x20 | 0x08 | 0x80 | 0x08000000, "HandsPointer", "AI pointer", 0x80000000,
                                             0, 0, BOX, BOX, None, None, inst, None)
        w.user32.SetWindowDisplayAffinity(self.hwnd, 0x11)      # so it does not cover things in the AI's own view of the screen
        self.ready.set()
        look, shown, msg = self.look, False, ctypes.create_string_buffer(64)
        while True:
            while w.user32.PeekMessageW(msg, None, 0, 0, 1):
                w.user32.DispatchMessageW(msg)
            now = time.perf_counter()
            try:
                item = self.q.get(timeout=0.001 if shown else 0.2)
                while item:
                    kind, *a = item
                    if kind == "go":
                        look.scale = w.scale_at(a[0], a[1])
                        look.go(a[0], a[1], now, a[2])
                    elif kind == "click":
                        look.click(now, a[0])
                    elif kind == "wheel":
                        look.wheel, look.active = (now, a[0]), now
                    else:
                        look.mode, look.active = a[0], now
                    item = self.q.get_nowait()
            except queue.Empty:
                pass
            moving = look.step(now)
            show = look.alpha > 0 and look.pos is not None
            if show:
                img = look.draw(now)
                w.show_picture(self.hwnd, img.constBits(), BOX, BOX, int(look.pos[0]) - TIP, int(look.pos[1]) - TIP)
            if show != shown:
                w.user32.ShowWindow(self.hwnd, 4 if show else 0)
                shown = show
            time.sleep(max(0.001, 0.0145 - (time.perf_counter() - now)) if moving else 0.05)
