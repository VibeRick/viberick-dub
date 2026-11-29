"""Paths, model ids, languages, and credentials. Never prints secrets."""
import os
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = Path(os.environ.get("DUB_RUNS", ROOT / "runs"))

TEXT_MODEL = os.environ.get("DUB_TEXT_MODEL", "gemini-3.8-flash")
TTS_MODEL = os.environ.get("DUB_TTS_MODEL", "gemini-3.8-flash-tts")
VOICE_ID = os.environ.get("DUB_VOICE_ID", "voice_v6oqh4nu2jaw")   # Jaeho's replicated voice (Tier 3 project)
FALLBACK_VOICE = "Puck"
# Consent gate: the cloned voice is used only for channels whose owner recorded consent.
CONSENTED_CHANNELS = set(filter(None, os.environ.get("DUB_CONSENTED_CHANNELS", "UCtcp7RtJMf8hWCKScSctioA").split(",")))
# The same consent for files the creator uploads himself: an upload has no channel, so the file's SHA-256 stands in for it.
# The second lock is unchanged: only a speaker whose voice matches the consent recording gets the cloned voice.
CONSENTED_FILES = set(filter(None, os.environ.get("DUB_CONSENTED_FILES", ",".join((
    "53ca90d4a29e0173dfc879682d1d24c0d1eca63d637e075df6274d4c671c90a4",   # design tutorial, first 3 min
    "2b49a5c686689ae252dbd50e323298a1b49da46cf7f69ccf4d18d85f4dcaf6aa",   # team intro
    "b6cbfa2d6ba4e13a4b1fd6fab98c1ba7b37d69f6ee701b62469bfafede4c05a4",   # Jaeho's intro clip
))).split(",")))
ACTIVE = {"voice": VOICE_ID}   # one job per process; set by pipeline.main


def voice_for(info: dict) -> str:
    return VOICE_ID if info.get("channel_id") in CONSENTED_CHANNELS or info.get("sha256") in CONSENTED_FILES else FALLBACK_VOICE

GCP_PROJECT = os.environ.get("DUB_GCP_PROJECT", "viberick")
GCP_ACCOUNT = os.environ.get("DUB_GCP_ACCOUNT", "jaeho.shin@viberick.com")
BUCKET = os.environ.get("DUB_BUCKET", "viberick-dub-lab")
STT_LOCATION = "us"          # chirp_3 runs only in us / eu

from .languages import LANGUAGES  # noqa: E402

LANGS = {code: name for code, (name, _) in LANGUAGES.items()}   # every target Gemini TTS speaks
DEFAULT_LANGS = ("ko", "en", "ja", "zh-Hans")                     # when a job names none
MAX_LANGS_PER_JOB = 10
CHIRP_CODES = {"ko": "ko-KR", "en": "en-US", "ja": "ja-JP", "zh-Hans": "cmn-Hans-CN"}


def chirp_code(lang: str) -> str:
    """Chirp 3 locale for a language; anything else is left to Chirp's own language detection."""
    return CHIRP_CODES.get(lang, "auto")


def source_code(detected: str) -> str | None:
    """Our language code for the one Chirp detected ("hi", "cmn-Hans-CN", "es-US"…); None if we can't dub from it."""
    base = detected.split("-")[0].lower()
    if base in ("cmn", "zh"):
        return "zh-Hant" if "Hant" in detected or detected.endswith(("TW", "HK")) else "zh-Hans"
    return base if base in LANGS else None


@cache
def gemini_key() -> str:
    """Use only an explicitly supplied key; never search other projects or Keychain."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY explicitly from this project's approved secret source")
    return key


@cache
def tts_key() -> str:
    """TTS and stored voices must belong to the explicitly configured TTS project."""
    key = os.environ.get("GEMINI_TTS_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set GEMINI_TTS_API_KEY explicitly from the approved project that owns the voice")
    return key


def gcp_token() -> str:
    """Access token for the viberick account. Not cached: tokens expire after ~1 h."""
    if t := os.environ.get("GCP_TOKEN"):
        return t
    r = subprocess.run(["gcloud", "auth", "print-access-token", "--account", GCP_ACCOUNT],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


def gcp_credentials():
    """Locally: the viberick gcloud account's token (never the Mac's ADC, which is another venture).
    On Cloud Run (K_SERVICE / CLOUD_RUN_JOB set): the attached service account."""
    if os.environ.get("K_SERVICE") or os.environ.get("CLOUD_RUN_JOB"):
        import google.auth
        return google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])[0]
    from google.oauth2.credentials import Credentials
    return Credentials(gcp_token())
