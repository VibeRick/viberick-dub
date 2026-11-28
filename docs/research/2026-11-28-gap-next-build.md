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
