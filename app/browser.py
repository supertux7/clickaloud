"""The hands. It can only do the few browser things listed here: no code, no files, no downloads."""
import base64, io, ipaddress, json, os, re, shutil, socket, sqlite3, tempfile
from pathlib import Path
from urllib.parse import quote_plus, urlparse

# These always ask, every single time.
SERIOUS = re.compile(r"\b(buy|pay|order|purchase|check ?out|donate|bid|transfer|withdraw|deposit|delete|remove|erase|"
                     r"download|install|authori[sz]e|create account|sign ?up|register|book|reserve|subscribe)\b", re.I)
# These ask too, but the user can say "always" for the rest of the task.
RISKY = re.compile(r"\b(send|post|publish|reply|comment|share|tweet|cancel|unsubscribe|submit|confirm|accept|agree|"
                   r"allow|place|apply|save changes|log ?out|sign ?out|follow|join|finish|turn in|hand in)\b", re.I)
# Form buttons that only move along are fine without asking.
HARMLESS = re.compile(r"^\W*(next|previous|prev|back|continue|save and continue|save and next|skip|check|check answer|"
                      r"answer|start|begin|search|show|hide|try again|true|false|yes|no|ok|okay|close|reject|"
                      r"reject all|decline|next question|next page)\b[\s\W]*(question|page|answer)?\W*$", re.I)
PRIVATE = re.compile(r"pass(word|code|phrase)|card ?(number|no)|cc-|cvv|cvc|security code|ssn|social security|"
                     r"routing|iban|account number|one-time|otp|2fa|verification code|\bpin\b", re.I)

# Finds what a person could click or type into right now, and numbers it.
FIND = r"""([start, fresh]) => {
  const out = [], listed = new Set(), used = new Set(); let n = start, seen = 0;
  const main = 'a[href],button,input,select,textarea,summary,[contenteditable=""],[contenteditable="true"],' +
    '[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox],[role=radio],' +
    '[role=switch],[role=combobox],[role=textbox],[role=searchbox],[onclick]';
  const shown = (e) => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    if (r.width < 4 || r.height < 4 || s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) return null;
    if (r.bottom < 2 || r.top > innerHeight - 2 || r.right < 2 || r.left > innerWidth - 2) return null;
    return r;
  };
  const walk = (root) => {
    for (const e of root.querySelectorAll('*')) {
      if (++seen > 9000 || out.length >= 120) return;
      if (e.shadowRoot) walk(e.shadowRoot);
      const had = fresh ? 0 : +e.getAttribute('data-vb') || 0;      // a thing keeps its number while the page stays
      e.removeAttribute('data-vb');
      let kind = e.matches(main) ? 'main' : '';
      if (!kind && e.tagName === 'LABEL' && e.control && !shown(e.control)) kind = 'label';
      if (!kind && getComputedStyle(e).cursor === 'pointer' && e.innerText && e.innerText.length < 400 &&
        !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer') && !e.querySelector(main)) {
        let up = e.parentElement; while (up && !listed.has(up)) up = up.parentElement;
        if (!up && !e.closest('label')) kind = 'pointer';
      }
      if (!kind || e.type === 'hidden' || e.disabled) continue;
      const r = shown(e); if (!r) continue;
      const x = Math.min(Math.max(r.left + r.width / 2, 1), innerWidth - 2);
      const y = Math.min(Math.max(r.top + r.height / 2, 1), innerHeight - 2);
      const top = root.elementFromPoint ? root.elementFromPoint(x, y) : null;
      if (top && top !== e && !e.contains(top) && !top.contains(e) && !(e.labels && [...e.labels].some(l => l.contains(top)))) continue;
      const tag = e.tagName.toLowerCase(), type = (e.getAttribute('type') || '').toLowerCase();
      const label = e.labels && e.labels[0] ? e.labels[0].innerText : '';
      const by = (e.getAttribute('aria-labelledby') || '').split(' ').map(i => i && document.getElementById(i))
        .filter(Boolean).map(i => i.innerText).join(' ');
      const img = e.querySelector && e.querySelector('img[alt]');
      const typed = ['input', 'textarea', 'select'].includes(tag);
      const button = tag === 'input' && ['submit', 'button', 'reset'].includes(type);
      const name = [e.getAttribute('aria-label'), by, label, typed && !button ? '' : e.innerText, button ? e.value : '',
        e.getAttribute('placeholder'), e.title, img && img.alt, e.name].map(t => (t || '').trim()).find(Boolean) || '';
      const canType = tag === 'textarea' || e.isContentEditable || tag === 'input' &&
        !['checkbox', 'radio', 'submit', 'button', 'reset', 'file', 'range', 'color', 'image'].includes(type);
      const c = kind === 'label' ? e.control : e;
      const on = !!c.checked || ['aria-checked', 'aria-selected', 'aria-pressed'].some(a => c.getAttribute(a) === 'true');
      const no = had && had <= start && !used.has(had) ? had : ++n;
      used.add(no); e.setAttribute('data-vb', no); listed.add(e);
      out.push({ n: no, tag, type, role: kind === 'label' ? c.type || '' : e.getAttribute('role') || '',
        name: name.replace(/\s+/g, ' ').slice(0, 160),
        canType, value: canType && type !== 'password' ? (e.value || (e.isContentEditable ? e.innerText : '')).slice(0, 80) :
          tag === 'select' && e.selectedOptions[0] ? e.selectedOptions[0].text.trim() : '',
        checked: on, options: tag === 'select' ? [...e.options].slice(0, 30).map(o => o.text.trim()) : [],
        hint: [e.type, e.name, e.id, e.autocomplete, e.getAttribute('placeholder'), label].join(' '),
        submits: (type === 'submit' || tag === 'button' && e.type === 'submit') && !!e.form,
        box: [r.left, r.top, r.width, r.height],
        search: type === 'search' || e.getAttribute('role') === 'searchbox' ||
          /search|\bq\b|query|find/i.test([e.name, e.id, e.getAttribute('placeholder'), e.getAttribute('aria-label'),
            e.form && (e.form.getAttribute('role') + ' ' + e.form.getAttribute('action'))].join(' ')) });
    }
  };
  walk(document); return out;
}"""
# Writes the screen down in reading order. Numbered things become a marker that Python fills in.
OUTLINE = r"""() => {
  const out = []; let block = null, size = 0;
  const css = (e) => getComputedStyle(e);
  const line = (s, b) => { if (b && b === block && out.length) out[out.length - 1] += ' ' + s; else out.push(s); block = b; size += s.length; };
  const seen = (r) => r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && r.width > 0 && r.height > 0;
  const marks = (e) => { for (const x of e.querySelectorAll('[data-vb]')) line('\u0001' + x.getAttribute('data-vb') + '\u0001', null); };
  const visit = (node) => {
    if (size > 14000) return;
    if (node.nodeType === 3) {
      const s = node.textContent.replace(/\s+/g, ' ').trim(); let p = node.parentElement;
      if (!s || !p || !seen(p.getBoundingClientRect()) || css(p).visibility === 'hidden') return;
      while (p.parentElement && css(p).display.startsWith('inline')) p = p.parentElement;
      line(s.slice(0, 3000), p); return;
    }
    if (node.nodeType !== 1 && node.nodeType !== 11) return;
    if (node.nodeType === 1) {
      if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(node.tagName) || css(node).display === 'none') return;
      const n = node.getAttribute('data-vb');
      if (n) { line('\u0001' + n + '\u0001', null); marks(node); return; }
      if (node.tagName === 'LABEL' && node.control && node.control.getAttribute('data-vb')) { marks(node); return; }
      if (['IMG', 'CANVAS', 'svg', 'VIDEO'].includes(node.tagName)) {
        const r = node.getBoundingClientRect();
        if (seen(r) && r.width > 70 && r.height > 50) line('(picture' + (node.alt ? ': ' + node.alt.slice(0, 80) : '') + ', look at the screenshot)', null);
        return;
      }
      if (node.shadowRoot) visit(node.shadowRoot);
    }
    for (const c of node.childNodes) visit(c);
  };
  visit(document.body || document.documentElement); return out.join('\n');
}"""
# Waits until the page has stopped changing, instead of a fixed time.
QUIET = r"""(most) => new Promise(done => {
  let t; const end = () => { o.disconnect(); clearTimeout(t); done(1); };
  const o = new MutationObserver(() => { clearTimeout(t); t = setTimeout(end, 90); });
  o.observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
  t = setTimeout(end, 90); setTimeout(end, most);
})"""
# Only the names of the buttons on the screen. This runs every second or two between tasks, so it is small.
BUTTONS = r"""() => {
  const names = [];
  const walk = (root) => {
    for (const e of root.querySelectorAll('*')) {
      if (e.shadowRoot) walk(e.shadowRoot);
      if (names.length > 150 || !e.matches('button,a[href],[role=button],input[type=button],input[type=submit]')) continue;
      const r = e.getBoundingClientRect();
      if (r.width < 4 || r.height < 4 || r.bottom < 2 || r.top > innerHeight - 2 || r.right < 2 || r.left > innerWidth - 2) continue;
      const s = getComputedStyle(e); if (s.visibility === 'hidden' || +s.opacity === 0) continue;
      const name = (e.getAttribute('aria-label') || e.innerText || e.value || e.title || '').replace(/\s+/g, ' ').trim();
      if (name && name.length < (e.tagName === 'A' ? 30 : 60)) names.push(name);
    }
  };
  if (document.visibilityState === 'visible') walk(document);
  return { names };
}"""
COLORS = ["#d00000", "#0057d9", "#007a33", "#8a2be2", "#b35900"]
MONEY = re.compile(r"(^|\.)(paypal|venmo|cash\.app|zellepay|wise|revolut|coinbase|binance|kraken|robinhood|fidelity|"
                   r"schwab|chase|wellsfargo|bankofamerica|capitalone|citi|americanexpress|discover)\.|bank", re.I)
PERSONAL = re.compile(r"(^|\.)(mail|outlook|drive|docs|photos|calendar|account|accounts|myaccount|messages|icloud|proton|"
                      r"discord|instagram|facebook|messenger|whatsapp|telegram|snapchat|x|twitter|dropbox|onedrive)\.", re.I)


class NeedsSetup(Exception):
    """The user has to do something first. The text says what."""


class Refused(Exception):
    """The browser will not do this. The text explains why."""


BROWSERS = {"brave": r"BraveSoftware\Brave-Browser\Application\brave.exe",
            "chrome": r"Google\Chrome\Application\chrome.exe",
            "chromium": r"Chromium\Application\chrome.exe"}


def find_browsers():
    """The supported browsers on this PC, as {name: path}. Nothing else is ever used."""
    found = {}
    for name, end in BROWSERS.items():
        for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            p = Path(os.environ.get(base) or "/nowhere") / end.replace("\\", os.sep)
            if name not in found and p.is_file():
                found[name] = str(p)
    return found


def data_folder(name):
    end = {"brave": r"BraveSoftware\Brave-Browser", "chrome": r"Google\Chrome", "chromium": "Chromium"}[name]
    return Path(os.environ.get("LOCALAPPDATA") or "/nowhere") / end.replace("\\", os.sep) / "User Data"


def switch_page(name):
    """The page with the switch that lets this app in. Chromium has no address of its own, it uses Chrome's."""
    return ("brave" if name == "brave" else "chrome") + "://inspect/#remote-debugging"


def debug_address(folder, name):
    """Where the user's own open browser listens, after they switched that on inside it."""
    try:
        port, path = (folder / "DevToolsActivePort").read_text().split()[:2]
        socket.create_connection(("127.0.0.1", int(port)), 1).close()       # an old file can be left behind
        return f"ws://127.0.0.1:{int(port)}{path}"
    except (OSError, ValueError):
        raise NeedsSetup(f"To use your own browser, open {name.capitalize()}, go to {switch_page(name)} "
                         "and tick \"Allow remote debugging for this browser instance\". Then send your task again "
                         f"and press Allow when {name.capitalize()} asks.") from None


def search_history(folder, words, limit=8):
    """Looks through a temporary copy of the browser's history. Returns [(title, address)], newest first."""
    try:
        state = json.loads((folder / "Local State").read_text(encoding="utf-8"))
        profile = state["profile"].get("last_used") or "Default"
    except (OSError, ValueError, KeyError):
        profile = "Default"
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "h"
        try:
            shutil.copyfile(folder / profile / "History", copy)
            side = folder / profile / "History-wal"     # the newest visits can still be in here
            if side.exists():
                shutil.copyfile(side, Path(tmp) / "h-wal")
            db = sqlite3.connect(copy)
            try:
                terms = re.findall(r"\w+", words.lower())[:6]
                where = " and ".join(["(lower(title) like ? or lower(url) like ?)"] * len(terms)) or "1"
                rows = db.execute(f"select title, url from urls where hidden = 0 and url like 'http%' and {where} "
                                  "order by last_visit_time desc limit ?",
                                  [f"%{w}%" for w in terms for _ in (0, 1)] + [limit]).fetchall()
            finally:
                db.close()
        except (OSError, sqlite3.Error) as e:
            raise Refused(f"the history could not be read ({str(e)[:80]})") from None
    return rows


def safe_url(text):
    """Turn 'youtube.com' into a real address. Only normal public websites are allowed."""
    url = text.strip().strip("\"'<>")
    if "://" not in url:
        if re.match(r"[a-z]+:", url, re.I) and not re.match(r"[\w.-]+:\d", url):
            raise Refused("only normal websites can be opened")
        url = "https://" + url
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or p.username:
        raise Refused("only normal websites can be opened")
    try:
        if not ipaddress.ip_address(host).is_global:
            raise Refused("addresses inside the home network are off limits")
    except ValueError:
        if "." not in host or host.endswith((".local", ".localhost", ".internal", ".lan", ".home")):
            raise Refused(f"'{text}' is not a website address") from None
    return url


class Browser:
    """own=None starts a separate browser with its own profile.
    own=name joins the user's open browser and works in the tab they are looking at, or in tabs it opened."""

    def __init__(self, folder, exe, search="https://search.brave.com/search?q=", window=None, own=None, cookies=True,
                 history=None, address=None, **options):
        from playwright.sync_api import sync_playwright
        self.search_url, self.items, self.own = search, {}, own
        self.top = 0
        self.cookies, self.history, self.links = cookies, history, []
        where = (address or debug_address(data_folder(own), own)) if own else None
        self.play = sync_playwright().start()
        self.remote, self.mine, self.opened = None, [], []
        try:
            if own:
                try:                            # the browser asks the user first, so this waits for them
                    self.remote = self.play.chromium.connect_over_cdp(where, timeout=90000, no_defaults=True, is_local=True)
                except Exception as e:
                    raise NeedsSetup(f"{own.capitalize()} did not let me in. Make sure it is open, press Allow when it asks, "
                                     f"and check that {switch_page(own)} is still ticked. "
                                     f"({str(e).splitlines()[0][:120]})") from None
                self.ctx = self.remote.contexts[0] if cookies else self.remote.new_context(no_viewport=True)
                self.page = self.ctx.pages[-1] if cookies and self.ctx.pages else self.ctx.new_page()
            else:
                self.ctx = self.play.chromium.launch_persistent_context(
                    str(folder), executable_path=exe, no_viewport=True, accept_downloads=False,
                    ignore_default_args=["--disable-component-update", "--disable-extensions"],  # keep ad blocking fresh
                    args=[f"--window-position={window[0]},{window[1]}", f"--window-size={window[2]},{window[3]}"]
                    if window else ["--start-maximized"], **{"headless": False, "chromium_sandbox": True, **options})
                self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        except BaseException:
            self.play.stop()
            raise
        self.ctx.set_default_timeout(6000)
        self.mine = [] if own and cookies else [self.page]
        self.ctx.on("page", self.new_page)

    def use_open_tab(self, task):
        """Start from the tab the user is looking at. Mail, banks and the like are left alone unless they were named."""
        if not (self.own and self.cookies):
            return
        for p in reversed(self.ctx.pages):
            try:                                # a sleeping tab may never answer, so it gets a short time limit
                state = p.wait_for_function("() => document.visibilityState", timeout=400, polling=50).json_value()
            except Exception:
                continue
            if state != "visible":
                continue
            old, self.page = self.page, p
            if not p.url.startswith(("http://", "https://")) or self.private_site(task):
                self.page = old
                continue
            if p not in self.mine:
                self.mine.append(p)
            return
        if self.page.is_closed() or self.page not in self.opened:
            self.fresh_tab()

    def fresh_tab(self):
        """A new tab in the window that is already open."""
        page = self.ctx.new_page()
        self.opened.append(page)
        if page not in self.mine:
            self.mine.append(page)
        self.page = page

    def new_page(self, page):
        """Follow links that open a new tab, but never a tab the user opened."""
        try:
            if self.own and page.opener() not in self.mine:
                return
        except Exception:
            return
        self.mine.append(page)
        self.opened.append(page)
        self.page = page

    def tabs(self):
        self.mine = [p for p in self.mine if not p.is_closed()]
        return self.mine

    def alive(self):
        try:
            if self.page.is_closed():
                if not self.tabs():
                    if not self.own:
                        return False
                    self.fresh_tab()
                self.page = self.tabs()[-1]
            self.page.title()
            return True
        except Exception:
            return False

    def close(self):
        """Closes its own browser. The user's browser and every tab in it stay open."""
        for f in ((self.remote or self.ctx).close, self.play.stop):
            try:
                f()
            except Exception:
                pass

    def settle(self, most=600):
        for _ in range(2):
            try:
                self.page.wait_for_load_state("domcontentloaded", timeout=8000)
                self.page.evaluate(QUIET, most)
                return
            except Exception:
                continue                        # it moved to another page while waiting, so wait there

    def open_practice(self):
        """The one local page it may open. The AI itself can never open files."""
        if self.own and self.page not in self.opened:
            self.fresh_tab()
        self.page.goto((Path(__file__).resolve().parent / "practice.html").as_uri())

    # ---- seeing ----
    def look(self, picture=True):
        """Returns {head, lines, photo, key}: the screen as text in reading order, and a screenshot with the same numbers."""
        self.items, texts, boxes = {}, [], []
        here = (id(self.page), self.page.url.split("#")[0])
        fresh, self.numbered = here != getattr(self, "numbered", None) or self.top > 800, here
        self.top = 0 if fresh else self.top
        for frame in self.page.frames[:8]:
            try:
                dx = dy = 0
                if frame.parent_frame:
                    at = frame.frame_element().bounding_box()
                    if not at or at["width"] < 40 or at["height"] < 20:
                        continue
                    dx, dy = at["x"], at["y"]
                found = frame.evaluate(FIND, [self.top, fresh])
                text = frame.evaluate(OUTLINE)
            except Exception:
                continue                        # a frame that is loading or gone
            self.top = max([self.top] + [e["n"] for e in found])
            for e in found:
                self.items[e["n"]] = {**e, "frame": frame}
                boxes.append((e["n"], e["box"][0] + dx, e["box"][1] + dy, e["box"][2], e["box"][3]))
            texts.append(re.sub("\x01(\\d+)\x01", lambda m: self.describe(int(m[1])), text))
        w, h, up, down = self.page.evaluate("[innerWidth, innerHeight, Math.round(scrollY), Math.max(0, Math.round("
                                            "document.documentElement.scrollHeight - innerHeight - scrollY))]")
        head = (f"Address: {self.page.url.split('?')[0][:150]}\nTitle: {self.page.title()[:120]}\n"
                f"Hidden above: {up} px, below: {down} px. Tabs open: {len(self.tabs())}\n")
        lines, seen = [], {}
        for x in "\n".join(texts)[:8000].splitlines():
            seen[x] = seen.get(x, 0) + 1        # lines that say the same must still look different, or a change could be missed
            lines.append(x + " " * (seen[x] - 1)) if x.strip() else None
        self.boxes = w, h, boxes
        return {"head": head, "lines": lines, "photo": self.photo(w, h, boxes) if picture else None, "key": here}

    def buttons(self):
        """The names of the buttons on the screen, for looking out between tasks. Stays away from private sites and from tabs
        it never worked in, and gives up quickly on a page that hangs."""
        p, names = self.page, []
        if p.is_closed() or not p.url.startswith("http") or self.own and p not in self.mine or self.private_site(""):
            return []
        for frame in p.frames[:6]:
            try:
                names += frame.wait_for_function(BUTTONS, timeout=700, polling=100).json_value()["names"]
            except Exception:
                if frame == p.main_frame:
                    return []
        return names

    def describe(self, n):
        e = self.items.get(n)
        if not e:
            return ""
        kind = "text box" if e["canType"] else e["role"] or {"a": "link", "select": "list"}.get(e["tag"]) \
            or (e["type"] if e["type"] in ("checkbox", "radio", "file") else "button")
        return (f"[{n}] {kind} \"{e['name']}\"" + (f" contains \"{e['value']}\"" if e["value"] else "") +
                (" (selected)" if e["checked"] else "") +
                (" options: " + " | ".join(e["options"]) if e["options"] else ""))

    def photo(self, w, h, boxes, width=1024):
        """A screenshot as base64. The numbers are drawn on the picture, never on the page, so nothing flashes."""
        from PIL import Image, ImageDraw, ImageFont
        cdp = None
        try:
            cdp = self.ctx.new_cdp_session(self.page)
            raw = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85, "optimizeForSpeed": True})["data"]
            im = Image.open(io.BytesIO(base64.b64decode(raw))).convert("RGB")
            s = min(1.0, width / im.width)
            if s < 1:
                im = im.resize((width, round(im.height * s)), Image.BILINEAR)
            s = im.width / w
            d, font = ImageDraw.Draw(im), ImageFont.load_default(13)
            for n, x, y, bw, bh in boxes:
                x, y, x2, y2 = x * s, y * s, (x + bw) * s, (y + bh) * s
                d.rectangle([x, y, max(x + 2, x2), max(y + 2, y2)], outline=COLORS[n % 5], width=2)
                tw, tx, ty = d.textlength(str(n), font=font) + 5, x, max(0, y - 14)
                if bw * s < 30 and x > tw + 3:  # next to a checkbox, so the tick stays visible
                    tx, ty = x - tw - 3, (y + y2) / 2 - 7
                d.rectangle([tx, ty, tx + tw, ty + 14], fill=COLORS[n % 5])
                d.text((tx + 2, ty - 1), str(n), fill="white", font=font)
            out = io.BytesIO()
            im.save(out, "JPEG", quality=78)
            return base64.b64encode(out.getvalue()).decode()
        except Exception:
            return None
        finally:
            if cdp:
                try:
                    cdp.detach()
                except Exception:
                    pass

    # ---- doing ----
    def item(self, n):
        if n not in self.items:
            raise Refused(f"there is nothing numbered {n} on the screen")
        return self.items[n]

    def private_site(self, task):
        """In the user's own browser: 'money' is off limits, a question to ask first for personal sites, or None."""
        if not (self.own and self.cookies):
            return None
        host = urlparse(self.page.url).hostname or ""
        if MONEY.search(host):
            return "money"
        name = host.removeprefix("www.").split(".")
        if PERSONAL.search(host) and not any(len(p) > 2 and p in task.lower() for p in name[:-1]):
            return f"This is {host}, where you may be signed in. Can I look at it and use it?"
        return None

    def spot(self, e):
        return e["frame"].locator(f"[data-vb='{e['n']}']").first

    def risk(self, action, n, text):
        """Decided here, never by the AI. Returns None, or (question, key).
        The key lets the user allow the same button for one task. It is None for serious things."""
        host = urlparse(self.page.url).hostname or "this page"
        if action == "close_tab" and self.own and self.page not in self.opened:
            return f"Should I close your tab on {host}?", None
        if action == "click":
            e = self.item(n)
            name = e["name"]
            what = f"Should I press \"{name[:80] or 'a button without a name'}\" on {host}?"
            if e["role"] in ("radio", "checkbox", "option") or e["type"] in ("radio", "checkbox"):
                return None                     # picking an answer changes nothing yet
            if SERIOUS.search(name[:80]):
                return what, None
            if RISKY.search(name[:80]) or not name or (e["submits"] and not e["search"] and not HARMLESS.search(name)):
                return what, (host, name.lower())
        if action == "type_enter" and not self.item(n)["search"]:
            name = self.item(n)["name"] or "this box"
            return f"Should I send what I typed into \"{name[:80]}\" on {host}?", (host, "enter " + name.lower())
        return None

    def still_there(self, n):
        try:
            return self.spot(self.item(n)).count() > 0
        except Exception:
            return False

    def do(self, action, n=0, text="", last=True):
        """last=False means more actions follow right away, so it does not wait for the page."""
        if action in ("open", "search") and self.own and self.cookies and self.page not in self.opened:
            self.fresh_tab()                    # never navigate away from something the user had open
        page = self.page
        if action == "click":
            e = self.item(n)
            if e["type"] == "file":
                raise Refused("uploading files is not allowed")
            self.spot(e).click()
            done = f"clicked \"{e['name']}\""
        elif action in ("type", "type_enter"):
            e = self.item(n)
            if e["type"] == "password" or PRIVATE.search(e["hint"] + " " + e["name"]):
                raise Refused("passwords, codes and card numbers must be typed by the user")
            if not e["canType"]:
                raise Refused(f"{n} is not a text box")
            self.spot(e).fill(text[:2000])
            if action == "type_enter":
                self.spot(e).press("Enter")
            done = f"typed \"{text[:80]}\" into \"{e['name']}\"" + (" and pressed Enter" if action != "type" else "")
        elif action == "choose":
            e = self.item(n)
            if e["tag"] != "select":
                raise Refused(f"{n} is not a list")
            self.spot(e).select_option(label=text)
            done = f"chose \"{text}\" in \"{e['name']}\""
        elif action == "open":
            link = re.fullmatch(r"h(\d+)", text.strip().lower())
            if link and 0 < int(link[1]) <= len(self.links):
                text = self.links[int(link[1]) - 1]
            url = safe_url(text)
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            done = f"opened {url.split('?')[0][:150]}"
        elif action == "search":
            page.goto(self.search_url + quote_plus(text[:200]), wait_until="domcontentloaded", timeout=25000)
            done = f"searched the web for \"{text[:80]}\""
        elif action == "history":
            if self.history is None:
                raise Refused("the user has not allowed searching the history")
            rows = search_history(self.history, text)
            self.links = [u for _, u in rows]
            return (f"searched the history for \"{text[:60]}\" and found: " + ("; ".join(
                f"h{i} \"{(a or 'no title')[:70]}\" on {urlparse(u).hostname}" for i, (a, u) in enumerate(rows, 1)) or "nothing"))
        elif action in ("scroll_down", "scroll_up"):
            page.evaluate("d => scrollBy(0, d * innerHeight * 0.6)", 1 if action == "scroll_down" else -1)
            done = action.replace("scroll_", "scrolled ")
        elif action == "back":
            page.go_back(wait_until="domcontentloaded")
            done = "went back"
        elif action == "new_tab":
            if page.url == "about:blank":
                raise Refused("this tab is already new and empty. Use open or search now")
            self.fresh_tab()
            try:                                # a search page instead of a white screen
                self.page.goto("{0.scheme}://{0.netloc}/".format(urlparse(self.search_url)), timeout=8000,
                               wait_until="domcontentloaded")
            except Exception:
                pass
            done = "opened a new tab"
        elif action == "next_tab":
            tabs = self.tabs()
            self.page = tabs[(tabs.index(page) + 1) % len(tabs)]
            self.page.bring_to_front()
            done = "switched tab"
        elif action == "close_tab":
            if len(self.tabs()) < 2:
                raise Refused("this is the only tab")
            page.close()
            self.page = self.tabs()[-1]
            self.page.bring_to_front()
            done = "closed the tab"
        elif action == "wait":
            page.wait_for_timeout(2000)
            done = "waited"
        else:
            raise Refused(f"there is no action called {action}")
        if action in ("click", "type_enter"):
            page.wait_for_timeout(150 if last else 40)      # time to start loading or open a tab
        if last:
            self.settle(1500 if action in ("open", "search") else 600)
        return done
