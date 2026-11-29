"""Native engine (DUB_ENGINE=native): Gemini decides what is said and how, the code keeps time by measuring.

  direct()  once per video: Gemini watches the clip and groups Chirp's words into lines by word index, with the
            video's context and tone. The code turns the indexes into seconds, so no time is ever written by a model.
  dub()     once per language: translate every line once -> speak the first four lines and measure them ->
            one pace for the video (slightly faster / normal / slightly slower) -> speak every line at that pace.
            Lines still off: text rewritten by the measured difference and spoken again, kept only if closer (twice at most).
            Last: a tempo change of at most 10 %.

Returns the same units and rows as the classic engine, so placement, mixing, subtitles, the studio and line edits
are unchanged. Any failure falls back to the classic engine (pipeline.py)."""
import json
import os
import subprocess
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google import genai
from google.genai import types

from . import config, events, rate, speakers, voice

MODEL = os.environ.get("DUB_NATIVE_MODEL", "gemini-4-hydrogen")
MAX_SEC = float(os.environ.get("DUB_NATIVE_MAX_SEC", "600"))   # longer videos use the classic engine (the clip is sent inline)
STRETCH = 0.10    # the last step may change tempo by this much
MINFIT = 0.6      # a shorter line (a name, a shout) keeps its translation: rewriting it to fit would change what is said
# One pace per video, said to the TTS in its style line. The number is roughly how much longer the same text takes
# than at normal; it only picks the pace, the next take is measured again.
PACES = {"fast": (", at a slightly faster pace than usual", 0.88), "normal": ("", 1.0),
         "slow": (", at a slightly slower pace than usual", 1.2)}
_client = None
_lock = threading.Lock()


ROUNDS = (1, 2)   # rewrite rounds for lines still off their time


def _trim(path: Path) -> float:
    """Cut leading and trailing silence off a take (keeps 20 ms / 60 ms) and return its new length in seconds."""
    tmp = path.with_suffix(".trim.wav")
    edge = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence={k}:detection=peak"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af",
                    f"{edge.format(k=0.02)},areverse,{edge.format(k=0.06)},areverse", "-c:a", "pcm_s16le", str(tmp)], check=True)
    if voice.duration(tmp) > 0.2:
        tmp.replace(path)
    else:
        tmp.unlink(missing_ok=True)
    return round(voice.duration(path), 2)


def enabled(total: float) -> bool:
    return os.environ.get("DUB_ENGINE", "") == "native" and total <= MAX_SEC


def _ask(prompt: str, schema: dict, parts=(), think: str = "low") -> dict:
    global _client
    with _lock:
        if _client is None:   # the model is served on the AI Studio key that also owns the voice
            _client = genai.Client(api_key=config.tts_key(), http_options=types.HttpOptions(timeout=180000))
    for attempt in range(3):
        try:
            r = _client.models.generate_content(model=MODEL, contents=[*parts, prompt], config=types.GenerateContentConfig(
                response_mime_type="application/json", response_schema=schema,
                thinking_config=types.ThinkingConfig(thinking_level=think)))
            return json.loads(r.text)
        except Exception:  # noqa: BLE001  timeouts and empty output: try again, then let the caller fall back
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def units_of(text: str, lang: str) -> int:
    """Syllables where they can be counted (Latin, Hangul, kana, hanzi); letters for every other script."""
    other = sum(1 for ch in text if ord(ch) >= 0x250 and unicodedata.category(ch)[0] == "L" and not rate._BLOCK.match(ch))
    known = sum(1 for ch in text if ch.isalpha()) - other
    return max(1, other + len(rate._BLOCK.findall(text)) if other > known else rate.syllables(text, lang))


def _meta(info: dict) -> str:
    return (f"Channel: {info.get('channel')}\nTitle: {info.get('title')}\nDescription: {(info.get('description') or '')[:600]}"
            + (f"\nCreator's note: {info['context'][:600]}" if info.get("context") else ""))


def direct(run_dir: Path, words: list[dict], info: dict, src: str, total: float) -> list[dict]:
    """Lines of the video as units (id, start, end, slot, text, spk, style, said). Cached in direct.json."""
    cache = run_dir / "direct.json"
    if cache.exists():
        return json.loads(cache.read_text())["units"]
    W = [{"i": i, "w": w["w"], "s": round(w["start"], 2), "e": round(w["end"], 2), "spk": w.get("spk") or "1"}
         for i, w in enumerate(words) if w["end"] - w["start"] <= 5]
    clip = run_dir / "direct.clip.mp4"
    ff = ["ffmpeg", "-y", "-loglevel", "error", "-t", str(total)]
    if (run_dir / "source.mp4").exists():
        subprocess.run([*ff, "-i", str(run_dir / "source.mp4"), "-vf", "scale=640:-2", "-r", "5", "-c:v", "libx264", "-crf", "28",
                        "-g", "5", "-c:a", "aac", "-b:a", "64k", str(clip)], check=True)
    else:   # audio-only upload
        subprocess.run([*ff, "-i", str(run_dir / "source.wav"), "-vn", "-c:a", "aac", "-b:a", "64k", str(clip)], check=True)
    name = config.LANGS.get(src, src)
    d1 = _ask(
        f"You are the director preparing a {name} YouTube video for dubbing. Watch and listen to the clip.\n\n<channel>\n{_meta(info)}\n</channel>\n\n"
        "<instructions>\n<words> lists what a speech recogniser heard, one per line: index|word|start second|speaker label.\n"
        "lines: group ALL the words, in order, into lines (first_word, last_word = word indexes). A line is one complete thing the speaker "
        "says, that a voice actor would record in one go and that can be translated on its own. Pauses, restarts and fillers in the middle "
        "do not end a line; never end one before its verb arrives. Usually 2-12 seconds, never over 20. One speaker per line: when "
        "another person starts talking, start a new line. When the speaker stops for more than 1 second inside a sentence and each "
        "part can be said on its own (items of a list, a beat for effect), make the parts separate lines, so the dub pauses where the "
        "speaker does. speaker = the label of who says it. The labels come from the "
        "recogniser and can be wrong: it sometimes gives one person two labels. Look at who is talking and use ONE label for each real "
        "person, the label that person had first.\n"
        f"people: every real person who speaks, once. speaker = their label. voice = the dubbing voice from this list closest to how they "
        f"look and sound (gender first, then age and energy), a different voice for each person: {speakers.PRESETS}. why: one short phrase.\n"
        f"text: what the speaker meant in that line, in clean {name}. Fix misheard words from what you hear and see; write names and brands "
        "in their official spelling. Remove fillers and false starts. Keep every fact, the tense, and how sure or modest the speaker sounds.\n"
        "style: empty when the line is said in the video's usual tone. Fill it only when the voice clearly changes for that line: a short "
        "direction for a voice actor, emotion and loudness only (for example: shouting with wild excitement; whispering; laughing while talking).\n"
        "context: who is speaking, to whom, about what, in one or two sentences.\n"
        "tone: the voice across the video, as 2-5 English words a voice actor could follow. Tone only, never speed.\n</instructions>\n\n<words>\n"
        + "\n".join(f'{w["i"]}|{w["w"]}|{w["s"]}|{w["spk"]}' for w in W) + "\n</words>",
        {"type": "object", "properties": {"context": {"type": "string"}, "tone": {"type": "string"},
            "people": {"type": "array", "items": {"type": "object", "properties": {"speaker": {"type": "string"},
                "voice": {"type": "string", "enum": list(speakers.PRESETS)}, "why": {"type": "string"}}, "required": ["speaker", "voice"]}},
            "lines": {"type": "array", "items": {"type": "object", "properties": {
                "first_word": {"type": "integer"}, "last_word": {"type": "integer"}, "speaker": {"type": "string"},
                "text": {"type": "string"}, "style": {"type": "string"}}, "required": ["first_word", "last_word", "speaker", "text"]}}},
         "required": ["context", "tone", "lines"]},
        [types.Part.from_bytes(data=clip.read_bytes(), mime_type="video/mp4")])
    by = {w["i"]: w for w in W}
    labels = {w["spk"] for w in W}
    L = sorted((x for x in d1["lines"] if x["first_word"] in by and x["last_word"] in by and x["first_word"] <= x["last_word"]
                and x["text"].strip()), key=lambda x: x["first_word"])
    if not L or sum(x["last_word"] - x["first_word"] + 1 for x in L) < 0.8 * len(W):
        raise ValueError("director left words out")
    us = []
    for x in L:   # the code, not the model, turns word indexes into seconds
        ws = [by[i] for i in range(x["first_word"], x["last_word"] + 1) if i in by]
        own = [w["spk"] for w in ws]
        us.append({"id": len(us), "start": ws[0]["s"], "end": max(w["e"] for w in ws), "text": x["text"].strip(),
                   "spk": x["speaker"] if x["speaker"] in labels else max(set(own), key=own.count),
                   "style": (x.get("style") or "").strip()[:70], "said": " ".join(w["w"] for w in ws)})
    us = [u for i, u in enumerate(us) if u["end"] > u["start"] and (i == 0 or u["start"] >= us[i - 1]["start"])]
    for i, u in enumerate(us):
        u["id"] = i
        nxt = us[i + 1]["start"] if i + 1 < len(us) else total
        u["slot"] = round(max(0.6, min(nxt, u["end"] + 0.8, total) - u["start"]), 3)
    used = {u["spk"] for u in us}
    people = {x["speaker"]: {"voice": x["voice"], "why": (x.get("why") or "chosen by the director from the video")[:120]}
              for x in d1.get("people") or [] if x.get("speaker") in used}
    cache.write_text(json.dumps({"context": d1["context"], "tone": d1["tone"], "model": MODEL, "people": people, "units": us}, ensure_ascii=False, indent=1))
    # what the director decided, for the studio's waiting screen: every line, who says it, the voices and why
    events.log(run_dir, "directed", lines=len(us), tone=d1["tone"], context=str(d1.get("context", ""))[:400], people=people,
               units=[{"s": round(u["start"], 2), "e": round(u["end"], 2), "spk": u["spk"], "t": u["text"][:140]} for u in us])
    return us


def people(run_dir: Path) -> dict:
    """{speaker label: {"voice", "why"}} as the director cast them while watching the video."""
    f = run_dir / "direct.json"
    return json.loads(f.read_text()).get("people") or {} if f.exists() else {}


def dub(run_dir: Path, us: list[dict], src: str, lang: str, d: Path) -> list[dict]:
    """Rows for one language, with every final clip written to d/<id>.wav."""
    D = json.loads((run_dir / "direct.json").read_text())
    sname, lname = config.LANGS.get(src, src), config.LANGS[lang]
    info = json.loads((run_dir / "info.json").read_text()) if (run_dir / "info.json").exists() else {}
    L = []
    for i, u in enumerate(us):
        goal = round(u["end"] - u["start"], 2)   # how long the speaker takes for this line, pauses included
        nxt = next((y["start"] for y in us[i + 1:] if y.get("spk") == u.get("spk")), u["end"] + 0.6)
        room = max(nxt - 0.12 - u["start"], 0.3)
        # aim at the whole line: the dub should end where the speaker ends (it starts where the speaker starts)
        L.append({"u": u, "goal": goal, "lo": min(0.94 * goal, 0.92 * room), "hi": min(1.06 * goal, 0.99 * room),
                  "aim": min(1.0 * goal, 0.97 * room), "acts": []})

    def act(x, do, **kw):
        x["acts"].append({"do": do, **kw})
        events.log(run_dir, "line", lang=lang, id=x["u"]["id"], do=do, **kw)

    tfile = d / "native.texts.json"
    d2 = json.loads(tfile.read_text()) if tfile.exists() else None
    if d2 and sum(1 for t in d2.get("lines", []) if t.get("text", "").strip()) < len(L):
        d2 = None   # an incomplete answer cached by an older build: ask again
    for _ in range(3 if d2 is None else 0):   # the model sometimes stops after a few lines: ask again, keep every line it gave
        got = _ask(
            f"You adapt a {sname} YouTube video into {lname} for a dub.\n\n<context>\n{D['context']}\nTone: {D['tone']}\n</context>\n\n"
            f"<channel>\n{_meta(info)}\n</channel>\n\n<instructions>\n"
            f"note: first, as a dubbing director would: register = how the speaker should address the audience in {lname}; culture = things in "
            "this video a viewer abroad would not get as said (local references, units, abbreviations, humour), each with how to handle it. "
            "Only real cases from this video.\n"
            f"Then every line, once: what the speaker would say if telling this fluently in {lname}. Natural, spoken, {lname} word order. Read "
            "the lines around it so the talk flows as one. Keep every fact, the tense and how sure or modest the speaker is; add nothing, drop "
            "only fillers and restarts. seconds = how long the speaker takes for the line: write something a person would comfortably say in "
            "about that time.\n</instructions>\n\n<lines>\n"
            + "\n".join(json.dumps({"id": x["u"]["id"], "speaker": x["u"].get("spk"), "seconds": x["goal"], "meaning": x["u"]["text"],
                                    "said": x["u"].get("said", "")}, ensure_ascii=False) for x in L) + "\n</lines>",
            {"type": "object", "properties": {
                "note": {"type": "object", "properties": {"register": {"type": "string"}, "culture": {"type": "array", "items": {
                    "type": "object", "properties": {"what": {"type": "string"}, "handle": {"type": "string"}}, "required": ["what", "handle"]}}},
                    "required": ["register", "culture"]},
                "lines": {"type": "array", "items": {"type": "object", "properties": {"id": {"type": "integer"}, "text": {"type": "string"}},
                                                     "required": ["id", "text"]}}}, "required": ["note", "lines"]}, think="medium")
        if d2 is None:
            d2 = got
        else:
            have = {t["id"] for t in d2["lines"] if t.get("text", "").strip()}
            d2["lines"] += [t for t in got.get("lines", []) if t["id"] not in have and t.get("text", "").strip()]
        if {t["id"] for t in d2["lines"] if t.get("text", "").strip()} >= {x["u"]["id"] for x in L}:
            break
        events.log(run_dir, "retranslate", lang=lang, have=len(d2["lines"]), lines=len(L))
    if d2 and sum(1 for x in L if any(t["id"] == x["u"]["id"] and t.get("text", "").strip() for t in d2["lines"])) == len(L):
        tfile.write_text(json.dumps(d2, ensure_ascii=False, indent=1))
    tr = {t["id"]: t["text"].strip() for t in d2["lines"]}
    if sum(1 for x in L if tr.get(x["u"]["id"])) < 0.9 * len(L):
        raise ValueError("translation left lines out")
    for x in L:
        x["tr"] = tr.get(x["u"]["id"], "")
    events.log(run_dir, "translated", lang=lang, lines=len(L), engine="native")
    live = [x for x in L if x["tr"]]
    raw = lambda x: d / f'{x["u"]["id"]:04d}.tts.wav'
    score = lambda x, s: abs(s - x["aim"]) * (3 if s > x["hi"] else 1)   # seconds from the aim; running over counts three times
    off = lambda x, s: x["goal"] >= MINFIT and not x["lo"] * (1 - STRETCH) <= s <= x["hi"] * (1 + STRETCH)

    def speak(x, text, pace, path):
        key = f'{lang}@{pace}@{x["u"].get("style", "")}'
        config.LANGS[key] = config.LANGS[lang] + PACES[pace][0] + f', voice: {x["u"].get("style") or D["tone"]}'
        voice.synth(text, path, voice_id=x["u"].get("voice"), lang=key)
        return _trim(path)   # measured without the silence the voice leaves before and after the words

    def first(x, pace="normal"):
        again_ = "dur" in x
        x["dur"] = speak(x, x["tr"], pace, raw(x))
        act(x, "resynth" if again_ else "synth", dur=x["dur"], slot=x["u"]["slot"], pre=False, pace=pace)

    # Pace from the first four lines: on nine measured runs they chose the same pace as speaking the whole video did,
    # so the rest is spoken once, already at that pace.
    probe = [x for x in live if x["goal"] >= MINFIT][:4]
    with ThreadPoolExecutor(24) as ex:
        list(ex.map(first, probe))
    whole = sum(x["dur"] for x in probe) / sum(x["aim"] for x in probe) if probe else 1.0   # 1.0 = as long as the speakers take
    pace = min(PACES, key=lambda p: (abs(whole * PACES[p][1] - 1), p != "normal"))
    rest = live if pace != "normal" else [x for x in live if "dur" not in x]
    pos = {x["u"]["id"]: i for i, x in enumerate(L)}

    def refit(todo, secs, spoken=True):
        """{line id: text}: for each line the option whose length, at that line's own speed, lands closest to its time."""
        out = _ask(
            (f"These {lname} dub lines were spoken and timed. " if spoken else
             f"The first {lname} dub lines of this video were spoken and timed; `seconds` is how long each line below will take at that "
             "measured speed. ")
            + "Each must take about goal_seconds, because that is how long the speaker "
            "talks there: shorter leaves the dub silent while the speaker is still talking, longer runs into the next line.\n\n"
            f"<context>\n{D['context']}\nTone: {D['tone']}\nDirector's note: {json.dumps(d2['note'], ensure_ascii=False)}\n</context>\n\n"
            "<instructions>\nFor each line write 3 options that change its length by about `change` (measured in syllables), each a little "
            "different in length. To lengthen: say it the way a relaxed speaker would, spell out what was implied, use what the speaker "
            "actually said in `said`. To shorten: say it more directly. Never add or drop a fact; keep it natural and spoken; it must "
            "still follow `before` and lead into `after`.\n</instructions>\n\n<lines>\n"
            + "\n".join(json.dumps({"id": x["u"]["id"], "current": x["tr"], "seconds": round(secs[x["u"]["id"]], 2), "goal_seconds": round(x["aim"], 2),
                                    "change": f'{(x["aim"] / secs[x["u"]["id"]] - 1) * 100:+.0f}%', "meaning": x["u"]["text"],
                                    "said": x["u"].get("said", ""),
                                    "before": L[pos[x["u"]["id"]] - 1]["tr"] if pos[x["u"]["id"]] else "",
                                    "after": L[pos[x["u"]["id"]] + 1]["tr"] if pos[x["u"]["id"]] + 1 < len(L) else ""},
                                   ensure_ascii=False) for x in todo) + "\n</lines>",
            {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "integer"}, "options": {"type": "array", "items": {"type": "string"}}}, "required": ["id", "options"]}}},
             "required": ["lines"]})
        opts = {o["id"]: [t.strip() for t in o["options"] if t.strip()] for o in out["lines"]}
        new = {}
        for x in todo:
            per = secs[x["u"]["id"]] / units_of(x["tr"], lang)
            new[x["u"]["id"]] = min([x["tr"], *opts.get(x["u"]["id"], [])], key=lambda t: score(x, per * units_of(t, lang)))
        return new

    # Fit before speaking: the probe gave this voice's seconds per syllable in this language, so a line that would
    # come out well off its time is rewritten first instead of being spoken, measured and then rewritten.
    fitted = 0
    if len(probe) >= 3:
        unit = sum(x["dur"] for x in probe) / sum(units_of(x["tr"], lang) for x in probe) * PACES[pace][1]
        est = {x["u"]["id"]: x["dur"] * PACES[pace][1] if "dur" in x else unit * units_of(x["tr"], lang) for x in rest}
        early = [x for x in rest if off(x, est[x["u"]["id"]])]
        try:
            for i, text in (refit(early, est, spoken=False) if early else {}).items():
                x = L[pos[i]]
                if text != x["tr"]:
                    x["tr"], fitted = text, fitted + 1
                    events.log(run_dir, "line", lang=lang, id=i, do="fit", text=text, est=round(est[i], 2), slot=x["u"]["slot"])
        except Exception as e:  # noqa: BLE001  the measured rounds below still correct every line
            events.log(run_dir, "fit_skipped", lang=lang, error=f"{type(e).__name__}: {e}"[:200])
    with ThreadPoolExecutor(24) as ex:
        list(ex.map(lambda x: first(x, pace), rest))
    rounds = [{"round": "pace", "probe_lines": len(probe), "probe_ratio": round(whole, 3), "pace": pace, "rewritten": fitted, "spoken": len(rest), "kept": len(rest)}]
    for rnd in ROUNDS:
        whole = sum(x["dur"] for x in live) / sum(x["aim"] for x in live)
        new_pace = pace     # only the lines still off, rewritten by their own measured difference
        todo = [x for x in live if off(x, x["dur"])]
        if not todo:
            break
        new = refit(todo, {x["u"]["id"]: x["dur"] for x in todo})

        def again(x, rnd=rnd, new_pace=new_pace, pace=pace, new=new):
            text, tmp = new[x["u"]["id"]], d / f'{x["u"]["id"]:04d}.r{rnd}.wav'
            s = speak(x, text, new_pace, tmp)
            keep = new_pace != pace or score(x, s) < score(x, x["dur"])   # a new pace replaces every take; otherwise only a closer one
            if text != x["tr"]:
                act(x, "lengthen" if units_of(text, lang) > units_of(x["tr"], lang) else "shorten", text=text, dur=s, slot=x["u"]["slot"], kept=keep)
            else:
                act(x, "resynth", text_preserved=True, pace=new_pace, dur=s, kept=keep)
            if keep:
                tmp.replace(raw(x)); x["dur"], x["tr"] = s, text
            else:
                tmp.unlink(missing_ok=True)
            return keep
        with ThreadPoolExecutor(24) as ex:
            kept = sum(ex.map(again, [x for x in live if x["u"]["id"] in new]))
        rounds.append({"round": rnd, "whole_before": round(whole, 3), "pace": new_pace, "rewritten": len(todo), "spoken": len(new), "kept": kept})
        pace = new_pace
    rows = []
    for x in L:
        u, out = x["u"], d / f'{x["u"]["id"]:04d}.wav'
        if not x["tr"]:
            out.write_bytes(voice._silence_wav(0.3))
            act(x, "skip", issue="")
            rows.append({"id": u["id"], "text": "", "dur": 0.3, "slot": u["slot"], "tempo": 1.0, "actions": x["acts"], "ok": True, "issue": "", "heard": ""})
            continue
        tempo = 1.0
        if x["goal"] >= MINFIT and abs(x["dur"] / x["aim"] - 1) > 0.015:
            tempo = round(min(1 + STRETCH, max(1 - STRETCH, x["dur"] / x["aim"])), 3)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw(x)), "-af", (f"atempo={tempo}," if tempo != 1 else "")
                        + "afade=t=in:d=0.03,areverse,afade=t=in:d=0.12,areverse", "-ar", str(voice.RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)
        dur = round(voice.duration(out), 2)
        ok = x["goal"] < MINFIT or 0.90 <= dur / x["goal"] <= 1.12   # the band the studio shows for every line: one definition of "on time"
        rows.append({"id": u["id"], "text": x["tr"], "dur": dur, "slot": u["slot"], "tempo": tempo, "actions": x["acts"], "ok": True,
                     "issue": "" if ok else f"Length {dur:.1f}s for a {x['goal']:.1f}s line.", "heard": "", "fill": round(dur / x["goal"], 3) if x["goal"] else None})
    (d / "native.json").write_text(json.dumps({"pace": pace, "rounds": rounds, "note": d2["note"], "tone": D["tone"]}, ensure_ascii=False, indent=1))
    events.log(run_dir, "voiced", lang=lang, lines=len(us), para_lines=0, engine="native", pace=pace,
               respoken=sum(r["spoken"] for r in rounds), rewritten=sum(r["rewritten"] for r in rounds))
    return rows
