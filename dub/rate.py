"""Speaking rate in syllables per second: the unit that travels across languages.

Characters do not: an English letter and a Hangul block take very different time to say. Languages trade
syllable rate against information per syllable (Pellegrino, Coupé & Marsico 2011, Language 87(3)), so the
budget is counted in syllables and the rate is measured on the voice that will actually speak, inside the
job, instead of read from a table.
"""
import re

# Reading-rate priors, syllables/s (Pellegrino et al. 2011). Only a starting point: calibrate() replaces it.
PRIOR = {"ja": 7.84, "es": 7.82, "fr": 7.18, "it": 6.99, "en": 6.19, "de": 5.97, "zh-Hans": 5.18,
         "zh-Hant": 5.18, "vi": 5.22}
DEFAULT = 6.5

_BLOCK = re.compile(r"[가-힣ぁ-ゖァ-ヺ一-鿿]")   # one Hangul block / kana / hanzi ≈ one syllable or mora
_VOWELS = re.compile(r"[aeiouyàâäáãåæéèêëíìîïóòôöõœúùûüýÿ]+", re.I)
_DIGITS = re.compile(r"\d")


def syllables(text: str, lang: str = "") -> int:
    n = len(_BLOCK.findall(text))
    rest = _BLOCK.sub(" ", text)
    for w in re.findall(r"[^\W\d_]+", rest):
        v = _VOWELS.findall(w)
        k = len(v)
        if lang == "fr" and k > 1 and re.search(r"(e|es|ent)$", w.lower()):
            k -= 1            # mute final e
        elif lang == "en" and k > 1 and w.lower().endswith("e") and not w.lower().endswith(("le", "ee")):
            k -= 1
        n += max(1, k)
    n += round(len(_DIGITS.findall(rest)) * 1.5)
    return n


def prior(lang: str) -> float:
    return PRIOR.get(lang, DEFAULT)


def calibrate(pairs: list[tuple[str, float]], lang: str, fallback: float) -> float:
    """Syllables per second of this voice in this language, from (text, spoken seconds) takes.
    Median of per-line rates over lines ≥1 s, so one odd take does not move the budget."""
    rates = sorted(syllables(t, lang) / s for t, s in pairs if s >= 1.0 and t.strip())
    if len(rates) < 3:
        return fallback
    return round(rates[len(rates) // 2], 2)
