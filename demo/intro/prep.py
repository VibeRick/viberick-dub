"""Assets for the 'one voice, every language' intro (demo/remotion Intro125).

uv run --no-project python demo/intro/prep.py --master <file> --start 78.7 --end 99.2 <job_id> [<job_id> ...]
Downloads the public outputs of finished live jobs of the same video, cuts the segment, and writes
demo/remotion/public/intro/* and demo/remotion/src/intro/intro.json. Beats are edited by hand in beats.json.
"""
import argparse, json, re, subprocess, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB, SRC = HERE.parent / "remotion/public/intro", HERE.parent / "remotion/src/intro"
BASE = "https://storage.googleapis.com/viberick-dub-public/jobs/{}/{}"
FF = ["ffmpeg", "-y", "-loglevel", "error"]


def get(job, name):
    d = HERE / "raw" / job
    d.mkdir(parents=True, exist_ok=True)
    if not (d / name).exists():
        urllib.request.urlretrieve(BASE.format(job, name), d / name)
    return d / name


CUT = None   # (c1, c2) in source seconds: a pause removed from the picture and every track


def clip(src, dst, a, b, video):
    """Cut [a, b] from src, minus the CUT window."""
    parts = [(a, b)] if not CUT else [(a, CUT[0]), (CUT[1], b)]
    tmp = []
    for k, (x, y) in enumerate(parts):
        t = dst.with_name(f"{dst.stem}.part{k}{dst.suffix}")
        v = ["-vf", video, "-r", "30", "-c:v", "libx264", "-crf", "17", "-g", "15"] if video else ["-vn"]
        subprocess.run([*FF, "-ss", str(x), "-to", str(y), "-i", str(src), *v, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(t)], check=True)
        tmp.append(t)
    lst = dst.with_suffix(".txt")
    lst.write_text("".join(f"file '{t}'\n" for t in tmp))
    subprocess.run([*FF, "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(dst)], check=True)
    for t in [*tmp, lst]:
        t.unlink()


def rel(t, a):
    """Source seconds → clip seconds."""
    if CUT and t >= CUT[1]:
        return t - a - (CUT[1] - CUT[0])
    return min(t, CUT[0]) - a if CUT else t - a


def cues(vtt, a, b):
    out = []
    for m in re.finditer(r"(\d+):(\d+):(\d+)[.,](\d+) --> (\d+):(\d+):(\d+)[.,](\d+)\n(.+?)(?:\n\n|\Z)", vtt, re.S):
        g = m.groups()
        s = int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000
        e = int(g[4]) * 3600 + int(g[5]) * 60 + int(g[6]) + int(g[7]) / 1000
        if e > a and s < b:
            out.append({"from": round(rel(max(a, s), a), 2), "to": round(rel(min(b, e), a), 2), "text": " ".join(g[8].split())})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", nargs="+"); ap.add_argument("--master", required=True)
    ap.add_argument("--start", type=float, required=True); ap.add_argument("--end", type=float, required=True)
    ap.add_argument("--cut", help="c1:c2 source seconds to remove (a pause)")
    x = ap.parse_args()
    a, b = x.start, x.end
    global CUT
    CUT = tuple(float(v) for v in x.cut.split(":")) if x.cut else None
    PUB.mkdir(parents=True, exist_ok=True); SRC.mkdir(parents=True, exist_ok=True)
    clip(x.master, PUB / "picture.mp4", a, b, "scale=1920:1080")
    subprocess.run([*FF, "-i", str(PUB / "picture.mp4"), "-vf", "scale=480:270", "-c:v", "libx264", "-crf", "23", "-g", "15", "-an",
                    str(PUB / "tile.mp4")], check=True)
    subprocess.run([*FF, "-ss", "9", "-i", str(PUB / "tile.mp4"), "-frames:v", "1", str(PUB / "still.jpg")], check=True)
    names = dict(re.findall(r'"([^"]+)": "([^"]+)"', (HERE.parent.parent / "web/langs.js").read_text()))
    tracks, src = [], None
    for job in x.jobs:
        rep = json.loads(get(job, "report.json").read_text())
        src = rep["src"]
        if not tracks:
            tracks.append({"code": src, "name": names.get(src, src), "file": None,
                           "cues": cues(get(job, f"subs.{src}.vtt").read_text(), a, b)})
        for l in rep["langs"]:
            code = l["lang"]
            clip(get(job, f"dub.{code}.m4a"), PUB / f"dub.{code}.m4a", a, b, None)
            tracks.append({"code": code, "name": names.get(code, code), "file": f"intro/dub.{code}.m4a", "ok": l["ok"],
                           "lines": l["lines"], "cues": cues(get(job, f"subs.{code}.vtt").read_text(), a, b)})
    have = {t["code"] for t in tracks}
    data = {"seconds": round(rel(b, a), 2), "tracks": tracks, "others": [n for c, n in names.items() if c not in have]}
    (SRC / "intro.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    for t in tracks:
        print(t["code"], t.get("ok"), t.get("lines"), " | ".join(f'{c["from"]:.1f} {c["text"]}' for c in t["cues"]))


if __name__ == "__main__":
    main()
