"""Line gap: of the time the speaker is saying a line, how much the dub is silent. Same lines for every system.

  L = the source's lines: [start, end] of each line, from Chirp's word times (pauses inside a line count as line time)
  D = dub speech: Silero VAD on the dub's voice track, pauses shorter than 0.3 s counted as speech
  line_gap = |L and not D| / |L|            (lower is better)
  late     = median delay from a line's start to the first dub speech inside it (seconds)

  python line_gap.py <lines json> <dub voice track>...      lines json: units.json [{start,end}] or simple.py result.json
Output: one JSON line per dub."""
import json, subprocess, sys, tempfile
import numpy as np, soundfile as sf, torch

SR, HOP, BRIDGE, T = 16000, 0.01, 0.3, 180.0
model, utils = torch.hub.load("snakers4/silero-vad", "silero_vad", trust_repo=True)


def lines(path):
    d = json.load(open(path))
    rows = d["lines"] if isinstance(d, dict) else d
    return [(r.get("at", r.get("start")), r["end"]) for r in rows if r["end"] > r.get("at", r.get("start"))]


def speech(path):
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-t", str(T), "-i", str(path), "-ac", "1", "-ar", str(SR), f.name], check=True)
        w = sf.read(f.name, dtype="float32")[0]
    ts = utils[0](torch.from_numpy(w), model, sampling_rate=SR, min_silence_duration_ms=150, min_speech_duration_ms=120)
    m, last = np.zeros(int(T / HOP) + 1, bool), None
    for t in ts:
        a, b = t["start"] / SR, t["end"] / SR
        if last is not None and a - last < BRIDGE:
            a = last
        m[int(a / HOP):int(b / HOP)] = True
        last = b
    return m


def line_gap(L, d):
    miss = tot = 0
    late = []
    for a, b in L:
        i, j = int(a / HOP), min(int(b / HOP), len(d))
        if j <= i:
            continue
        seg = d[i:j]
        tot += j - i
        miss += int((~seg).sum())
        on = np.flatnonzero(seg)
        late.append((on[0] if len(on) else j - i) * HOP)
    return {"line_gap": round(miss / max(tot, 1), 3), "late_median": round(float(np.median(late)), 2), "line_s": round(tot * HOP, 1), "lines": len(L)}


if __name__ == "__main__":
    L = lines(sys.argv[1])
    for p in sys.argv[2:]:
        print(json.dumps({"dub": p, **line_gap(L, speech(p))}), flush=True)
