"""How-it-works panels 2-4 from one finished job's workspace (see job_hero.py).

  uv run python -m tools.showcase.job_panels <job_id> <workspace dir> [line id for panels 2-3] [line id for panel 4]"""
import html, json, re, subprocess, sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "web"
FF = ["ffmpeg", "-y", "-loglevel", "error"]
LN = {"en": "English", "zh-Hans": "中文", "ms": "Melayu", "ta": "தமிழ்", "hi": "हिन्दी", "ja": "日本語", "es": "Español"}
ORDER = ["en", "zh-Hans", "hi", "es", "ja", "ms", "ta"]
e = html.escape


def panel(page: str, marker: str, new: str) -> str:
    a = page.rindex('<div class="wp"', 0, page.index(marker))
    b = page.index('<div class="wp', a + 10)
    return page[:a] + new + "\n          " + page[b:]


def main(job: str, ws: Path, same_id: int = 3, take_id: int = 9) -> None:
    us = {u["id"]: u for u in json.loads((ws / "units.json").read_text())}
    rep = json.loads((ws / "out" / "report.json").read_text())
    langs = sorted([r["lang"] for r in rep["langs"]], key=ORDER.index)
    data = {l: json.loads((ws / "dub" / f"{l}.json").read_text())["rows"] for l in langs}
    u = us[same_id]
    goal = round(u["end"] - u["start"], 1)
    same = WEB / "showcase" / "same"
    for old in same.glob("*.m4a"):
        old.unlink()
    subprocess.run([*FF, "-ss", str(u["start"]), "-to", str(u["end"]), "-i", str(ws / "source.wav"), "-c:a", "aac", "-b:a", "128k", str(same / "ko.m4a")], check=True)
    rows = {}
    for l in langs:
        r = next(x for x in data[l] if x["id"] == same_id)
        rows[l] = r
        subprocess.run([*FF, "-i", str(ws / "dub" / l / f"{same_id:04d}.wav"), "-c:a", "aac", "-b:a", "128k", str(same / f"{l}.m4a")], check=True)
    fill = {l: r["dur"] / goal for l, r in rows.items()}
    fits = "".join(f'<li><span class="lg">{e(LN[l])}</span><span class="tx" lang="{l}">{e(r["text"])}</span><span class="fitbar"><i style="width:{min(100, fill[l] * 100):.0f}%"></i></span><time>{r["dur"]:.1f} s</time></li>' for l, r in rows.items())
    p2 = f'''<div class="wp" role="tabpanel" hidden>
            <p class="wp-k">One sentence, said in {goal} seconds</p>
            <p class="srcline" lang="ko">{e(u["text"])}</p>
            <ol class="fits">{fits}</ol>
            <p class="wp-f">Each bar is the {goal} seconds the speaker talks. Every version fills {round(min(fill.values()) * 100)}–{round(max(fill.values()) * 100)}% of it.</p>
          </div>'''
    page = (WEB / "index.html").read_text()
    page = panel(page, '<p class="wp-k">One sentence, said in', p2)
    btn = lambda f, name, small: f'<button type="button" data-a="showcase/same/{f}.m4a"><i></i><span><b lang="{f}">{e(name)}</b><small>{small}</small></span></button>'
    page = re.sub(r'<p class="wp-k">The same sentence, \d+ times\. Press play on each\.</p>\s*<div class="same">.*?</div>',
                  lambda m: f'<p class="wp-k">The same sentence, {len(langs) + 1} times. Press play on each.</p>\n            <div class="same">'
                  + btn("ko", "한국어", "original") + "".join(btn(l, LN[l], "dub") for l in langs) + "</div>", page, count=1, flags=re.S)

    # panel 4: every take of one English line, as the job logged them
    t = us[take_id]
    tgoal = t["end"] - t["start"]
    first = {x["id"]: x["text"] for x in json.loads((ws / "dub" / "en" / "native.texts.json").read_text())["lines"]}[take_id]
    r = next(x for x in data["en"] if x["id"] == take_id)
    names = {"synth": "First take", "resynth": "Whole dub slower", "lengthen": "Rewritten longer", "shorten": "Rewritten shorter"}
    text, items = first, []
    for k, a in enumerate(a for a in r["actions"] if a["do"] in names):
        text = a.get("text") or text
        items.append(f'<li style="--d:{k * .35:.2f}s" class="{"" if a.get("kept", True) else "drop"}"><span class="tk-n">{names[a["do"]]}{"" if a.get("kept", True) else ", dropped"}</span>'
                     f'<span class="tk-bar"><i style="--w:{min(100, a["dur"] / tgoal * 100):.1f}%"></i></span><time>{a["dur"]:.1f} s</time><q>{e(text)}</q></li>')
    en = next(x for x in rep["langs"] if x["lang"] == "en")
    p4 = f'''<div class="wp" role="tabpanel" hidden>
            <p class="wp-k">Line {take_id + 1} of the English dub. The speaker talks for {tgoal:.1f} s.</p>
            <ol class="tk">{''.join(items)}</ol>
            <p class="wp-f"><b>{en["on_time"]}/{en["lines"]}</b> English lines on time <b>{round(en["fill"] * 100)}%</b> line length against the speaker’s <b>{sum(x["rewritten"] for x in rep["langs"])}</b> lines rewritten, {len(langs)} languages</p>
          </div>'''
    page = panel(page, '<p class="wp-k">Line ', p4)
    page = re.sub(r'\?job=ObxjRToDAa0-[0-9a-f]+', f'?job={job}', page)
    (WEB / "index.html").write_text(page)
    print("fills", {l: round(v, 3) for l, v in fill.items()}, "job fill", [(x["lang"], x["fill"]) for x in rep["langs"]])


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), *map(int, sys.argv[3:5]))
