"""Ears and mouth. Everything runs on this PC."""
import queue, re, threading, time
from pathlib import Path

import numpy as np
import sherpa_onnx

HZ, FRAME = 16000, 512
# A sentence that ends like this is not over yet, the user is only thinking
UNFINISHED = re.compile(r"\b(and|then|to|the|a|an|for|in|on|of|with|my|that|or|but|open|search|type|into|from|called|named|at|by|is|um|uh|like|please open|go)\W*$", re.I)


def tone(up):
    """Two short notes: going up means the microphone is on, going down means it is off."""
    t = np.arange(int(24000 * 0.09)) / 24000
    fade = np.minimum(1, np.minimum(t, t[::-1]) / 0.012)
    notes = [np.sin(2 * np.pi * hz * t) * fade * 0.16 for hz in ((520, 780) if up else (780, 520))]
    return np.concatenate(notes).astype(np.float32)


class Speech:
    def __init__(self, voice, models, threads=4):
        s, parts = sherpa_onnx, ("sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8", "kokoro-multi-lang-v1_0", "silero_vad.onnx")
        models = Path(models)
        if not all((models / p).exists() for p in parts):       # sherpa would close the whole app
            raise FileNotFoundError(f"The voice files are not in {models}. Close the app and open it again.")
        p = str(models / "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8") + "/"
        self.rec = s.OfflineRecognizer.from_transducer(
            encoder=p + "encoder.int8.onnx", decoder=p + "decoder.int8.onnx", joiner=p + "joiner.int8.onnx",
            tokens=p + "tokens.txt", num_threads=threads, model_type="nemo_transducer")
        k = str(models / "kokoro-multi-lang-v1_0") + "/"
        self.tts = s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(
            num_threads=threads, kokoro=s.OfflineTtsKokoroModelConfig(
                model=k + "model.onnx", voices=k + "voices.bin", tokens=k + "tokens.txt",
                data_dir=k + "espeak-ng-data", lang="en-us"))))
        v = s.VadModelConfig()
        v.silero_vad.model = str(models / "silero_vad.onnx")
        v.silero_vad.min_silence_duration = v.silero_vad.min_speech_duration = 0.05
        v.sample_rate = HZ
        self.vad, self.voice, self.hz = s.VadModel.create(v), voice, self.tts.sample_rate

    def hear(self, x):
        """Quiet voices are made louder first, and a bit of silence around it keeps the first and last word."""
        x = x - x.mean()
        loud = float(np.percentile(np.abs(x), 99.7)) if len(x) else 0
        if loud > 0.0008:
            x = np.clip(x * min(25.0, 0.45 / loud), -1, 1)
        x = np.concatenate([np.zeros(3200), x, np.zeros(6400)]).astype(np.float32)
        st = self.rec.create_stream()
        st.accept_waveform(HZ, x)
        self.rec.decode_stream(st)
        return st.result.text.strip()

    def make(self, text):
        text = re.sub(r"https?://\S+", "a link", text)
        text = re.sub(r"[*_#`~|<>\[\]{}]", "", text)[:600]
        return np.asarray(self.tts.generate(text, sid=self.voice, speed=1.08).samples, np.float32)


class Ears(threading.Thread):
    """Turns the microphone into sentences. Calls heard(text) for each one."""

    def __init__(self, speech, heard, gain=1.0, early=None):
        """early(text) gets it after a very short pause already, and returns True if that was a whole command."""
        super().__init__(daemon=True)
        self.speech, self.heard, self.gain, self.early = speech, heard, gain, early
        self.mic, self.deaf_until, self.failed, self.level = queue.Queue(), 0.0, None, 0.0

    def feed(self, x):
        x = np.clip(x * self.gain, -1, 1).astype(np.float32)
        self.level = max(self.level * 0.85, float(np.sqrt((x ** 2).mean())) * 5)      # moves the logo
        self.mic.put((time.time(), x))

    def run(self):
        try:
            self.loop()
        except Exception as e:
            self.failed = repr(e)

    def loop(self):
        pre, buf, run, quiet, voiced, text, at, need = [], [], 0, 0, 0, None, 0, 22
        while True:
            t, f = self.mic.get()
            if t < self.deaf_until:             # do not listen to its own voice
                pre, buf, run, quiet, voiced, text = [], [], 0, 0, 0, None
                continue
            sp = self.speech.vad.is_speech(f)
            if not buf:
                pre = (pre + [f])[-20:]
                run = run + 1 if sp else 0
                if run >= 4:
                    buf, quiet, voiced, text, need = list(pre), 0, run, None, 22
                continue
            buf.append(f)
            quiet = 0 if sp else quiet + 1
            voiced += sp
            if quiet == 11 and voiced >= 7:     # 0.35 s: understand it now, so nothing has to be done after the pause
                text, at = self.speech.hear(np.concatenate(buf)), voiced
                need = 50 if UNFINISHED.search(text) else 22
                if text and self.early and self.early(text):
                    pre, buf, run = [], [], 0
                    continue
            if quiet >= need or len(buf) > 940:         # 0.7 s of silence, 1.6 s in the middle of a sentence, or 30 s of talking
                if voiced >= 7 and (text is None or at != voiced):
                    text = self.speech.hear(np.concatenate(buf))
                pre, buf, run = [], [], 0
                if text and voiced >= 7:
                    self.heard(text)


def record_all(sd, seconds):
    """Record from every microphone at once. Returns {name: samples}."""
    apis, streams, got = sd.query_hostapis(), [], {}
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] != sd.default.hostapi or d["max_input_channels"] < 1 or "Mapper" in d["name"]:
            continue
        chunks = []
        try:
            s = sd.InputStream(samplerate=HZ, blocksize=FRAME, channels=1, dtype="float32", device=i,
                               callback=lambda x, n, t, st, c=chunks: c.append(x[:, 0].copy()))
            s.start()
        except Exception:
            continue                            # unplugged or used by something else
        streams.append(s)
        got[f"{d['name']}, {apis[d['hostapi']]['name']}"] = chunks
    time.sleep(seconds)
    for s in streams:
        s.stop()
        s.close()
    return {n: np.concatenate(c) for n, c in got.items() if c}


def pick_mic(recordings, speech):
    """Return (name, gain) of the microphone that heard the person best, or None."""
    best = None
    for name, x in recordings.items():
        x = x - x.mean()
        peak = float(np.percentile(np.abs(x), 99.5))
        gain = min(30.0, max(1.0, 0.3 / peak)) if peak > 0.0003 else 1.0
        y = np.clip(x * gain, -1, 1).astype(np.float32)
        speech.vad.reset()
        n = sum(speech.vad.is_speech(y[i:i + FRAME]) for i in range(0, len(y) - FRAME + 1, FRAME))
        text = speech.hear(y) if n >= 7 else ""
        print(f"  {name}: " + (f'heard "{text}"' if text else "nothing"))
        if text and (best is None or (n, peak) > best[0]):
            best = ((n, peak), name, round(gain, 1))
    speech.vad.reset()
    return best[1:] if best else None
