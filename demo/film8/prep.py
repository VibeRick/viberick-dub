"""Narration (his cloned voice, checked by the product's own listening check) and assets for the v8 scenes.

PYTHONPATH=. uv run python demo/film8/prep.py
"""
import array, json, re, shutil, subprocess
from pathlib import Path

from dub import check, config, voice

HERE = Path(__file__).resolve().parent
PUB, SRC = HERE.parent / "remotion/public/film8", HERE.parent / "remotion/src/film8"
RUN, FIXED = HERE.parent / "intro/work/run", HERE.parent / "intro/work/run-fixed"
FPS, SR = 30, 12000


def envelope(path, a=None, b=None):
    cut = ["-ss", str(a), "-to", str(b)] if a is not None else []
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", *cut, "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    pcm = array.array("h", raw)
    hop = SR // FPS
    rms = [(sum(x * x for x in pcm[i:i + hop]) / max(1, len(pcm[i:i + hop]))) ** 0.5 for i in range(0, len(pcm), hop)]
    top = sorted(rms)[int(len(rms) * 0.97)] or 1.0
    return [round(min(1.0, (v / top) ** 0.7), 3) for v in rms]


POD_JOB, POD_A, POD_B = "bc3_IC_5P_I-8e7f90", 36.3, 52.7


def podcast():
    """Two NASA hosts: picture, Spanish dub, who speaks when, and why Gemini cast each voice."""
    import urllib.request
    ws = HERE.parent / "intro/work/ws-nasa"
    base = f"https://storage.googleapis.com/viberick-dub-public/jobs/{POD_JOB}/"
    raw = HERE / "raw"; raw.mkdir(exist_ok=True)
    for n in ("video.orig.mp4", "dub.es.m4a", "subs.es.vtt"):
        if not (raw / n).exists():
            urllib.request.urlretrieve(base + n, raw / n)
    ff = ["ffmpeg", "-y", "-loglevel", "error", "-ss", str(POD_A), "-to", str(POD_B)]
    subprocess.run([*ff, "-i", str(raw / "video.orig.mp4"), "-vf", "scale=-2:1080", "-r", "30", "-c:v", "libx264", "-crf", "18", "-g", "15",
                    "-c:a", "aac", "-b:a", "160k", str(PUB / "pod.mp4")], check=True)
    subprocess.run([*ff, "-i", str(raw / "dub.es.m4a"), "-c:a", "aac", "-b:a", "160k", str(PUB / "pod.es.m4a")], check=True)
    us = [u for u in json.loads((ws / "units.json").read_text()) if u["end"] > POD_A and u["start"] < POD_B]
    cast = json.loads((ws / "cast.json").read_text())
    cues = []
    for m in re.finditer(r"(\d+):(\d+):(\d+)[.,](\d+) --> (\d+):(\d+):(\d+)[.,](\d+)\n(.+?)(?:\n\n|\Z)", (raw / "subs.es.vtt").read_text(), re.S):
        g = m.groups(); s0 = int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000; e0 = int(g[5]) * 60 + int(g[6]) + int(g[7]) / 1000
        if e0 > POD_A and s0 < POD_B:
            cues.append({"from": round(max(0, s0 - POD_A), 2), "to": round(min(POD_B, e0) - POD_A, 2), "text": " ".join(g[8].split())})
    spk = sorted({u["spk"] for u in us}, key=lambda k: -cast[k]["seconds"])
    return {"seconds": round(POD_B - POD_A, 2),
            "speakers": [{"key": k, "voice": cast[k]["voice"], "why": cast[k]["why"]} for k in spk],
            "lines": [{"spk": spk.index(u["spk"]), "from": round(max(0, u["start"] - POD_A), 2), "to": round(min(POD_B, u["end"]) - POD_A, 2)} for u in us],
            "cues": cues}


MUS_A, MUS_B, MUS_C = 14.8, 21.8, 28.0      # lead-in (original mix) · the passage played twice (music only, then the dub)


def music():
    """NASA podcast intro: the same six seconds as music only, then as the Spanish dub over that music."""
    ws = HERE.parent / "intro/work/ws-nasa"
    raw = HERE / "raw"
    ff = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run([*ff, "-ss", str(MUS_A), "-to", str(MUS_C), "-i", str(raw / "video.orig.mp4"), "-vf", "scale=-2:1080", "-r", "30", "-c:v", "libx264",
                    "-crf", "18", "-g", "15", "-c:a", "aac", "-b:a", "160k", str(PUB / "mus.mp4")], check=True)
    subprocess.run([*ff, "-ss", str(MUS_B), "-to", str(MUS_C), "-i", str(ws / "bed.wav"), "-c:a", "aac", "-b:a", "160k", str(PUB / "mus.bed.m4a")], check=True)
    subprocess.run([*ff, "-ss", str(MUS_B), "-to", str(MUS_C), "-i", str(raw / "dub.es.m4a"), "-c:a", "aac", "-b:a", "160k", str(PUB / "mus.es.m4a")], check=True)
    cues = []
    for m in re.finditer(r"(\d+):(\d+):(\d+)[.,](\d+) --> (\d+):(\d+):(\d+)[.,](\d+)\n(.+?)(?:\n\n|\Z)", (raw / "subs.es.vtt").read_text(), re.S):
        g = m.groups(); s0 = int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000; e0 = int(g[5]) * 60 + int(g[6]) + int(g[7]) / 1000
        if e0 > MUS_B and s0 < MUS_C:
            cues.append({"from": round(max(0, s0 - MUS_B), 2), "to": round(min(MUS_C, e0) - MUS_B, 2), "text": " ".join(g[8].split())})
    return {"lead": round(MUS_B - MUS_A, 2), "pass": round(MUS_C - MUS_B, 2), "cues": cues,
            "voice": envelope(ws / "vocals.wav", MUS_B, MUS_C), "bed": envelope(ws / "bed.wav", MUS_B, MUS_C),
            "dub": envelope(ws / "dub/es.voice.wav", MUS_B, MUS_C)}


def main():
    PUB.mkdir(parents=True, exist_ok=True); SRC.mkdir(parents=True, exist_ok=True)
    lines = dict(re.findall(r"^([A-Z]) — (.+)$", (HERE / "SCRIPT.md").read_text(), re.M))
    manp = HERE / "narration.json"
    man = json.loads(manp.read_text()) if manp.exists() else {}
    for key, text in lines.items():
        if man.get(key, {}).get("text") == text and (PUB / f"n{key}.wav").exists():
            continue
        for attempt in range(3):
            p = PUB / f"n{key}.wav"
            voice.synth(text, p, voice_id=config.VOICE_ID, lang="en")
            v = check.check(p, text, "en", text, "en")
            ok = all(v.get(k) is True for k in ("language_ok", "content_ok", "meaning_ok"))
            print(key, attempt, round(voice.duration(p), 2), ok, v.get("issue", ""), flush=True)
            if ok:
                break
        man[key] = {"text": text, "seconds": round(voice.duration(p), 2), "ok": ok}
        manp.write_text(json.dumps(man, ensure_ascii=False, indent=1))
    us = {u["id"]: u for u in json.loads((RUN / "units.json").read_text())}
    rows = {r["id"]: r for r in json.loads((RUN / "dub/en.json").read_text())["rows"]}
    fixes = []
    for i in (4, 18):
        shutil.copy2(RUN / f"dub/en/attempts/{i:04d}/check-0.wav", PUB / f"bad{i}.wav")
        shutil.copy2(RUN / f"dub/en/{i:04d}.wav", PUB / f"good{i}.wav")
        acts = rows[i]["actions"]
        bad = next(a for a in acts if a["do"] == "check" and not a["ok"])
        fixes.append({"id": i, "source": us[i]["text"], "first": bad["text"], "issue": bad["issue"], "final": rows[i]["text"],
                      "badSec": round(voice.duration(PUB / f"bad{i}.wav"), 2), "goodSec": round(voice.duration(PUB / f"good{i}.wav"), 2),
                      "badEnv": envelope(PUB / f"bad{i}.wav"), "goodEnv": envelope(PUB / f"good{i}.wav")})
    # Timing picture: the 13-second window of the automatic (unedited) English dub whose speech overlaps the source best.
    src, dub = envelope(RUN / "vocals.wav", 0, 178), envelope(RUN / "dub/en.voice.wav", 0, 178)
    n = min(len(src), len(dub)); win = 13 * FPS
    def iou(i):
        x = [v > 0.12 for v in src[i:i + win]]; y = [v > 0.12 for v in dub[i:i + win]]
        return sum(p and q for p, q in zip(x, y)) / max(1, sum(p or q for p, q in zip(x, y)))
    best = max(range(0, n - win, 15), key=iou)
    print("timing window", round(best / FPS, 1), "s  IoU", round(iou(best), 2), " whole clip", round(sum((u > .12) and (v > .12) for u, v in zip(src, dub)) / max(1, sum((u > .12) or (v > .12) for u, v in zip(src, dub))), 2))
    data = {"narration": {k: v["seconds"] for k, v in man.items()}, "fixes": fixes,
            "timing": {"seconds": 13, "from": round(best / FPS, 1), "src": src[best:best + win], "dub": dub[best:best + win]}}
    data["podcast"] = podcast()
    data["music"] = music()
    (SRC / "data.json").write_text(json.dumps(data, ensure_ascii=False))
    print({k: v for k, v in data["narration"].items()}, [(x["id"], x["badSec"], x["goodSec"], x["issue"]) for x in fixes])


if __name__ == "__main__":
    main()
