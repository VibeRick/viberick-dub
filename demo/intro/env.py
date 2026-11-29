"""Loudness envelope per track, one value per video frame, for the waveform in the intro film.

uv run --no-project python demo/intro/env.py     → demo/remotion/src/intro/env.json  {code: [0..1 per frame]}
"""
import array, json, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB, SRC = HERE.parent / "remotion/public", HERE.parent / "remotion/src/intro"
FPS, SR = 30, 12000


def envelope(path: Path) -> list[float]:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    pcm = array.array("h", raw)
    hop = SR // FPS
    rms = [(sum(x * x for x in pcm[i:i + hop]) / max(1, len(pcm[i:i + hop]))) ** 0.5 for i in range(0, len(pcm), hop)]
    top = sorted(rms)[int(len(rms) * 0.97)] or 1.0
    return [round(min(1.0, (v / top) ** 0.7), 3) for v in rms]


def main():
    data = json.loads((SRC / "intro.json").read_text())
    out = {t["code"]: envelope(PUB / (t["file"] or "intro/picture.mp4")) for t in data["tracks"]}
    (SRC / "env.json").write_text(json.dumps(out))
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
