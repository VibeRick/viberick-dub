# VibeRick Dub finale deck (HTML, 2026-11-29)

- `index.html`: the deck (arrows/space to move, opens at `#s1`). `VibeRick-Dub-deck.pdf`: 16 pages, 1920x1080. `png/`: one image per slide.
- Rebuild: `uv run --with qrcode python deck-html/build.py`, then `node deck-html/export.mjs` from a folder with playwright installed.
- Story order follows film v9 (draft9), laid onto the prescribed template's sections (each slide's eyebrow is its template heading).
- Colours mean what they mean in the film: graphite = speaker, blue = dub, green = fits, red = misses.

## Numbers and where they come from
| On slide | Value | Source |
|---|---|---|
| Median line length | 98% | film v9 timing/grid scenes (as stated by Jaeho; source run not re-verified) |
| Per-language line length, lines on time, 8:05, 306 takes, 6:18 | 94–98%, 125/140 (90–112% rule) | job ObxjRToDAa0-e27c347aee8fa874 (studio + landing Firestore log), same run as the film's cloud scene |
| Run timeline segments | event times | `viberick-dub-gpu/web/showcase.js` RUN (Firestore events) |
| Line 10 takes | 6.2 / 6.6 / 7.8 / 9.9 of 10.0 s | `demo/remotion/src/film9/film.json` loop (x_ko_en line 10) |
| Rythmo band 98/94/98 | first 19 s | `film9/rythmo.json` (film run, not e27c34) |
| Cultural notes, casting | Gemini 4 output | `film9/film.json` understand.notes, `film9/cast.json` |
| ~4 min for 2:23 into 4 languages | 4:02 | landing wall-clock table; Firestore job whnDBzbaB7s-51a10359b8869817 (third-party footage: number only) |
| 46/46 speakers, 29–38 s separation | earlier engine | NASA public-domain runs |
| Cost ~$0.05, ~75% | estimate | list prices, NOT re-measured on Gemini 4 engine |

## Before submitting (item 8)
- Swap `LINKS["video"]` in build.py for the v9 upload, rebuild, re-export (QR regenerates).
- Recapture `assets/landing.png`, `run.png`, `studio.png` from the live site after the cutover (they are from the local dev server).
