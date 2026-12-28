"""Looks for a newer version on GitHub, downloads its Setup and starts it when the user says so."""
import json, re, subprocess, urllib.error, urllib.request
from pathlib import Path

import engine

REPO = "supertux7/clickaloud"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=15"
FROM = f"https://github.com/{REPO}/releases/download/"


def number(text):
    """"1.0.0 beta 2" and "v1.0.0-beta2" become (1, 0, 0, 0, 2). A finished version counts more than its betas."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)(?:[ .-]*(alpha|beta|rc)[ .-]*(\d*))?", text or "", re.I)
    return (int(m[1]), int(m[2]), int(m[3]), 0 if m[4] else 1, int(m[5] or 0)) if m else (0, 0, 0, 0, 0)


def newest(now):
    """{version, url, size, sha, file} of the newest release, or None if this is the newest. Only files from our own releases that can be checked."""
    ask = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "Clickaloud"})
    with urllib.request.urlopen(ask, timeout=20) as r:
        every = json.load(r)
    best = None
    for x in every:
        if x.get("draft"):
            continue
        for a in x.get("assets") or []:
            sha, n = str(a.get("digest") or ""), number(x.get("tag_name"))
            if not re.fullmatch(r"ClickaloudSetup[\w.-]*\.exe", a.get("name") or "", re.I) or not re.fullmatch(r"sha256:[0-9a-f]{64}", sha) or \
                    not str(a.get("browser_download_url")).startswith(FROM):
                continue
            if n > number(now) and (not best or n > best[0]):
                best = n, {"version": re.sub(r"(alpha|beta|rc)[ .-]*(?=\d)", r"\1 ", x["tag_name"].lstrip("v").replace("-", " ")), "url": a["browser_download_url"], "size": int(a["size"]), "sha": sha[7:], "file": a["name"]}
    return best[1] if best else None


def get(new, folder):
    """Downloads the Setup and checks it. Returns the file."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / new["file"]
    for old in folder.glob("*.exe*"):
        if old.name not in (file.name, file.name + ".part"):
            old.unlink(missing_ok=True)
    file.unlink(missing_ok=True)                # always a checked one
    engine.fetch(new["url"], file, new["size"], new["sha"], lambda *a, **k: None)
    return file


def install(file):
    """Setup closes the app, puts the new version in and opens it again."""
    subprocess.Popen([str(file), "/S", "/UPDATE"], creationflags=0x8 | 0x200, close_fds=True)
