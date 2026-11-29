"""The "Under the hood" run log from one finished job's events.jsonl (see job_hero.py).

  uv run python -m tools.showcase.job_run <job_id> <workspace dir>"""
import json, re, sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "web"
LN = {"en": "English", "zh-Hans": "中文", "ms": "Melayu", "ta": "தமிழ்", "hi": "हिन्दी", "ja": "日本語", "es": "Español"}


def main(job: str, ws: Path, per_lang: int = 2) -> None:
    ev = [json.loads(l) for l in (ws / "events.jsonl").read_text().splitlines() if l.strip()]
    t0 = next(e["t"] for e in ev if e["kind"] == "start")
    out, shown = [], {}
    for e in ev:
        t, k, L = round(e["t"] - t0, 1), e["kind"], LN.get(e.get("lang"), e.get("lang"))
        if k == "start":
            out.append([t, "run", "fetch", f"Downloaded {e['duration'] // 60}:{e['duration'] % 60:02d} of “{e['title']}”", "", {}])
        elif k == "transcribed":
            out.append([t, "chirp", "chirp 3", f"{e['words']} words timed, speakers labelled", "", {}])
        elif k == "separated":
            out.append([t, "sep", "separate", "Voice lifted off the rest of the sound", "", {}])
        elif k == "directed":
            out.append([t, "gemini", "watch", f"Gemini 4 watched the video: {e['lines']} lines, each a whole thought. Tone: {e['tone'].lower()}", "", {}])
        elif k == "cast":
            s = e["speakers"][0]
            out.append([t, "gemini", "voice", f"Speaker 1 → the creator's cloned voice, match {s['match']:.2f}, consent on file", "", {}])
        elif k == "translated":
            out.append([t, "gemini", "translate", f"{L}: {e['lines']} lines translated once, each told its seconds", "", {}])
        elif k == "line" and e["do"] in ("lengthen", "shorten") and shown.get(e["lang"], 0) < per_lang and e.get("kept"):
            shown[e["lang"]] = shown.get(e["lang"], 0) + 1
            out.append([t, "gemini", "rewrite", f"{L} line {e['id'] + 1}: {e['dur']:.1f} s for {e['slot']:.1f} s → “{e['text']}”", "fix", {}])
        elif k == "voiced":
            out.append([t, "tts", "measure", f"{L}: whole dub at a {e['pace']} pace, {e['rewritten']} lines rewritten from their measured seconds", "", {}])
        elif k == "language_done":
            out.append([t, "gcs", "mix", f"{L}: {e['on_time']} of {e['lines']} lines on time, {round(e['fill'] * 100)}% line length against the speaker's. MP4, M4A, SRT, VTT", "ok", {}])
        elif k == "done":
            out.append([t, "gcs", "done", f"Finished. {e['units']} lines in {len(shown) or 7} languages", "ok", {}])
    # counters: takes spoken and measured, rewrites kept, as they happened
    takes = [round(e["t"] - t0, 1) for e in ev if e["kind"] == "line" and e["do"] in ("synth", "resynth", "lengthen", "shorten")]
    kept, seen = [], set()   # lines rewritten (first kept rewrite of each line), the same count as the studio header
    for e in ev:
        if e["kind"] == "line" and e["do"] in ("lengthen", "shorten") and e.get("kept") and (e["lang"], e["id"]) not in seen:
            seen.add((e["lang"], e["id"])); kept.append(round(e["t"] - t0, 1))
    for row in out:
        row[5] = {"takes": sum(1 for x in takes if x <= row[0]), "kept": sum(1 for x in kept if x <= row[0])}
    js = (WEB / "showcase.js").read_text()
    js = re.sub(r"^const RUN = .*;$", lambda m: "const RUN = " + json.dumps(out, ensure_ascii=False) + ";", js, count=1, flags=re.M)
    js = re.sub(r"^// The .*\[seconds .*$", f"// The agent's real run (job {job}), from its Firestore events: [seconds after download, node, tag, text, kind, running totals].", js, count=1, flags=re.M)
    js = js.replace("upto.reduce((n, e) => n + (e[5]?.takes || 0), 0) + upto.filter(e => e[2] === \"note\").length * 0", "RUN[i][5]?.takes || 0")
    js = js.replace("upto.reduce((n, e) => n + (e[5]?.kept || 0), 0)", "RUN[i][5]?.kept || 0")
    (WEB / "showcase.js").write_text(js)
    page = (WEB / "index.html").read_text()
    page = re.sub(r"<p>A three-minute Korean video into \d+ languages\.[^<]*</p>", "<p>A three-minute Korean video into seven languages, as logged to Firestore.</p>", page)
    page = page.replace("<span>after Chirp</span>", "<span>after the download</span>")
    (WEB / "index.html").write_text(page)
    print(len(out), "events, takes", len(takes), "kept", len(kept))


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
