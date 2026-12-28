"""Where the models are kept, and moving them to another folder or drive."""
import json, os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "Clickaloud models"
BEFORE = ("SayClick models", "VoiceBrowser models")     # earlier names


class Problem(Exception):
    """str(e) is readable for the user."""


def folder(cfg):
    return Path(cfg["models"]) if cfg.get("models") else HERE / "models"


def same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def inside(picked):
    """Our own folder in the one that was picked, so nothing of yours gets mixed up with it."""
    p = Path(os.path.abspath(picked))
    if same(p, HERE):
        return HERE / "models"
    return p if p.name in (NAME, *BEFORE) or same(p, HERE / "models") or (p / "brain").is_dir() and (p / "silero_vad.onnx").exists() else p / NAME


def free(path):
    """GB free on the drive of a folder that may not exist yet."""
    p = Path(os.path.abspath(path))
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free / 1e9
    except OSError:
        return 0.0


def size(path):
    return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file()) / 1e9 if Path(path).is_dir() else 0.0


def prepare(old, new):
    """Checks that the new folder can be used."""
    if not str(new).isascii():
        raise Problem("The voice only works from a folder with plain English letters in its name. Pick another one.")
    if any(same(new, p) for p in old.parents) or any(same(old, p) for p in new.parents):
        raise Problem("The new folder can't be inside the old one, or around it. Pick another one.")
    try:
        new.mkdir(parents=True, exist_ok=True)
        probe = new / "write-test.tmp"
        probe.write_bytes(b"x")
        probe.unlink()
    except OSError:
        raise Problem(f"I can't write to {new}. Pick another folder.") from None


def copy(old, new, say=lambda done, total: None):
    """Puts everything from old into new as well. Returns the old files, for remove(). Nothing is lost if it fails."""
    prepare(old, new)
    files = [f for f in old.rglob("*") if f.is_file()] if old.is_dir() else []
    todo = []
    for f in files:
        to = new / f.relative_to(old)
        if not (to.exists() and to.stat().st_size == f.stat().st_size):
            todo.append((f, to, f.stat().st_size))
    total, done, made, last, link = sum(n for *_, n in todo), 0, [], 0.0, True
    try:
        for f, to, n in todo:
            to.parent.mkdir(parents=True, exist_ok=True)
            part = to.with_name(to.name + ".moving")
            part.unlink(missing_ok=True)
            made.append(part)
            if link:
                try:
                    os.link(f, part)            # on the same drive this takes no time and no space
                except OSError:
                    link = False
                    if total - done + 1e9 > free(new) * 1e9:
                        raise Problem(f"That drive has {free(new):.0f} GB free, but the AI files are {total / 1e9:.0f} GB.") from None
            if not link:
                with open(f, "rb") as a, open(part, "wb") as b:
                    while chunk := a.read(1 << 24):
                        b.write(chunk)
                        done += len(chunk)
                        if time.time() - last > 0.4:
                            last = time.time()
                            say(done / 1e9, total / 1e9)
                if part.stat().st_size != n:
                    raise OSError(f"{f.name} did not arrive complete")
            else:
                done += n
            os.replace(part, to)
            made[-1] = to
    except (OSError, Problem) as e:
        for f in made:
            f.unlink(missing_ok=True)
        tidy(new)
        raise e if isinstance(e, Problem) else Problem(f"The files could not be moved, so they stay where they were. {e}") from None
    return files


def remove(old, files):
    """Deletes the old copies. Returns how many could not be deleted."""
    left = 0
    for f in files:
        try:
            f.unlink(missing_ok=True)
        except OSError:
            left += 1
    tidy(old)
    return left


def spare_models(cfg):
    """[(title, GB, files)] of the AIs that are downloaded but not in use."""
    import engine
    out = []
    for name, m in engine.MODELS.items():
        files = [f for f in (folder(cfg) / "brain" / name).rglob("*") if f.is_file()]
        if files and name != engine.picked(cfg):
            out.append((m["title"], sum(f.stat().st_size for f in files) / 1e9, files))
    return out


def from_setup(cfg):
    """What was chosen in Setup.exe: {"want": the AI, "models": the folder}. Only for the very first start."""
    import configparser

    import engine
    note = HERE / "choice.ini"
    if not note.exists():
        return {}
    c, new = configparser.ConfigParser(interpolation=None), {}
    try:
        raw = note.read_bytes()
        c.read_string(raw.decode("utf-16" if raw[:2] == b"\xff\xfe" else "mbcs" if os.name == "nt" else "utf-8"))
        want, place = c.get("ai", "model", fallback=""), c.get("ai", "folder", fallback="").strip()
        note.unlink()
        if cfg.get("model"):
            return {}
        if want in engine.MODELS:
            new["want"] = want
        if place and re.match(r"[a-z]:[\\/]|/", place, re.I):
            p = inside(place)
            if not same(p, HERE / "models"):
                prepare(folder(cfg), p)
                new["models"] = str(p)
    except (OSError, UnicodeError, configparser.Error, Problem):
        new["bad"] = True                       # then the first page asks again
    return new


def tidy(root):
    """Removes empty folders only."""
    if root.is_dir():
        for d in sorted((d for d in root.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)) + [root]:
            try:
                d.rmdir()
            except OSError:
                pass


# ---- models from earlier versions of this app, not used any more ----
OLLAMA = "http://127.0.0.1:11434"


def old_models(cfg):
    """[(name, GB, files or None)]. Only models that this app used before. None: it belongs to Ollama."""
    found, roots = [], [folder(cfg)] + [HERE / "models"] * (not same(folder(cfg), HERE / "models"))
    files = [f for r in roots for f in (r / "brain" / "qwen3.8").rglob("*") if f.is_file()]
    files += [f for r in roots for f in (r / "brain").glob("*") if f.is_file() and (
        f.name == "brain.json" or f.name.lower().startswith(("qwen3.8-27b", "mmproj")))]
    if files:
        found.append(("Qwen3.8 27B", sum(f.stat().st_size for f in files) / 1e9, files))
    home = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")
    for size in ("4b", "9b"):                   # from the very first versions
        try:
            d = json.loads((home / "manifests/registry.ollama.ai/library/qwen3.5" / size).read_text(encoding="utf-8"))
            found.append((f"qwen3.5:{size} in Ollama", sum(x["size"] for x in d["layers"]) / 1e9, None))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return found


def ollama(way, path, **what):
    r = urllib.request.Request(OLLAMA + path, json.dumps(what).encode() if what else None, {"Content-Type": "application/json"}, method=way)
    urllib.request.urlopen(r, timeout=60 if what else 2).close()


def delete_old(name, files):
    """Deletes one thing that old_models() found."""
    if files is not None:
        left = remove(files[0].parent, files)
        for d in {f.parent for f in files}:
            tidy(d)
        if left:
            raise Problem(f"{left} files of {name} are in use. Restart the PC and try again.")
        return
    model, started = name.split()[0], None      # through Ollama itself, because its models share files
    try:
        ollama("GET", "/api/version")
    except OSError:
        exe = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
        if not os.path.isfile(exe):
            raise Problem("Ollama is not installed any more, so I can't ask it to delete that. Its models are in the folder "
                          ".ollama in your user folder.") from None
        started = subprocess.Popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for i in range(60):
            try:
                ollama("GET", "/api/version")
                break
            except OSError:
                if i == 59:
                    raise Problem("Ollama did not start, so its model is still there.") from None
                time.sleep(0.5)
        try:
            ollama("POST", "/api/generate", model=model, keep_alive=0)      # it may still be loaded
        except OSError:
            pass
        try:
            ollama("DELETE", "/api/delete", model=model)
        except OSError as e:
            raise Problem(f"Ollama could not delete {model}. ({e})") from None
    finally:
        if started:
            started.terminate()


def ask_old(cfg):
    """Used by the installer, before the new download, so there is room for it."""
    if not sys.stdin or not sys.stdin.isatty():
        return
    for name, gb, files in old_models(cfg):
        print(f"\nAn old AI model is still here and not used any more: {name}, {gb:.1f} GB." +
              ("" if files else " Keep it if another program uses it too."))
        if input("Delete it for good? Type y and press Enter (just Enter keeps it): ").strip().lower() in ("y", "yes"):
            try:
                delete_old(name, files)
                print(f"Deleted, {gb:.1f} GB are free again.")
            except Problem as e:
                print(e)


def pick_window():
    from PySide6.QtWidgets import QApplication, QFileDialog
    app = QApplication.instance() or QApplication([])
    picked = QFileDialog.getExistingDirectory(None, "Choose a folder for the AI files")
    del app
    return picked


def ask(cfg, save, known):
    """Used by the installer. Asks only once."""
    now = folder(cfg)
    if known:
        if cfg.get("models") and not Path(now.anchor).exists():
            raise Problem(f"The AI files are in {now}, but that drive is not there. Plug it in or unlock it, then run this again.")
        print(f"The AI files are in {now}")
        return
    if not sys.stdin or not sys.stdin.isatty():
        return
    while True:
        print(f"\nWhere should the AI files go? They need about 35 GB. Pick an SSD, a hard disk makes the AI slow.\n"
              f"  1  {now}  ({free(now):.0f} GB free)\n"
              "  2  Pick a folder. A window opens, maybe behind this one.\n"
              "You can also type a folder, like D:\\AI")
        a = input("Type 1 or 2 and press Enter (just Enter is 1): ").strip().strip('"')
        if a in ("", "1"):
            save(cfg, models="")
            return
        picked = pick_window() if a == "2" else a if os.path.isabs(a) else ""
        if not picked:
            continue
        new = inside(picked)
        if same(new, now):
            save(cfg, models="")
            return
        try:
            files = copy(now, new, lambda d, t: print(f"\r  Moving {d:.1f} of {t:.1f} GB", end="", flush=True))
        except Problem as e:
            print(f"\n{e}")
            continue
        save(cfg, models=str(new))
        remove(now, files)
        print(f"\nThe AI files go in {new}")
        return


if __name__ == "__main__":
    import main
    path = main.HERE / "config.json"
    try:
        ask_old(main.load())
        ask(main.load(), main.save, path.exists() and "models" in json.loads(path.read_text(encoding="utf-8-sig")))
    except Problem as e:
        print(f"\n{e}")
        sys.exit(1)
