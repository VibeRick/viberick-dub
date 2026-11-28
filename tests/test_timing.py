"""Phrase timing: syllable budgets, the duration penalty and the padding guard (offline)."""
from dub import rate, timing


def test_syllables_cross_script():
    assert rate.syllables("안녕하세요", "ko") == 5
    assert rate.syllables("hello there", "en") == 3
    assert rate.syllables("une grande équipe", "fr") == 4


def test_calibrate_needs_three_takes_and_uses_median():
    assert rate.calibrate([("hello there", 1.0)], "en", 6.0) == 6.0
    pairs = [("la la la la", 1.0), ("la la la la la la", 1.0), ("la " * 20, 1.0)]
    assert rate.calibrate(pairs, "en", 6.0) == 6.0


def test_penalty_punishes_overrun_more_than_gap():
    assert timing.penalty(2.0, 2.0) == 0
    assert timing.penalty(3.0, 2.0) > timing.penalty(1.0, 2.0)


def test_padded_rejects_invented_content():
    src = "we are ready"
    assert not timing.padded(src, "nous sommes prêts", "en", "fr")
    assert timing.padded(src, "nous sommes prêts, dix, neuf, huit, sept, six, cinq, quatre", "en", "fr")


def test_joined_and_speech_seconds_skip_tags():
    phr = [{"start": 0.0, "end": 1.0, "tag": False, "text": "a"},
           {"start": 1.2, "end": 1.8, "tag": True, "text": "[laughs]"},
           {"start": 2.0, "end": 3.0, "tag": False, "text": "b"}]
    assert timing.joined(["un", "[laughs]", "deux"], phr) == "un deux"
    assert timing.speech_seconds(phr) == 2.0
