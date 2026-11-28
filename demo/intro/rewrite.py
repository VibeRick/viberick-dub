"""Sentence-level rewrite of the intro passage in every language of a job workspace, then re-voice those lines.

The deployed translator works phrase by phrase and can produce broken grammar on very short pieces. Here Gemini
sees the whole passage, writes it as a native speaker would say it, and only then splits it over the lines.

DUB_TIMING=v2 uv run python demo/intro/rewrite.py <workspace_dir> <job_id> [--from 85.0 --to 99.0]
"""
import argparse, json, shutil
from pathlib import Path

from dub import config, gem, pipeline, subs

MEANING = ("(Earlier this year, Google DeepMind) hosted a huge Gemini hackathon in Seoul. Over 1,500 people from across "
           "Korea applied, and I made the top three, winning a major award.")
SCHEMA = {"type": "object", "properties": {"pieces": {"type": "array", "items": {"type": "object", "properties": {
    "id": {"type": "integer"}, "text": {"type": "string"}}, "required": ["id", "text"]}}}, "required": ["pieces"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("job")
    ap.add_argument("--from", dest="a", type=float, default=85.0); ap.add_argument("--to", dest="b", type=float, default=99.0)
    x = ap.parse_args()
    run = Path(x.run)
    us = json.loads((run / "units.json").read_text())
    sel = [u for u in us if u["start"] >= x.a and u["end"] <= x.b]
    raw = Path(__file__).resolve().parent / "raw" / x.job
    for lang in [r["lang"] for r in json.loads((run / "out/report.json").read_text())["langs"]]:
        pieces = [{"id": u["id"], "source": u["text"], "seconds": round(u["end"] - u["start"], 1)} for u in sel]
        prompt = (f"You are a dubbing writer. A Korean creator says this passage (meaning: {MEANING}). It is spoken in "
                  f"{len(sel)} consecutive pieces. Write it in {config.LANGS[lang]} the way a native speaker would naturally say "
                  "it aloud: first compose the whole passage as fluent, grammatical sentences, then split it over the pieces in "
                  "order so that each piece carries roughly the meaning of its source piece and fits its seconds at a natural "
                  "speaking pace. A piece under 1 second gets one to three short words (it may be a continuation of the "
                  "previous piece). Keep Google, DeepMind, Gemini and Seoul recognisable; say 1,500 as a number in words. "
                  "No fillers, no added facts. Return every id once.\n\n" + json.dumps(pieces, ensure_ascii=False))
        got = {p["id"]: p["text"].strip() for p in gem.json_call(prompt, SCHEMA)["pieces"]}
        for u in sel:
            if got.get(u["id"]):
                pipeline.regenerate_line(run, lang, u["id"], got[u["id"]])
        srt = (run / "out" / f"subs.{lang}.srt").read_text()
        (run / "out" / f"subs.{lang}.vtt").write_text(subs.vtt(srt))
        for n in (f"dub.{lang}.m4a", f"subs.{lang}.vtt"):
            shutil.copy2(run / "out" / n, raw / n)
        print(lang, " | ".join(got.get(u["id"], "?") for u in sel), flush=True)


if __name__ == "__main__":
    main()
