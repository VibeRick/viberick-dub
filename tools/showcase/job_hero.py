"""Landing hero + "same sentence" clips from one finished job's private workspace.

  uv run python -m tools.showcase.job_hero <job_id> <workspace dir> [t0 t1]

The workspace is gs://viberick-dub-lab/workspaces/<job_id>/initial.tar.gz, unpacked. Each dub is the job's own
voice timeline (dub/<lang>.voice.wav) over the job's bed only when the job kept one (no bed.skip), plus the same
room tone the product uses. Cues are the job's own timeline rows."""
import json, subprocess, sys
from pathlib import Path

from dub import mix

WEB = Path(__file__).resolve().parents[2] / "web" / "showcase"
FF = ["ffmpeg", "-y", "-loglevel", "error"]
NAMES = {"en": "English", "zh-Hans": "中文", "ms": "Bahasa Melayu", "ta": "தமிழ்", "hi": "हिन्दी", "ja": "日本語", "es": "Español",
         "ko": "한국어", "fr": "Français", "de": "Deutsch", "id": "Bahasa Indonesia", "pt": "Português", "vi": "Tiếng Việt", "th": "ไทย", "ar": "العربية"}
ORDER = ["en", "zh-Hans", "hi", "es", "ja", "ms", "ta"]


def main(job: str, ws: Path, t0: float = 77.7, t1: float = 98.7) -> None:
    rep = json.loads((ws / "out" / "report.json").read_text())
    langs = sorted([r["lang"] for r in rep["langs"]], key=lambda l: ORDER.index(l) if l in ORDER else 99)
    us = json.loads((ws / "units.json").read_text())
    bed = None if (ws / "bed.skip").exists() else next((p for p in (ws / "bed.wav", ws / "no_vocals.wav") if p.exists()), None)
    if bed and (ws / "vocals.wav").exists() and mix.bed_gap_db(ws / "vocals.wav", bed) > mix.BED_FLOOR_DB:   # jobs from before bed.skip
        bed = None
    hero = WEB / "hero"
    for old in hero.glob("dub.*.m4a"):
        old.unlink()
    subprocess.run([*FF, "-ss", str(t0), "-to", str(t1), "-i", str(ws / "source.mp4"), "-vf", "scale=1920:-2", "-c:v", "libx264", "-crf", "25",
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
                    str(hero / "picture.mp4")], check=True)
    inside = lambda a, b: b > t0 and a < t1
    tracks = [{"name": "한국어 · original", "audio": None,
               "cues": [[round(max(0, u["start"] - t0), 2), round(min(u["end"], t1) - t0, 2), u["text"]] for u in us if inside(u["start"], u["end"])]}]
    for l in langs:
        ins = ["-ss", str(t0), "-to", str(t1), "-i", str(ws / "dub" / f"{l}.voice.wav")]
        if bed:
            ins += ["-ss", str(t0), "-to", str(t1), "-i", str(bed)]
        fc = ("[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0[v];" + ("[1:a]aresample=48000[b];" if bed else "")
              + f"{mix.ROOM_TONE},pan=stereo|c0=c0|c1=c0[t];" + ("[v][b][t]amix=inputs=3" if bed else "[v][t]amix=inputs=2")
              + f":normalize=0:duration=first,{mix.PEAK_GUARD}")
        subprocess.run([*FF, *ins, "-filter_complex", fc, "-c:a", "aac", "-b:a", "160k", str(hero / f"dub.{l}.m4a")], check=True)
        rows = json.loads((ws / "dub" / f"{l}.json").read_text())["rows"]
        cues = [[round(max(0, r["dub_start"] - t0), 2), round(min(r["dub_end"], t1) - t0, 2), r["text"]]
                for r in rows if r["text"] and inside(r["dub_start"], r["dub_end"])]
        tracks.append({"name": NAMES.get(l, l), "audio": f"showcase/hero/dub.{l}.m4a", "cues": cues})
    js = (WEB.parent / "showcase.js").read_text()
    head, rest = js.split("const D = ", 1)
    body, tail = rest.split(";\n", 1)
    D = json.loads(body)
    D["hero"]["tracks"] = tracks
    (WEB.parent / "showcase.js").write_text(head + "const D = " + json.dumps(D, ensure_ascii=False) + ";\n" + tail)
    print(job, "bed" if bed else "no bed (residue dropped)", [t["name"] for t in tracks])
    for t in tracks:
        print(t["name"], t["cues"])


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), *map(float, sys.argv[3:5]))
