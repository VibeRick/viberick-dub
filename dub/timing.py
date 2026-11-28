"""Timing v2: phrase-aligned, syllable-budgeted translation with measured-duration feedback.

Borrowed, adapted for an LLM + TTS that has no duration control:
- Prosodic alignment (Federico et al. 2020; Virkar et al. 2022): the dub is segmented like the source, at
  the speaker's pauses, and each segment starts where the source segment started.
- Pause markers carried through translation (Tam et al. 2022, isochrony-aware NMT): Gemini returns one
  target phrase per source phrase, so pause positions survive the translation.
- Length targets with a ±10% band (Lakew et al. 2022, isometric MT; IWSLT 2022), counted in syllables
  (HOMURA 2026) against a rate measured on the voice that speaks (ESTsoft 2025 estimates duration first).
- Iterative revision from measured durations (ESTsoft 2025; HOMURA's reward is time-fit): the TTS take is
  measured, and lines outside the band go back to Gemini with numbers, not adjectives.
- Disfluencies kept by function (Netflix: efforts and breaths match the original; disfluency-aware ST
  2026): stoppers are adapted to the target language's equivalent, not deleted.
"""
import json

from . import config, gem, rate

BATCH = 30
BAND = (0.85, 1.05)     # band on speech duration; asymmetric because an overrun collides (SSPO, ESTsoft)
FIT = 0.92              # aim a little short of the speaker: ESTsoft targets 0.9-1.0 of the budget
PAD = 2.2               # target/source syllable ratio above this = invented content (HOMURA verbosity check)
CAND_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {
    "type": "object", "properties": {"id": {"type": "integer"}, "candidates": {"type": "array", "items": {
        "type": "object", "properties": {"phrases": {"type": "array", "items": {"type": "string"}}},
        "required": ["phrases"]}}},
    "required": ["id", "candidates"]}}}, "required": ["lines"]}
SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {
    "type": "object", "properties": {"id": {"type": "integer"},
                                     "phrases": {"type": "array", "items": {"type": "string"}}},
    "required": ["id", "phrases"]}}}, "required": ["lines"]}

STOPPERS = (
    "Stoppers (fillers, discourse markers, backchannels: uh, um, so, well, I mean, you know, right?, yeah, "
    "어, 음, 그, 이제, 약간, 그러니까, 네, 그쵸?, ~잖아요) carry timing and tone. Keep each one by its "
    "FUNCTION, in the same phrase position, using what a native speaker of the target language would say "
    "there: hesitation (uh → euh / eh / 음 / えーと), turn opener (so, 네, okay → alors / jadi / 자 / じゃあ), "
    "reformulation (I mean → enfin / maksudku / 그러니까 / つまり), agreement tag (right? → hein ? / kan? / "
    "그쵸? or the ending ~잖아요 / でしょ), backchannel (yeah → ouais / iya / 네네 / うん). Match the target "
    "culture's frequency: drop a stopper only if a native would not use one there, and let its time become a "
    "pause. Never translate a stopper literally (네 is not 'yes' when it opens a talk; 이제 is not 'now' when "
    "it is a filler).")


def _targets(phr: list[dict], r: float) -> list[int]:
    return [0 if p["tag"] else max(1, round(FIT * r * (p["end"] - p["start"]))) for p in phr]


def _prompt_lines(units, phrases, r, lang, current=None, measured=None):
    rows = []
    for u, phr in zip(units, phrases):
        tg = _targets(phr, r)
        row = {"id": u["id"], "src_phrases": [
            {"text": p["text"], "seconds": round(p["end"] - p["start"], 2),
             "target_syllables": "KEEP AS IS" if p["tag"] else t} for p, t in zip(phr, tg)]}
        if current is not None:
            cur = current[u["id"]]
            row["your_previous"] = cur
            row["your_previous_syllables"] = [rate.syllables(c, lang) for c in cur]
            if measured and u["id"] in measured:
                said, need = measured[u["id"]]
                row["measured"] = (f"spoken in {said:.2f}s but the speaker talks for {need:.2f}s: "
                                   f"{'add' if said < need else 'remove'} about "
                                   f"{abs(round((need - said) * r))} syllables")
        rows.append(json.dumps(row, ensure_ascii=False))
    return "\n".join(rows)


def _call(prompt: str, units: list[dict], phrases: list[list[dict]]) -> dict[int, list[str]]:
    out = gem.json_call(prompt, SCHEMA, hedge_after=(25.0, 60.0))
    got = {}
    for line in out["lines"]:
        ph = [p.strip() for p in line["phrases"]]
        got[line["id"]] = ph
    res = {}
    for u, phr in zip(units, phrases):
        ph = got.get(u["id"])
        if ph is None:
            continue
        if len(ph) != len(phr):            # wrong count: keep meaning, lose the pause structure
            ph = [" ".join(ph)] + [""] * (len(phr) - 1) if len(phr) > 1 else [" ".join(ph)]
        res[u["id"]] = [p["text"] if p["tag"] else t for p, t in zip(phr, ph)]
    return res


def _header(src, lang, brief):
    terms = "\n".join(f"- {t['source']}: {t['rule']}" for t in brief.get("terms", []))
    return (f"You are a professional dubbing adapter ({config.LANGS[src]} → {config.LANGS[lang]}). The dub "
            "replaces the voice, so it must fit the speaker's timing.\n"
            f"Topic: {brief.get('summary', '')}\nSpeaker: {brief.get('speaker_style', '')}\nTerms:\n{terms}\n\n"
            "Each line is given as the phrases the speaker said between pauses, with how long each phrase "
            "lasted and a syllable target (target ≈ syllables this voice says in that time).\n"
            "Rules:\n"
            "- Return exactly one target phrase per source phrase, in order. Phrase k is spoken where source "
            "phrase k was spoken, so put the matching meaning there. Move words across a boundary only when "
            "target grammar forces it.\n"
            "- Hit each target within ±10% syllables. Meaning first: a phrase may be shorter only if more "
            "words would be padding. Never add facts or empty intensifiers.\n"
            "- A phrase marked KEEP AS IS is a laugh or sound: return it unchanged.\n"
            f"- {STOPPERS}\n"
            "- Natural spoken register of this speaker; numbers as said aloud; no source-script leakage.\n")


def translate(units, phrases, src, lang, brief, r) -> dict[int, list[str]]:
    res = {}
    for i in range(0, len(units), BATCH):
        us, ph = units[i:i + BATCH], phrases[i:i + BATCH]
        prompt = (_header(src, lang, brief) + "- Output every id exactly once.\n\nLines (JSON per line):\n"
                  + _prompt_lines(us, ph, r, lang))
        res.update(_call(prompt, us, ph))
    return res


def penalty(dub: float, src: float) -> float:
    """SSPO (Alibaba 2025) duration penalty on real TTS seconds: running long costs exponentially,
    running short linearly, because an overrun collides with the next line and a gap is only silence."""
    import math
    return math.exp(max(0.0, dub - src)) + max(0.0, src - dub) - 1


def _fix(phr, ph):
    if len(ph) != len(phr):
        ph = [" ".join(ph)] + [""] * (len(phr) - 1) if len(phr) > 1 else [" ".join(ph)]
    return [p["text"] if p["tag"] else t.strip() for p, t in zip(phr, ph)]


def revise(units, phrases, current, measured, src, lang, brief, r, n: int = 3) -> dict[int, list[list[str]]]:
    """ESTsoft-style revision: for lines whose spoken duration missed the band, Gemini proposes n
    candidates from measured numbers; the caller keeps the ones whose syllables land closest, voices
    them and picks by real duration (best-of-N, SSPO's alignment bound)."""
    if not units:
        return {}
    prompt = (_header(src, lang, brief) +
              f"These lines were already spoken by the voice and measured. For each, write {n} different "
              "candidate rewrites that fill the speaker's time: use the measured gap and the per-phrase "
              "targets, vary wording (not meaning), keep everything that was right.\n"
              "- Output every id exactly once.\n\nLines (JSON per line):\n"
              + _prompt_lines(units, phrases, r, lang, current, measured))
    out = gem.json_call(prompt, CAND_SCHEMA, hedge_after=(25.0, 60.0))
    by = {u["id"]: phr for u, phr in zip(units, phrases)}
    res = {}
    for line in out["lines"]:
        if line["id"] in by:
            res[line["id"]] = [_fix(by[line["id"]], c["phrases"]) for c in line["candidates"] if c["phrases"]]
    return res


def shortlist(cands: list[list[str]], phr: list[dict], lang: str, r: float, k: int = 2) -> list[list[str]]:
    """Keep the k candidates whose syllable count (counted in code, never by the model) is nearest target."""
    target = FIT * r * speech_seconds(phr)
    return sorted(cands, key=lambda c: abs(rate.syllables(joined(c, phr), lang) - target))[:k]


def padded(src_text: str, text: str, src: str, lang: str) -> bool:
    """HOMURA-style verbosity check: a translation far longer than its source invented something
    (a countdown nobody said, an example, an opinion). Rejected regardless of how well it fits."""
    s = rate.syllables(src_text, src)
    return s >= 3 and rate.syllables(text, lang) > PAD * s


def speech_seconds(phr: list[dict]) -> float:
    """Time the speaker is actually talking in this line (tags excluded, they reuse source audio)."""
    return sum(p["end"] - p["start"] for p in phr if not p["tag"])


def joined(ph: list[str], phr: list[dict]) -> str:
    return " ".join(t for t, p in zip(ph, phr) if t and not p["tag"]).strip()
