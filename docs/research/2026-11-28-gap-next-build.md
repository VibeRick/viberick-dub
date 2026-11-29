# Gap: live build vs the native-simple build (2026-11-28)

Metric: `quality-eval/yt-autodub/vad_sync.py` (Silero VAD on htdemucs vocal stems, 10 ms frames). Same metric as the YouTube benchmark in `quality-eval/yt-autodub/RESULT.md`.
New-build dub tracks were assembled from `sync-research/native/out/<run>/fin/NNNN.wav`, each placed at the line's `start`.

| Clip | Build | IoU | Gap (silent while original speaks) | Extra speech | Speech ratio | Pauses kept |
|---|---|---|---|---|---|---|
| NASA podcast bc3_IC_5P_I 0:00–3:00, EN→KO | live phrase timing (base2) | 0.757 | 22.9% | 2.4% | 0.79 | 0.375 (n=8) |
| same | native simple (u_en_ko) | **0.871** | **10.7%** | 2.7% | 0.92 | 0.25 (n=8) |
| Jaeho tutorial 0:00–3:00, KO→EN | native simple (u_ko_en) | 0.716 | 17.9% | 15.1% | 0.97 | 0.29 (n=51) |

Reading:
- EN→KO reaches YouTube auto-dub's level (about 10%) on this clip. n=1.
- KO→EN fills the right total time (0.97) but lands it in the wrong places: the speaker pauses 51 times inside lines, and a line-level dub talks through them (extra speech 15%).
- Next: place sub-phrases at the speaker's pauses with the MMS alignment the live build already runs (phrase timing + one pace per video).
- Pauses kept falls in both new-build runs. Watch it as a guard metric.

Landing: `web/index.html` `.gap` block shows these, labelled "in testing".

## Product run, Gemini 4 engine (2026-11-28 22:08 KST)

Job `ObxjRToDAa0-58e8879b338e5cb6` on the dev worker (`DUB_ENGINE=native`), Jaeho's tutorial, first 3 min, 7 languages.
Gap = `silent_while` from `quality-eval/yt-autodub/vad_sync.py` (job `vocals.wav` vs `dub/<lang>.voice.wav`, from the job workspace).

| Language | Previous engine (job ObxjRToDAa0-ad1a91) | Gemini 4 engine | IoU new |
|---|---|---|---|
| en | 26.0% | 17.0% | 0.726 |
| zh-Hans | 25.4% | 12.1% | 0.778 |
| ms | 25.4% | 13.9% | 0.758 |
| ta | 26.4% | 14.2% | 0.758 |
| hi | – | 15.0% | 0.747 |
| es | – | 15.5% | 0.743 |
| ja | – | 13.3% | 0.762 |

Same four languages: mean 25.8% before, 14.3% now. Job report: 149/154 lines on time, line fill 94–96%, 93 rewrites kept,
12:31 start to finish. One run (n=1).

## Line gap on our own lines (2026-11-29)

Line gap = of the time the speaker is saying a line (the job's `units.json` lines), the share where the dub is silent
(`quality-eval/yt-autodub/line_gap.py`, Silero VAD on `dub/<lang>.voice.wav`). Lower is better. Even the original speaker
is silent for about 10% of their own line time, so 0% is not reachable on this metric.

| Language | job 58e887 (Nov 28) | job 7a33 (3 rewrite rounds) | job e27c34 (2 rounds, landing reference) |
|---|---|---|---|
| en | – | 8.8% | 11.9% |
| es | – | 9.2% | 8.0% |
| hi | – | 34.6% (fell back to the classic engine: Gemini returned 1 of 19 lines; fixed in 5ee46d4) | 8.9% |
| ja | – | 7.5% | 10.3% |
| ms | – | 6.9% | 8.0% |
| ta | – | 6.0% | 9.9% |
| zh-Hans | – | 7.4% | 7.4% |
| range | 7.4–12.1% | 6.0–9.2% (native languages) | 7.4–11.9% |

e27c34: 8:06 start to finish, line length (fill) 0.94–0.98, per-line median 98.6%, 88 lines rewritten (107 kept takes, 132 tried).
7a33 vs e27c34 is one run each (n=1); rewrite rounds stay (1, 2) until decided.
Engine session, after the 240/min speech pacing (13bdda6) and fit-before-speak (523a76a): job ObxjRToDAa0-1d9acac1c0768a00,
5:42 start to finish, line length median 99–100% in every language, 147 of 154 lines inside 90–112%. One run.
