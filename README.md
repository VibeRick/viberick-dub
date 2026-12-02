# VibeRick Dub

**Paste a YouTube link or drop in a file. Get it back in up to 125 languages, in your own voice.**

VibeRick Dub is an AI dubbing agent on Google Cloud. Gemini watches the video, writes each line the way a native
speaker would say it, speaks it in the creator's own voice (with consent) or a matched voice for every other speaker,
then times the real audio against the speaker's seconds and rewrites what does not fit.

- Live app: https://viberick-dub.web.app
- Team VibeRick · Google Cloud AI Builder Cup 2026 · Media, Content & Digital Experiences

## What it does

```
YouTube link or uploaded file + up to 10 target languages
  → Cloud Run Job per video: download (or read the upload), Cloud Run GPU (NVIDIA L4) separates voice from music
  → Chirp 3 hears which language is spoken, timestamps every word and labels speakers
  → DIRECT, once per video: Gemini 4 watches the clip, fixes misheard words from what it hears and sees, and groups
       Chirp's words into lines by word index, with context and tone. The code turns indexes into seconds:
       no model ever writes a time
  → voice casting: the creator's cloned voice only behind two consent locks; Gemini picks a matching preset for everyone else
  → per language, all languages in parallel:
       WRITE    Gemini translates every line once, for that line's seconds
       SPEAK    Gemini TTS speaks the first lines; their measured length picks one pace for the video
       MEASURE  every line is spoken at that pace and its real audio is timed against the speaker's seconds
       REWRITE  a line still off goes back to Gemini with the measured difference, is spoken again,
                and is kept only if closer (two rounds at most); last resort, a tempo change of at most 10 %
  → every line is placed where the speaker started it, over the music bed → MP4 + M4A per language, SRT/VTT
```

`dub/native.py` is this engine (`DUB_ENGINE=native`, deployed). Videos over 10 minutes, or any failure, fall back to
the earlier classic engine in `dub/pipeline.py`. Every agent decision is written to Firestore, so the studio shows the
agent working live, and each line keeps the history of its takes. A creator can edit any line, hear it in the same
voice, and accept it; only that line is regenerated.

## Google Cloud

| Service | Role |
|---|---|
| Gemini 4 (`gemini-4-hydrogen`) | Watches the video: fixes misheard words from what it hears and sees, groups words into lines, casts a voice per person; writes and rewrites each line for its seconds |
| Gemini 3.8 Flash (Vertex AI) | Dubbing brief (tone, terms) and the classic engine's steps |
| Gemini TTS voice replication | The creator's own voice in other languages; presets for other speakers (SynthID watermarked) |
| Chirp 3 (Speech-to-Text v2) | Word timestamps, speaker labels and the spoken language: the timing backbone |
| Cloud Run Jobs | One worker execution per video (4 vCPU), so videos never queue behind each other |
| Cloud Run with GPU (NVIDIA L4) | htdemucs voice / music separation, scales to zero; CPU fallback in the worker |
| Cloud Run service | FastAPI API: jobs, signed upload URLs, line edits |
| Firestore | Jobs, the live agent event stream, per-line results, edits |
| Firebase Hosting | The studio; `/api/**` is rewritten to Cloud Run |
| Cloud Storage | Uploads (private, 2-day expiry); published MP4/M4A/SRT/VTT (public job outputs expire after 7 days) |
| Secret Manager · Artifact Registry · Cloud Build | Keys, container images, builds |

## Results (real cloud jobs, current engine)

Line length = a dubbed line's spoken seconds ÷ the speaker's seconds for that line. On time = 90–112 %.

| Run | Line length, median | Lines on time | Start to finish |
|---|---|---|---|
| Creator's own Korean tutorial, 3 min → 7 languages (en, es, hi, ja, ms, ta, zh) | 98.6 % | 125 / 140 | 8:05 |
| Same tutorial from its YouTube link → en, hi, ms, zh (3 Dec 2026) | 99.9 % | 66 / 68 | 6:27 |
| Creator's design tutorial, uploaded file → en, hi, ms, zh (3 Dec 2026) | 99.7 % | 91 / 92 | 5:06 |

Every line above is in the creator's own cloned voice, with consent and speaker verification recorded in the job log.
A YouTube link adds about a minute and a half for the download; more languages add only seconds, because every
language runs in parallel.

Earlier engine (classic, still the fallback), real cloud jobs:

| Run | Result |
|---|---|
| Korean tech explainer, full 15:05 → English, Japanese, Chinese | 366 / 369 lines passed Gemini's listening check |
| NASA *Houston We Have a Podcast* (two hosts), 3 min → Hindi, Tamil, Spanish | 124 / 129 passed · 9 min 7 s on Cloud Run |
| NASA *Curious Universe* (a man and a woman), 3 min → Hindi, Spanish | 88 / 90 passed · male and female voices cast automatically |
| Independent check: Chirp 3 transcribes each dubbed line back (median character error) | Hindi 6.9 % · Tamil 7.0 % · Spanish 0.0 % |
| Cost per dubbed minute and language (Gemini text + TTS, Chirp 3, Cloud Run; Google list prices, Nov 2026) | ≈ $0.04–0.08 |

### Timing research behind the classic engine

Same 3-minute NASA podcast into French, three runs per arm, measured by forced alignment of both voice tracks.

| | Slot timing | Phrase timing (`DUB_TIMING=v2`) |
|---|---|---|
| Speaker talks while the dub is silent | 46 % | 27 % |
| Speech overlap with the original, IoU median | 0.53 | 0.77 |
| Source pauses mirrored in the dub | 38 % | 79 % |
| Fillers and reactions kept (source has 28) | 6 | 20 |
| Line start error, median / p90 | 0.23 s / 0.60 s | 0.14 s / 0.72 s |

Professional human dubs score a median IoU of 0.73 on films and TV (Brannon et al., 2023): different content, so a
reference point and not a head-to-head test. The slowest tenth of line starts got later. This is one video.
`dub/timing.py`, `dub/phrases.py` and `dub/rate.py` name the papers each step comes from. `DUB_TIMING=v2` turns it
on (set on the deployed worker for the classic engine); if it fails for a language, that language falls back to slot timing.

`tools/roundtrip_check.py` reproduces the round-trip table (`docs/validation/`). Most residual Hindi/Tamil error is
English names written in native script. Automated checks are not a native-speaker rating.

## Consent

A cloned voice is used only when two locks agree: the video's channel belongs to a creator who recorded a spoken
consent statement, and the diarized speaker verifies against that recording (ECAPA cosine ≥ 0.45; the creator
scores 0.86–0.90, other people ≤ 0.09). Everyone else gets a preset voice that Gemini picks after listening to them.

## Run it

Python 3.12, [uv](https://docs.astral.sh/uv/), ffmpeg.

```bash
uv sync --no-default-groups --group dev
uv run --no-default-groups --group dev pytest        # offline test suite
uv sync --group sep                                  # + demucs/ECAPA for real synthesis
uv run python -m dub.pipeline https://youtu.be/<id> --max-sec 180 --to hi,es
```

Configuration is environment-only (`dub/config.py`): `GEMINI_API_KEY`, `GEMINI_TTS_API_KEY`, `DUB_GCP_PROJECT`,
`DUB_BUCKET`, `DUB_VOICE_ID`, `DUB_CONSENTED_CHANNELS`, `DUB_PROXY`, `DUB_ENGINE`, `DUB_TIMING`, `DUB_SEP_URL`. Paid APIs (Gemini, Chirp, TTS) bill per use.

Deploy: `gcloud builds submit` the Dockerfile → `gcloud run jobs update viberick-dub-worker --image …` and
`gcloud run deploy viberick-dub --image …` → `firebase deploy --only hosting:viberick-dub`.

## Limits

- The public app dubs the first 3 minutes of a video or uploaded file, up to 10 languages per job. The source language is heard
  from the audio (Chirp 3); tested with Korean, English, Japanese, Chinese and Hindi.
- A 3-minute video into 4 languages takes about 4–6 minutes start to finish; finished examples are under Samples.
- Overlapping speech goes to the dominant speaker. Lip sync is not attempted.
- Captions burned into the source video stay in the picture.

## Repository

`dub/` pipeline (one module per step) · `server/` API · `web/` studio · `tests/` · `tools/` validation and
publishing scripts · `deck/` submission deck (`build_v3.py`) · `demo/` submission film (Remotion) ·
`docs/` design notes and validation results.
