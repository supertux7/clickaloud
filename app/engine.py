"""The brain, run by llama.cpp on this PC. Downloads everything once, then starts and stops the server.

Qwen4 35B uses only about 3 of its 35 billion parts for each word. The others can wait in normal memory, so it runs
well on a normal graphics card next to plenty of memory."""
import base64, hashlib, http.client, io, json, os, re, secrets, shutil, socket, subprocess, sys, threading, time
import urllib.error, urllib.request, zipfile
from pathlib import Path

import storage

HERE = Path(__file__).resolve().parent
SITE = "https://huggingface.co"
BUILD = "b13726"
GET = f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/"
ENGINES = {                                     # name: [(file, checksum)]
    "vulkan": [(f"llama-{BUILD}-bin-win-vulkan-x64.zip", "a8850b42cdcea9f407c748c1dad116472f9f862d83491ec6a60a15cc4ca5cac5")],
    "cuda": [(f"llama-{BUILD}-bin-win-cuda-12.4-x64.zip", "cd9439caa2ff21064eea6804a6337fdd86ed92626435ba5e2627ce287311c473"),
             ("cudart-llama-bin-win-cuda-12.4-x64.zip", "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")]}
# The AIs to choose from, both in 4 bits. gb: the download. needs: GB of memory of PC and card together.
MODELS = {
    "qwen4": {"title": "Qwen4 35B", "repo": "unsloth/Qwen4-35B-A3B-GGUF", "version": "UD-IQ4_XS", "gb": 33, "needs": 30, "moe": True,
              "about": "Better and smarter overall. Best with 32 GB of memory."},
    "ornith": {"title": "Ornith 1.5 9B", "repo": "bartowski/Ornith-1.5-9B-GGUF", "version": "Q4_K_M", "small": "IQ4_XS", "gb": 7, "needs": 14, "moe": False,
               "about": "Smaller and lighter, for 16 GB of memory. Makes more mistakes."}}
BUILT_IN = re.compile(r"(UHD|Iris.*|HD) Graphics|Radeon(\(TM\))? Graphics|Radeon(\(TM\))? \d{3}M\b|"
                      r"Vega \d+ Graphics|Arc\(TM\) Graphics|llvmpipe|Basic Render", re.I)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Problem(Exception):
    """Something the user has to know about, in plain words."""


def picked(cfg):
    """The name of the AI in use, or the one that was chosen if nothing is downloaded yet."""
    return next((m for m in (cfg.get("model"), cfg.get("want")) if m in MODELS), "qwen4")


# ---- the graphics card ----
def brain(cfg):
    return storage.folder(cfg) / "brain" / picked(cfg)


def server_file(cfg, kind=None):
    if cfg.get("llama"):
        return cfg["llama"]
    return str(HERE / "engine" / f"{BUILD}-{kind or cfg.get('engine_kind') or 'vulkan'}" / "llama-server.exe")


def memory():
    """GB of normal memory in this PC."""
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "free", "page", "page_free", "virtual", "virtual_free", "more")]
    s = Status(size=ctypes.sizeof(Status))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.total / 2 ** 30


def find_cards(cfg, kind=None):
    """[(device, name, total GB, free GB)], the best graphics card first."""
    r = subprocess.run([server_file(cfg, kind), "--list-devices"], capture_output=True, text=True, errors="replace",
                       timeout=90, creationflags=NO_WINDOW)
    cards = []
    for m in re.finditer(r"^\s*(\w+\d+): (.+?) \((\d+) MiB, (\d+) MiB free\)", r.stdout + "\n" + r.stderr, re.M):
        cards.append((bool(BUILT_IN.search(m[2])), -int(m[3]), m[1], m[2], int(m[3]) / 1024, int(m[4]) / 1024))
    return [c[2:] for c in sorted(cards)]


def find_card(cfg, kind=None):
    return next(iter(find_cards(cfg, kind)), None)


def hidden_use(cards):
    """For each card, the MiB that other programs hold but the Vulkan engine counts as free. Without this it overfills the
    card, and then Windows keeps swapping, which is very slow."""
    if os.name != "nt" or not cards or not cards[0][0].startswith("Vulkan"):
        return [0] * len(cards)

    def numbers(*cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=25, creationflags=NO_WINDOW)
            return [float(x) for x in re.findall(r"^\s*(\d+)\s*$", r.stdout, re.M)]
        except (OSError, subprocess.SubprocessError):
            return []

    nvidia = numbers("nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits")
    every = numbers("powershell", "-NoProfile", "-NonInteractive", "-Command",
                    "(Get-Counter '\\GPU Adapter Memory(*)\\Dedicated Usage').CounterSamples | "
                    "ForEach-Object { [math]::Round($_.CookedValue / 1MB) }")
    if nvidia and every:
        every.remove(min(every, key=lambda x: abs(x - nvidia[0])))
    out = []
    for _, name, total, free in cards:
        used = max(nvidia, default=None) if "NVIDIA" in name else max(every, default=None)
        out.append(2500 if used is None else max(0, int(used - (total - free) * 1024)))
    return out


# ---- downloading ----
def fetch(url, dest, size=None, sha=None, say=print, before=0, whole=0):
    """Downloads one file. Goes on where it stopped last time, and checks it at the end.
    before and whole: bytes, if it is one of several files that count as one download."""
    if dest.exists() and (size is None or dest.stat().st_size == size):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if size is None or have > size:
        part.unlink(missing_ok=True)
        have = 0
    tries = 0
    while size is None or have < size:
        last_time = have
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
            with urllib.request.urlopen(req, timeout=60) as r:
                if have and r.status != 206:    # the site ignored the resume request
                    have = 0
                total = size or have + int(r.headers.get("Content-Length") or 0)
                with open(part, "ab" if have else "wb") as f:
                    last = 0.0
                    while chunk := r.read(1 << 20):
                        if QUIT.is_set() or HOLD.is_set():
                            raise Problem("The app is closing." if QUIT.is_set() else "Stopped. It goes on from here next time.")
                        f.write(chunk)
                        have += len(chunk)
                        tries = 0
                        if time.time() - last > 0.5:
                            last = time.time()
                            say(f"\r  {(before + have) / 1e9:6.2f} of {(whole or total) / 1e9:.2f} GB", end="")
            if size is None:
                if have < total:
                    raise OSError("it stopped halfway")
                break
            if have <= last_time:               # an answer with nothing in it
                raise OSError("the site sent nothing")
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, "errno", None) == 28:
                raise Problem("The drive is full. Free up some space and run this again, it goes on from here.") from None
            tries += 1
            if tries > 6:
                raise Problem(f"The download keeps failing ({e}). Run this again later, it goes on from here.") from None
            say("\r  connection lost, trying again...", end="")
            time.sleep(min(30, 3 * tries))
    say("")
    if sha:
        say("  Checking the file...")
        with open(part, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != sha:
                part.unlink()
                raise Problem("The download was damaged. Run this again.")
    part.replace(dest)


def choose(files, version):
    """The model's files (it comes in parts) and the part that lets it see, from the list on the site."""
    found = [f for f in files if re.search(rf"-{version}([-.])", f["path"].split("/")[-1]) and f["path"].endswith(".gguf")
             and f["path"].rpartition("/")[0] in ("", version) and "mmproj" not in f["path"].lower()]
    newest = [f for f in found if "v2" in f["path"].lower()] or found
    split = [f for f in newest if "-of-" in f["path"]]
    parts = sorted(split, key=lambda f: f["path"]) if split else newest[:1]
    count = re.search(r"-of-0*(\d+)", parts[0]["path"]) if parts else None
    if count and int(count[1]) != len(parts):
        raise Problem("The site is missing a part of the AI. Try again later.")
    eyes = [f for f in files if re.fullmatch(r"mmproj.*\.gguf", f["path"], re.I)]
    eyes.sort(key=lambda f: ("BF16" in f["path"].upper(), "F16" not in f["path"].upper(), f["size"]))
    return parts, eyes[0] if eyes else None


def get_engine(cfg, kind, say):
    shutil.rmtree(HERE / "engine" / BUILD, ignore_errors=True)      # from an earlier version of this app
    if cfg.get("llama") or Path(server_file(cfg, kind)).exists():
        return
    say({"vulkan": "Getting the engine (llama.cpp)", "cuda": "Getting the faster engine for NVIDIA cards (0.8 GB)"}[kind])
    home = Path(server_file(cfg, kind)).parent
    new = home.parent / f"new-{kind}"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    for name, sha in ENGINES[kind]:
        box = home.parent / name
        fetch(GET + name, box, sha=sha, say=say)
        with zipfile.ZipFile(box) as z:
            z.extractall(new)
        box.unlink()
    shutil.rmtree(home, ignore_errors=True)
    new.rename(home)


def download(cfg, say=print):
    """Returns the settings to remember."""
    get_engine(cfg, "vulkan", say)
    card, kind = find_card(cfg, "vulkan"), "vulkan"
    if card:
        say(f"Graphics card: {card[1]}, {card[2]:.0f} GB. Normal memory: {memory():.0f} GB")
        if "NVIDIA" in card[1] and not cfg.get("llama"):
            get_engine(cfg, "cuda", say)
            better = find_card(cfg, "cuda")
            if better:
                card, kind = better, "cuda"
            else:
                say("The NVIDIA engine does not work with this driver, so I use the general one.")
    else:
        say("No usable graphics card was found, so it would run on the processor, very slowly. "
            "Installing the newest graphics driver often fixes this.")
    name = picked(cfg)
    m = MODELS[name]
    version = m["version"] if "small" not in m or not card or card[2] >= 10 else m["small"]      # so all of it fits on a card with 8 GB
    if memory() + (card[2] if card else 0) < m["needs"]:
        say(f"{m['title']} wants more memory than this PC has, so it will be slow.")
    here = brain(cfg)
    here.mkdir(parents=True, exist_ok=True)
    keep = {"model": name, "engine_kind": kind}
    try:
        with urllib.request.urlopen(f"{SITE}/api/models/{m['repo']}/tree/main?recursive=true", timeout=60) as r:
            parts, eyes = choose(json.load(r), version)
    except (OSError, ValueError) as e:
        if (here / "brain.json").exists():
            say("Could not check for the AI online, using the one that is already here.")
            return keep
        raise Problem(f"huggingface.co could not be reached ({e}).") from None
    if not parts or not eyes:
        raise Problem(f"The AI files were not found at {SITE}/{m['repo']}.")
    say(f"Getting {m['title']}: {sum(f['size'] for f in parts + [eyes]) / 1e9:.1f} GB")
    done, whole = 0, sum(f["size"] for f in parts + [eyes])
    for f in [eyes] + parts:
        fetch(f"{SITE}/{m['repo']}/resolve/main/{f['path']}", here / Path(f["path"]).name, f["size"],
              (f.get("lfs") or {}).get("oid"), say, done, whole)
        done += f["size"]
    (here / "brain.json").write_text(json.dumps({"model": Path(parts[0]["path"]).name, "eyes": eyes["path"], "version": version,
                                                 "parts": [Path(f["path"]).name for f in parts]}), encoding="utf-8")
    return keep


def complete(cfg):
    """Is everything here that it needs to run?"""
    import get_models
    here = brain(cfg)
    try:
        info = json.loads((here / "brain.json").read_text(encoding="utf-8"))
        files = [here / info["model"], here / info["eyes"]] + [here / f for f in info["parts"]]
    except (OSError, ValueError, KeyError):
        return False
    return all(f.exists() for f in files) and Path(server_file(cfg)).exists() and get_models.complete(cfg)


# ---- running ----
SPARE = ("slow", "plain", "eyes on the processor")      # only tried on PCs where nothing better works
QUIT, HOLD, RUNNING = threading.Event(), threading.Event(), []      # HOLD only stops a download


def ways(cards=(), hidden=(), moe=True):
    """Different ways to run the model, the preset for this card first. The speed test in the settings can pick another one.
    Every look has to read a picture and a page. For each piece, all experts that are not on a card get copied to it, so:
    as many as possible on the cards, the others in pinned memory (load mode none), and few big pieces (-ub 2048)."""
    see = ["--image-max-tokens", "900"]
    big = ["--load-mode", "none", "-b", "2048", "-ub", "2048"]

    def guess(n):                               # lets the model guess a few words ahead
        return ["--spec-type", "draft-mtp", "--spec-draft-n-max", str(n)]

    if not cards:
        return [("processor", see + ["--device", "none"])]
    hidden = list(hidden) or [0] * len(cards)
    main, spot = cards[0][0], int(re.search(r"\d+$", cards[0][0])[0])
    one = see + ["--device", main]
    keep = hidden[0] + 900                      # MiB to leave alone on the card, the browser needs some too
    eyes = 1000                                 # the engine reserves room for the picture part, but by device number, not by list
    out = []
    second = next((i for i, c in enumerate(cards) if i and not BUILT_IN.search(c[1]) and c[2] > 5.5 and c[3] * 1024 - hidden[i] > 3500), 0)
    if not moe:                                 # a small model that is used as a whole. What does not fit on the card runs on the processor
        room = int(re.search(r"\d+$", cards[0][0])[0])
        fit = lambda n: one + ["--fit-target", str(n + (eyes if room else 0)), "-b", "2048", "-ub", "1024"]
        return [("one card", fit(keep)), ("one card roomy", fit(keep + 1500)), ("eyes apart", fit(keep) + ["--no-mmproj-offload"]),
                ("guessing", fit(keep) + guess(3)), ("slow", one + ["--fit", "off", "-ngl", "0"]),
                ("plain", see + ["--device", "none"]), ("eyes on the processor", see + ["--device", "none", "--no-mmproj-offload"])]
    if second:                                  # the main card comes last, so what does not fit gets copied to the faster one
        a, b = hidden[second] + 700, keep + (eyes if spot != 1 else 0)
        out.append(("two cards", see + ["--device", f"{cards[second][0]},{main}", "--mmproj-device", main, "--fit-target",
                                        f"{max(100, a - eyes) if spot == 0 else a},{b}"] + big + guess(3)))
    target = ["--fit-target", str(keep + (eyes if spot else 0))]
    if main.startswith("CUDA"):
        out += [("small card", one + target + ["--moe-cache-fit", "--moe-cache-cpu-share", "0.95"] + guess(3)), ("fast", one + target + ["--moe-cache-fit"] + guess(3)),
                ("fast shared", one + target + ["--moe-cache-fit", "--moe-cache-cpu-share", "0.85"] + guess(3))]
    out.append(("one card", one + target + big + guess(3)))
    if not main.startswith("CUDA"):
        out.append(("one card roomy", one + ["--fit-target", str(int(target[1]) + 2500)] + big + guess(3)))
    # The preset goes first, the others are only for when it does not start. AMD cards need room to breathe, small ones can't spare it.
    # A small NVIDIA card keeps the most used experts and lets the processor do the rest.
    best = "small card" if main.startswith("CUDA") and cards[0][2] < 13 else "one card" if main.startswith("CUDA") or cards[0][2] < 10 else "one card roomy"
    out.sort(key=lambda w: w[0] != best)
    memory = one + ["--fit", "off", "-ngl", "99", "--cpu-moe", "-t", str(max(2, (os.cpu_count() or 8) // 2 - 1))]
    slow = memory + ["--load-mode", "mmap", "-b", "2048", "-ub", "2048"]
    return out + [("memory", memory + big + guess(2)), ("slow", slow + guess(1)), ("plain", slow),
                  ("eyes on the processor", slow + ["--no-mmproj-offload"])]


def shut_down():
    """The app closes: stop every engine right now, also in the middle of a speed test."""
    QUIT.set()
    for e in list(RUNNING):
        if e.proc:
            e.proc.kill()


class Engine:
    def __init__(self, cfg, log=None):
        self.slots = 1
        self.cfg, self.proc, self.port, self.key = cfg, None, 0, ""
        self.log_file = log or HERE / "engine-log.txt"
        self.lock, self.way, self.card, self.speed, self.version = threading.RLock(), None, None, {}, ""
        self.testing = False

    @property
    def title(self):
        return MODELS[picked(self.cfg)]["title"]

    def alive(self):
        return bool(self.proc and self.proc.poll() is None)

    def healthy(self):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=3) as r:
                return r.status == 200
        except OSError:
            return False

    def start(self, say=lambda t: None, only=None, wait=900):
        """only: try just this one way, and raise Problem if it fails."""
        with self.lock:
            if self.alive():
                return
            root = storage.folder(self.cfg)
            if self.cfg.get("models") and not root.exists():
                raise Problem(f"The AI files should be in {root}, but that folder is not there. If it is on another drive, "
                              "plug it in or unlock it, then start me again.")
            try:
                here = brain(self.cfg)
                info = json.loads((here / "brain.json").read_text(encoding="utf-8"))
                files = [here / info["model"], here / info["eyes"]] + [here / f for f in info["parts"][1:]]
                self.version = info["version"]
            except (OSError, ValueError, KeyError):
                raise Problem("The AI is not downloaded yet. Close the app and open it again to get it.") from None
            if not Path(server_file(self.cfg)).exists() or not all(f.exists() for f in files):
                raise Problem("A part of the AI is missing. Close the app and open it again, it only gets what is missing.")
            clean_up(self.log_file.with_suffix(".pid"))
            free_ollama()
            cards = find_cards(self.cfg)
            self.card = cards[0] if cards else None
            every = ways(cards, hidden_use(cards), MODELS[picked(self.cfg)]["moe"])
            known = [w for w in every if w[0] == self.cfg.get("way") and (self.cfg.get("ways") or every[0][0] != "small card")]      # that one is new
            for name, extra in [w for w in every if w[0] == only] or known + [w for w in every if w not in known]:
                say("Waking up the AI...")
                # two talks side by side, so switching between the browser and the PC costs nothing. If a card can't do that, one.
                for self.slots in ((1,) if self.testing or self.cfg.get("slots") == 1 else (2, 1)):
                    if self.launch(files, extra, wait):
                        self.way = name
                        return
            tail = self.log_file.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-3:]
            raise Problem("The AI did not start. " + " ".join(tail)[-400:])

    def launch(self, files, extra, wait=900):
        if QUIT.is_set():
            raise Problem("The app is closing.")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.key = secrets.token_urlsafe(24)    # so no web page or other program can use it
        cmd = [server_file(self.cfg), "-m", str(files[0]), "--mmproj", str(files[1]), "-c", str(self.cfg["context"]),
               *(["-np", "2", "-kvu"] if self.slots > 1 else ["-np", "1"]), "--jinja", "--host", "127.0.0.1", "--port", str(self.port), "--api-key-file", str(self.key_file()),
               "--cache-ram", "0", "-ctk", "q8_0", "-ctv", "q8_0"] + (["-lv", "4"] if self.testing else [])
        with open(self.log_file, "w", encoding="utf-8", errors="replace") as log:
            self.proc = subprocess.Popen(cmd + extra + list(self.cfg.get("engine_args") or []), stdout=log, stderr=log,
                                         stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        RUNNING.append(self)
        self.log_file.with_suffix(".pid").write_text(str(self.proc.pid))
        end = time.time() + wait
        while time.time() < end and self.alive():
            if self.healthy():
                self.key_file().unlink(missing_ok=True)
                return True
            time.sleep(0.4)
        self.stop()
        return False

    def key_file(self):
        f = self.log_file.with_suffix(".key")
        if not f.exists() or f.read_text() != self.key:
            f.write_text(self.key)
        return f

    def stop(self):
        with self.lock:
            if self.proc:
                self.proc.kill()
                self.proc.wait()
                self.proc = None
                while self in RUNNING:
                    RUNNING.remove(self)
            for end in (".pid", ".key"):
                self.log_file.with_suffix(end).unlink(missing_ok=True)

    def on_card(self):
        """How many of the model's layers are on the card, like (40, 65), or None."""
        try:
            m = re.findall(r"offloaded (\d+)/(\d+) layers", self.log_file.read_text(encoding="utf-8", errors="replace"))
            return (int(m[0][0]), int(m[0][1])) if m else None
        except OSError:
            return None

    def warm(self, text_only=False):
        """The very first look is slow, so do it before the user needs it."""
        try:
            msgs = test_look(5)
            if text_only:                       # its open browser is used without pictures most of the time
                msgs[1]["content"] = msgs[1]["content"][1]["text"]
            self.ask(msgs, None, most=1, patience=120)
        except (OSError, ValueError, KeyError):
            pass

    def ask(self, msgs, shape, careful=False, most=None, patience=900, halt=None, slot=0, each=None):
        """One question to the model. shape is a JSON schema or a grammar. halt() returning True stops it at once.
        each(line) gets every finished line right away, while the next one is still being written. False from it ends the answer there. Returns the text."""
        think = {"enable_thinking": True, "reasoning_effort": "low"} if careful else {"enable_thinking": False}
        body = {"messages": msgs, "stream": True, "stream_options": {"include_usage": True}, "temperature": 0.2, "top_p": 0.9, "cache_prompt": True,
                "max_tokens": most or (4000 if careful else 900), "chat_template_kwargs": think}
        if self.slots > 1:
            body["id_slot"] = slot
        if isinstance(shape, str):
            if not careful:                     # with a grammar it could not think first
                body["grammar"] = shape
        elif shape:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": shape}}
        conn, out, t = http.client.HTTPConnection("127.0.0.1", self.port, timeout=patience), [], {}
        given = 0                               # how much of the answer each() already got
        done = threading.Event()

        def guard():                            # hangs up as soon as the user says stop, also while it still reads
            while not done.wait(0.1):
                if halt():
                    try:
                        conn.sock.shutdown(socket.SHUT_RDWR)
                    except (OSError, AttributeError):
                        pass
                    return
        if halt:
            threading.Thread(target=guard, daemon=True).start()
        try:
            conn.request("POST", "/v1/chat/completions", json.dumps(body).encode(),
                         {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
            r = conn.getresponse()
            if r.status != 200:
                raise urllib.error.HTTPError("", r.status, "error", None, io.BytesIO(r.read(2000)))
            while line := r.readline():
                if not line.startswith(b"data:") or line.strip() == b"data: [DONE]":
                    continue
                d = json.loads(line[5:])
                if "error" in d:
                    raise ValueError(str(d["error"])[:300])
                t = d.get("timings") or t
                for c in d.get("choices") or []:
                    out.append(c.get("delta", {}).get("content") or "")
                if each and "\n" in (out[-1] if out else ""):
                    text = "".join(out)
                    while "\n" in text[given:]:
                        end = text.index("\n", given)
                        line, given = text[given:end], end + 1
                        if each(line) is False:
                            return text[:end]
        except (OSError, http.client.HTTPException, ValueError) as e:
            if halt and halt():
                return ""
            raise e if isinstance(e, (OSError, ValueError)) else OSError(repr(e)) from None
        finally:
            done.set()
            conn.close()
        self.speed = {"read": t.get("prompt_n", 0), "read_s": t.get("prompt_ms", 0) / 1000,
                      "wrote": t.get("predicted_n", 0), "per_s": t.get("predicted_per_second", 0)}
        return "".join(out)


def clean_up(pid_file):
    """If the app crashed last time, its server may still hold the graphics card."""
    try:
        pid = int(pid_file.read_text())
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/FI", f"PID eq {pid}", "/FI", "IMAGENAME eq llama-server.exe"],
                           capture_output=True, creationflags=NO_WINDOW)
        pid_file.unlink(missing_ok=True)
    except (OSError, ValueError):
        pass


def free_ollama():
    """Older versions of this app used Ollama. Ask it to let go of the card if it still has our old model loaded."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=2) as r:
            names = [m["name"] for m in json.load(r)["models"] if m["name"].startswith("qwen3.5:")]
        for n in names:
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate", json.dumps(
                {"model": n, "keep_alive": 0}).encode(), {"Content-Type": "application/json"}), timeout=10).close()
    except (OSError, ValueError, KeyError):
        pass


def test_look(n):
    """What the AI gets in real use: its rules, a picture and a page. Different for every n, so nothing can be reused."""
    import agent
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1024, 760), "white")
    ImageDraw.Draw(im).ellipse([380, 220 + n, 660, 500 + n], fill=(220, 20, 40))
    f = io.BytesIO()
    im.save(f, "JPEG")
    page = "\n".join(f"[{i}] link \"Item {i * n} costs {i * 7 % 50 + n} dollars and ships in {i % 5 + 1} days\"" for i in range(1, 46))
    return [{"role": "system", "content": agent.RULES}, {"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(f.getvalue()).decode()}}, {"type": "text", "text":
            f"The user's task: tell me the color and the shape of the big thing in the screenshot.\n\n<screen>\n{page}\n</screen>"}]}]


def try_it(cfg, say=print):
    """Times real looks with every setup. Returns (name of the fastest, seconds per look)."""
    import agent
    from talk import grammar
    cards = find_cards(cfg)
    hidden, results, why = hidden_use(cards), [], ""
    notes = [time.strftime("%Y-%m-%d %H:%M"), f"cards {cards}", f"held by other programs, MiB: {hidden}"]
    every = ways(cards, hidden, MODELS[picked(cfg)]["moe"])
    for i, (name, _) in enumerate(every):
        best = min(results)[0] if results else 99
        if QUIT.is_set() or results and name in SPARE:
            break
        if best < 2 or name == "memory" and best < 4:
            continue                            # it can't get much better than this
        say(f"Finding the fastest setup, {i + 1} of {len(every) - len(SPARE)}")
        e = Engine(cfg, HERE / "speed-engine.txt")
        e.testing = True
        try:
            a = time.time()
            e.start(only=name, wait=300)
            up, a = time.time() - a, time.time()
            e.ask(test_look(3), grammar(agent.ACTS, range(1, 46)), most=90, patience=200)        # the first one is always slower
            first, looks = time.time() - a, []
            for n in (7, 11):
                answer, s = e.ask(test_look(n), grammar(agent.ACTS, range(1, 46)), most=90, patience=200), e.speed
                looks.append((s["read_s"], s["per_s"]))
                if "red" not in answer.lower():
                    raise Problem(f"it saw {answer.strip()[:120]}")
            read, write = sum(r for r, _ in looks) / 2, sum(w for _, w in looks) / 2
            took = read + 20 / max(0.1, write)
            results.append((took, name))
            text = f"{name}: {took:.1f} s for one look (reads the page in {read:.1f} s, writes {write:.0f} word parts a second)"
            notes.append(f"{text}, start {up:.0f} s, first look {first:.0f} s")
            say("  " + text)
        except (OSError, ValueError, KeyError, Problem) as x:
            why = str(x)
            notes.append(f"{name}: failed, {why[:300]}")
            say(f"  {name}: did not work here")
        finally:
            e.stop()
            try:
                log = e.log_file.read_text(encoding="utf-8", errors="replace").splitlines()
                notes += ["    " + x[:220] for x in log if re.search(
                    r"fit_impl:   - |buffer size =|encoded in|decoded \(|fit: |failed|abort|ErrorOut", x)][-45:]
            except OSError:
                pass                            # it did not even start
            try:
                (HERE / "speed-test.txt").write_text("\n".join(notes), encoding="utf-8")
            except OSError:
                pass
    if QUIT.is_set():
        raise Problem("The app is closing.")
    if not results:
        raise Problem(f"The AI is downloaded but no setup worked: {why[:250]}")
    took, name = min(results)
    say(f"  Keeping \"{name}\", about {took:.1f} s for one look.")
    return name, took


def get_all(cfg, say=print):
    """Everything that has to be downloaded once: engine, AI, ears and voice. Returns the settings to remember."""
    import get_models
    get_models.get(cfg, say)
    old = cfg.get("model"), cfg.get("engine_kind")
    new = download(cfg, say)
    return new if (new["model"], new["engine_kind"]) == old else {**new, "way": ""}


if __name__ == "__main__":
    import main
    settings = main.load()
    try:
        if "--test" in sys.argv:
            name, took = try_it(settings)
            main.save(settings, way=name, look_s=round(took, 1))
        else:
            main.save(settings, **get_all(settings, lambda t, end="\n": print(t, end=end, flush=True)))
    except Problem as e:
        print(f"\n{e}")
        sys.exit(1)
