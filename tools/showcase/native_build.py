"""Landing assets from the native (simple.py) runs on Jaeho's clip. Writes web/showcase/{hero,same}/ and native.json."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path.home() / "Code/hackathons/ai-builder-cup-2026"
OUT = ROOT / "sync-research/native/out"
RUN = ROOT / "viberick-dub/demo/intro/work/run"
WEB = ROOT / "viberick-dub-gpu/web/showcase"
FF = ["ffmpeg", "-y", "-loglevel", "error"]
T0, T1 = 77.7, 98.7          # hero: the hackathon lines (9, 10)
LINE_AT = 19.48              # "same sentence" + fits: 자연어만으로 … 하루도 안 돼서
NAMES = {"en": "English", "zh-Hans": "中文", "ms": "Bahasa Melayu", "ta": "தமிழ்", "hi": "हिन्दी", "ja": "日本語", "es": "Español"}
runs = {"en": OUT / "x_ko_en", **{l: OUT / f"z_ko_{l}" for l in NAMES if l != "en"}}
runs = {l: d for l, d in runs.items() if (d / "result.json").exists() and (d / "voice.wav").exists()}
print("languages:", list(runs))
R = {l: json.loads((d / "result.json").read_text()) for l, d in runs.items()}

# hero picture with the original sound
(WEB / "hero").mkdir(exist_ok=True)
subprocess.run([*FF, "-ss", str(T0), "-to", str(T1), "-i", str(RUN / "source.mp4"), "-vf", "scale=1920:-2", "-c:v", "libx264", "-crf", "25",
                "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
                str(WEB / "hero/picture.mp4")], check=True)
for old in (WEB / "hero").glob("dub.*.m4a"):
    old.unlink()
tracks = [{"name": "한국어 · original", "audio": None, "cues": []}]
src_lines = R["en"]["lines"]
tracks[0]["cues"] = [[round(max(0, l["at"] - T0), 2), round(min(l["end"], T1) - T0, 2), l["text"]] for l in src_lines if l["end"] > T0 and l["at"] < T1]
for l, d in runs.items():
    subprocess.run([*FF, "-ss", str(T0), "-to", str(T1), "-i", str(d / "voice.wav"), "-ss", str(T0), "-to", str(T1), "-i", str(RUN / "bed.wav"),
                    "-filter_complex", "[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0[v];[1:a]aresample=48000,volume=0.9[b];[v][b]amix=inputs=2:normalize=0,alimiter=limit=0.95",
                    "-c:a", "aac", "-b:a", "160k", str(WEB / f"hero/dub.{l}.m4a")], check=True)
    cues = [[round(max(0, x["start"] - T0), 2), round(min(x["start"] + x["dur"], T1) - T0, 2), x["tr"]] for x in R[l]["lines"]
            if x["start"] + x["dur"] > T0 and x["start"] < T1]
    tracks.append({"name": NAMES[l], "audio": f"showcase/hero/dub.{l}.m4a", "cues": cues})

# one sentence in every language
(WEB / "same").mkdir(exist_ok=True)
for old in (WEB / "same").glob("*.m4a"):
    old.unlink()
pick = lambda l: min(R[l]["lines"], key=lambda x: abs(x["at"] - LINE_AT))
s0 = pick("en")
subprocess.run([*FF, "-ss", str(s0["at"]), "-to", str(s0["end"]), "-i", str(RUN / "source.wav"), "-c:a", "aac", "-b:a", "128k", str(WEB / "same/ko.m4a")], check=True)
same = []
for l, d in runs.items():
    x = pick(l)
    subprocess.run([*FF, "-i", str(d / "fin" / f'{x["id"]:04d}.wav'), "-c:a", "aac", "-b:a", "128k", str(WEB / f"same/{l}.m4a")], check=True)
    same.append({"lang": l, "name": NAMES[l], "text": x["tr"], "dur": x["dur"], "goal": x["goal"], "at": x["at"], "end": x["end"],
                 "takes": x["takes"], "tempo": x.get("tempo")})

en = R["en"]
summ = {l: R[l]["summary"] for l in runs}
real = [[x["at"], x["end"], x["start"], round(x["start"] + x["dur"], 2)] for x in en["lines"] if x["at"] < 71]
(Path(__file__).parent / "native.json").write_text(json.dumps({
    "window": [T0, T1], "tracks": tracks, "same": same, "src_line": {"text": s0["text"], "said": s0["said"], "at": s0["at"], "end": s0["end"]},
    "context": en["context"], "tone": en["tone"], "note": {l: R[l]["note"] for l in runs}, "summary": summ, "real": real,
    "hack": [x for x in en["lines"] if x["id"] in (9, 10)], "lines_en": len(en["lines"]),
    "words": len(json.loads((RUN / "words.json").read_text()))}, ensure_ascii=False, indent=1))
print("ok")
