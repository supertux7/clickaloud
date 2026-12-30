"""Programs and games that are on this PC, also those that Windows does not list in the start menu, and other names people use for them."""
import os, re
from pathlib import Path

import limits

# What people say -> what it is really started with, the best one first. Only names that are installed count.
ALSO = {"minecraft": ["minecraft launcher", "prism launcher", "prismlauncher", "multimc", "modrinth app", "curseforge", "gdlauncher", "atlauncher", "lunar client",
                      "feather launcher", "badlion client", "minecraft for windows", "minecraft"],
        "roblox": ["roblox player", "roblox"], "prism": ["prism launcher", "prismlauncher"], "epic": ["epic games launcher"], "epic games": ["epic games launcher"],
        "photoshop": ["adobe photoshop"], "word": ["word", "microsoft word", "libreoffice writer"], "excel": ["excel", "microsoft excel", "libreoffice calc"],
        "powerpoint": ["powerpoint", "libreoffice impress"], "battle net": ["battle.net"], "ea": ["ea app", "ea"], "ubisoft": ["ubisoft connect"], "xbox": ["xbox"]}
ALSO["minecraft java"] = ALSO["minecraft java edition"] = ALSO["the game minecraft"] = ALSO["minecraft"]
NOT = re.compile(r"\b(uninst\w*|unins\d*|setup|installer|updater?|crash\w*|helper|redist\w*|vcredist|vc_redist|runtime|report\w*|service|elevat\w*|7z\w*|notification\w*|cli|"
                 r"driver|sdk|debug\w*|proxy|broker|worker|host|languagepack|redistributables?|proton|steam linux|steamvr performance|dedicated server|hotfix)\b", re.I)
PICKED = {}                                     # what the user picked for one of those names
RUN = "run:"                                    # behind it is a file or an address to start


def plain(name):
    return " ".join(re.findall(r"[a-z0-9+#.]+", name.lower())).strip(". ")


def spaced(name):
    """PrismLauncher -> Prism Launcher"""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def games(drives):
    """Installed Steam games, from Steam's own small files."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam = Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except (ImportError, OSError):
        return
    yield from steam_games(steam, drives)


def steam_games(steam, drives):
    places = {str(steam)}
    try:
        text = (steam / "steamapps" / "libraryfolders.vdf").read_text("utf-8", "replace")
        places |= {x.replace("\\\\", "\\") for x in re.findall(r'"path"\s+"([^"]+)"', text)}
    except OSError:
        pass
    for place in sorted(places):
        if limits.closed(place + "\\", drives):
            continue
        try:
            files = list((Path(place) / "steamapps").glob("appmanifest_*.acf"))
        except OSError:
            continue
        for f in files:
            try:
                text = f.read_text("utf-8", "replace")
            except OSError:
                continue
            name, number = re.search(r'"name"\s+"([^"]+)"', text), re.search(r'"appid"\s+"(\d+)"', text)
            if name and number and not NOT.search(name[1]):
                yield name[1], f"{RUN}steam://rungameid/{number[1]}"


def shortcuts():
    """Shortcuts on the desktop, games often only put one there."""
    home = Path.home()
    for base in {home / "Desktop", Path(os.environ.get("OneDrive") or home) / "Desktop", Path(os.environ.get("PUBLIC") or home) / "Desktop"}:
        try:
            for f in base.iterdir():
                if f.suffix.lower() == ".lnk" or f.suffix.lower() == ".url" and re.search(r"(?im)^URL=(steam|com\.epicgames|uplay|origin2?|battlenet)", f.read_text("utf-8", "replace")[:3000]):
                    yield f.stem, RUN + str(f)
        except OSError:
            continue


def registered():
    """What is in the list of installed programs, with the file that starts it."""
    try:
        import winreg
    except ImportError:
        return
    for root, path in ((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            with winreg.OpenKey(root, path) as all_:
                for i in range(winreg.QueryInfoKey(all_)[0]):
                    try:
                        with winreg.OpenKey(all_, winreg.EnumKey(all_, i)) as k:
                            name = str(winreg.QueryValueEx(k, "DisplayName")[0])
                            icon = str(winreg.QueryValueEx(k, "DisplayIcon")[0]).split(",")[0].strip("\" ")
                    except OSError:
                        continue
                    if icon.lower().endswith(".exe") and not NOT.search(Path(icon).stem.replace("_", " ")) and not NOT.search(name) and os.path.isfile(icon):
                        yield re.sub(r"\s+(?:version\s+)?v?\d+(\.\d+)+.*$|\s*\((?:x64|x86|64-bit|user|current user)[^)]*\)", "", name, flags=re.I), RUN + icon
        except OSError:
            continue


def folders():
    """Programs that only live in a folder: AppData\\Local\\Programs\\PrismLauncher\\prismlauncher.exe"""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Programs"
    try:
        for d in base.iterdir():
            same = re.sub(r"\W", "", d.name.lower())
            exe = next((x for x in d.glob("*.exe") if re.sub(r"\W", "", x.stem.lower()) == same), None) if d.is_dir() else None
            if exe:
                yield spaced(d.name), RUN + str(exe)
    except OSError:
        return


def found(menu, drives=(), log=print):
    """[(name, id)] of everything that is not in the start menu list yet."""
    have, out = {plain(n).replace(" ", "") for n, _ in menu}, []
    for source in (lambda: games(drives), shortcuts, registered, folders):
        try:
            for name, start in source():
                name = " ".join(name.split())
                key = plain(name).replace(" ", "")
                if key and key not in have and 1 < len(name) < 80 and not limits.closed(name, drives) and not limits.closed(start, drives):
                    have.add(key)
                    out.append((name, start))
        except Exception as e:
            log(f"hands: looking for programs: {e!r}")
    return out


def exact(name, menu):
    """The program that has exactly this name."""
    want = plain(name).replace(" ", "")
    return next(((n, i) for n, i in menu if plain(n).replace(" ", "") == want), None) if want else None


def picked(name, menu):
    """What the user picked for this name. That counts more than a program that is really called that."""
    want = re.sub(r"^(the|my) | (game|app|launcher|java|java edition)$", "", plain(name))
    mine = PICKED.get(plain(name)) or PICKED.get(want)
    return next(((n, i) for n, i in menu if n == mine), None) if mine else None


def other(name, menu):
    """The installed program behind another name: Minecraft -> Prism Launcher. None if there is none."""
    want = re.sub(r"^(the|my) | (game|app|launcher)$", "", plain(name))
    hit = picked(name, menu)
    if hit:
        return hit
    for x in ALSO.get(plain(name)) or ALSO.get(want) or ():
        hit = next(((n, i) for n, i in menu if plain(n).replace(" ", "") == plain(x).replace(" ", "")), None)
        if hit:
            return hit
    return None
