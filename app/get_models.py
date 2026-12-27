"""Gets the ear and voice models once (about 1 GB on disk)."""
import shutil, tarfile

import storage

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
FILES = [("asr-models/silero_vad.onnx", "silero_vad.onnx"),
         ("asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2", "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"),
         ("tts-models/kokoro-multi-lang-v1_0.tar.bz2", "kokoro-multi-lang-v1_0")]


def complete(cfg):
    return all((storage.folder(cfg) / name).exists() for _, name in FILES)


def get(cfg, say=print):
    from engine import fetch
    home = storage.folder(cfg)
    home.mkdir(parents=True, exist_ok=True)
    for i, (url, name) in enumerate(FILES):
        if (home / name).exists():
            continue
        say("Getting the voice" if i == 2 else "Getting the ears")
        if not url.endswith(".bz2"):
            fetch(BASE + url, home / name, say=say)
            continue
        box = home / (name + ".tar.bz2")
        fetch(BASE + url, box, say=say)
        say("Unpacking, this takes a minute")
        tmp = home / "_unpack"
        shutil.rmtree(tmp, ignore_errors=True)
        with tarfile.open(box) as t:
            t.extractall(tmp, filter="data")
        (tmp / name).rename(home / name)
        shutil.rmtree(tmp, ignore_errors=True)
        box.unlink()
