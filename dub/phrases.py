"""Phrase-level timing: the dub keeps the speaker's own pauses (prosodic alignment).

Source side: force-align the proofread line on the source vocal stem (MMS, 1,100+ languages via
romanization) and split it at real pauses into phrases with times. Non-verbal tags ("[laughter]") become
their own phrases and are later filled with the speaker's original audio.

Dub side: the translator returns one target phrase per source phrase. After TTS speaks the whole line at
natural speed, the take is force-aligned, cut between phrases (never inside a word) and re-spaced so each
phrase starts where the speaker started it. Speech is never stretched; only silences move.
"""
import array
import re
import threading
import unicodedata
import wave
from functools import cache
from pathlib import Path

PAUSE = 0.25        # a source gap this long is a pause the dub must mirror
MAX_PHRASES = 4     # more pieces than this sounds chopped; merge the shortest gaps first
MIN_GAP = 0.06      # silence kept between two dub phrases that collide
FADE = 0.008
SR = 16000          # aligner rate
_TAG = re.compile(r"^\[[^\]]+\]$")
_LATIN = {"en", "fr", "es", "de", "it", "pt", "id", "ms", "vi", "tr", "nl", "pl", "sv", "tl", "sw", "ro", "cs"}
_lock = threading.Lock()


@cache
def _load_bundle():
    import torch  # noqa: F401  heavy: only when phrase timing is on
    from torchaudio.pipelines import MMS_FA
    return MMS_FA, MMS_FA.get_model(with_star=False).eval(), MMS_FA.get_dict()


def _bundle():
    # The lock only guards the first load (four language threads would otherwise load the model four times).
    # Inference itself runs without it: the eval-mode model is read-only, and languages aligning one at a
    # time made placement ~1.8x slower (same output, byte for byte; docs/research/2026-11-28-gpu-separation.md).
    with _lock:
        return _load_bundle()


@cache
def _uroman():
    import uroman
    return uroman.Uroman()


def is_tag(text: str) -> bool:
    return bool(_TAG.match(text.strip()))


def _tokens(text: str, lang: str) -> list[str]:
    """Words of a phrase in aligner characters. CJK without spaces: one token per character."""
    if lang not in _LATIN:
        if lang in ("ja", "zh-Hans", "zh-Hant", "th"):
            text = " ".join(ch for ch in text if not ch.isspace())
        text = _uroman().romanize_string(text)
    d = _bundle()[2]
    out = []
    for w in text.split():
        w = unicodedata.normalize("NFKD", w.lower())
        w = "".join(c for c in w if c in d and c not in "-*")
        if w:
            out.append(w)
    return out


def _load16(path: Path, t0: float = 0.0, t1: float | None = None):
    import soundfile as sf
    import torch
    import torchaudio
    info = sf.info(str(path))
    a = int(t0 * info.samplerate)
    b = None if t1 is None else int(t1 * info.samplerate)
    x, sr = sf.read(str(path), start=a, stop=b, dtype="float32", always_2d=True)
    x = torch.from_numpy(x.mean(axis=1))[None]
    return torchaudio.functional.resample(x, sr, SR)[0]


def _align(wave16, token_groups: list[list[str]]) -> list[list[tuple[float, float]]] | None:
    """Per group, the (start, end) of each token in seconds from the start of wave16."""
    import torch
    import torchaudio.functional as F
    _, model, d = _bundle()
    flat = [t for g in token_groups for t in g]
    if not flat:
        return None
    ids = [d[c] for t in flat for c in t]
    with torch.inference_mode():
        emission, _ = model(wave16[None])
    if emission.shape[1] < len(ids) + 1:
        return None
    ali, scores = F.forced_align(emission, torch.tensor([ids], dtype=torch.int32), blank=0)
    spans = F.merge_tokens(ali[0], scores[0].exp())
    ratio = wave16.shape[0] / emission.shape[1] / SR
    out, i = [], 0
    for g in token_groups:
        cur = []
        for t in g:
            ws = spans[i:i + len(t)]
            i += len(t)
            cur.append((ws[0].start * ratio, ws[-1].end * ratio))
        out.append(cur)
    return out


def source_phrases(unit: dict, vocals: Path, lang: str) -> list[dict]:
    """[{text, start, end, tag}] for one source line; a single phrase if alignment fails."""
    whole = [{"text": unit["text"], "start": unit["start"], "end": unit["end"], "tag": False}]
    words = re.findall(r"\[[^\]]+\]|\S+", unit["text"])
    if not words:
        return whole
    groups = [_tokens(w, lang) if not is_tag(w) else [re.sub(r"[^a-z]", "", w.lower()) or "a"] for w in words]
    # Words the aligner cannot spell (digits, symbols) ride along with the next alignable word, so the
    # phrase text never loses them ("200 episodes" must not become "episodes").
    keep, carry = [], []
    for w, g in zip(words, groups):
        if g:
            keep.append((" ".join(carry + [w]), g))
            carry = []
        else:
            carry.append(w)
    if carry and keep:
        keep[-1] = (keep[-1][0] + " " + " ".join(carry), keep[-1][1])
    if not keep:
        return whole
    t0 = max(0.0, unit["start"] - 0.5)
    try:
        spans = _align(_load16(vocals, t0, unit["end"] + 0.6), [g for _, g in keep])
    except Exception:  # noqa: BLE001  alignment is an improvement, never a requirement
        spans = None
    if not spans:
        return whole
    timed = [(w, t0 + s[0][0], t0 + s[-1][1]) for (w, _), s in zip(keep, spans)]
    # Split at pauses and around tags.
    cuts = []
    for k in range(1, len(timed)):
        gap = timed[k][1] - timed[k - 1][2]
        if is_tag(timed[k][0]) or is_tag(timed[k - 1][0]):
            cuts.append((99.0, k))
        elif gap >= PAUSE:
            cuts.append((gap, k))
    cuts = sorted(cuts, reverse=True)[:MAX_PHRASES - 1]
    bounds = [0] + sorted(k for _, k in cuts) + [len(timed)]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        seg = timed[a:b]
        text = " ".join(w for w, _, _ in seg)
        out.append({"text": text, "start": round(seg[0][1], 3), "end": round(seg[-1][2], 3), "tag": is_tag(text)})
    return out


def _pcm24(path: Path) -> array.array:
    with wave.open(str(path)) as w:
        assert w.getframerate() == 24000 and w.getnchannels() == 1
        return array.array("h", w.readframes(w.getnframes()))


def _fade(x: array.array, rate: int = 24000) -> array.array:
    n = min(len(x) // 2, int(FADE * rate))
    for i in range(n):
        x[i] = int(x[i] * i / n)
        x[-1 - i] = int(x[-1 - i] * i / n)
    return x


def _vocal_slice(vocals: Path, t0: float, t1: float) -> array.array:
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    info = sf.info(str(vocals))
    x, sr = sf.read(str(vocals), start=int(t0 * info.samplerate), stop=int(t1 * info.samplerate),
                    dtype="float32", always_2d=True)
    y = resample_poly(x.mean(axis=1), 24000, sr)
    return array.array("h", (np.clip(y, -1, 1) * 32767).astype("int16").tobytes())


def respace(tts: Path, target: list[str], src: list[dict], vocals: Path, lang: str, out: Path) -> dict | None:
    """Cut the natural-speed take at phrase boundaries and lay each phrase at its source offset.

    Returns stats, or None when the take cannot be cut cleanly (the caller keeps the plain take)."""
    if len(target) != len(src) or len(src) < 2 and not any(p["tag"] for p in src):
        return None
    speak = [(k, _tokens(t, lang)) for k, t in enumerate(target) if not src[k]["tag"] and t.strip()]
    speak = [(k, g) for k, g in speak if g]
    if not speak:
        return None
    try:
        spans = _align(_load16(tts), [g for _, g in speak])
    except Exception:  # noqa: BLE001
        return None
    if not spans:
        return None
    pcm = _pcm24(tts)
    total = len(pcm) / 24000
    pieces = {}
    bounds = [(s[0][0], s[-1][1]) for s in spans]
    for j, (k, _) in enumerate(speak):
        a = 0.0 if j == 0 else (bounds[j - 1][1] + bounds[j][0]) / 2
        b = total if j == len(speak) - 1 else (bounds[j][1] + bounds[j + 1][0]) / 2
        pieces[k] = _fade(pcm[int(a * 24000):int(b * 24000)])
    origin = src[0]["start"]
    buf, cursor, stats, files = array.array("h"), 0.0, [], []
    for k, p in enumerate(src):
        audio = pieces.get(k)
        if audio is None and p["tag"]:
            audio = _fade(_vocal_slice(vocals, p["start"], p["end"]))
        if audio is None:
            continue
        piece = out.with_name(f"{out.stem}.p{k}.wav")
        with wave.open(str(piece), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
            w.writeframes(audio.tobytes())
        files.append((p["start"], piece))
        at = max(p["start"] - origin, cursor + (MIN_GAP if buf else 0.0))
        pad = int(at * 24000) - len(buf)
        if pad > 0:
            buf.extend([0] * pad)
        buf.extend(audio)
        cursor = len(buf) / 24000
        stats.append({"k": k, "src_dur": round(p["end"] - p["start"], 3), "dub_dur": round(len(audio) / 24000, 3),
                      "late": round(at - (p["start"] - origin), 3), "tag": p["tag"]})
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes(buf.tobytes())
    return {"phrases": stats, "dur": round(len(buf) / 24000, 3), "pieces": files}
