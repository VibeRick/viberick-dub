# GPU leverage and background separation (2026-11-28)

## Separation (decided, see experiments/2026-11-21-bgm/README.md)
- htdemucs two-stem (vocals vs everything else). The bed keeps music, sound effects and room tone.
- Speech leak in the bed (share of source words Chirp 3 still hears): 0–2.4% on 4 real videos; 2 of 455 words on a
  3-minute challenge video with loud music, effects and shouting. MelBand RoFormer: +0.5–1.5 dB music SDR but 60–94%
  word leak on real videos, so rejected by ear.
- Non-verbal tags ([laughter]) become their own phrases and are filled with the speaker's original vocal-stem audio
  (dub/phrases.py), so laughs and reactions are not re-spoken.
- Cloud Run GPU service viberick-dub-sep (asia-southeast1, NVIDIA L4, maxScale 3) with CPU fallback (dub/separate.py).
  15 min of audio: 29–38 s on the L4 vs 484–663 s on the 4-vCPU worker.
- Live worker (viberick-dub-worker) does NOT set DUB_SEP_URL yet; only viberick-dub-worker-dev does.

## Same job, CPU vs GPU separation (n=1 each)
ObxjRToDAa0, first 3 min → en, zh-Hans, ms, ta.

| Event (s after download) | CPU job ObxjRToDAa0-ad1a91 | GPU job ObxjRToDAa0-1f11f598c0fa6069 |
|---|---|---|
| separated | 113 | 59 |
| translated (last) | 186 | 137 |
| voiced (last) | 301 | 221 |
| first language done | 388 | 324 |
| done | 433 | 360 |
| sec_total (incl. start + download) | 548.9 | 465.5 |

Caveats: one run each; the GPU run split the video into 20 lines per language, the CPU run into 25; Gemini latency varies.

## Next bottleneck: the tail after the last repair
Last line event → language_done: 60–104 s (CPU job) and 98–125 s (GPU job). This window places every phrase,
force-aligning each TTS take with MMS (torchaudio MMS_FA) behind one process-wide lock (dub/phrases.py `_lock`),
so four languages align one at a time, then mixes and uploads.
- MMS_FA on CPU (M-series Mac, 4 threads): 123 / 234 / 473 ms for 3 / 6 / 12 s of audio (~40 ms per audio second).
- Options, cheapest first: (1) batch emissions per language instead of per line; (2) run alignment on the GPU
  service next to htdemucs (same container, CUDA torch); (3) drop the global lock and give each language its own
  model instance (memory cost not measured). Expected saving: most of the 1–2 minute tail. Not measured yet.

## Fix applied (local, dev branch, not deployed): no lock around alignment inference
Profiled on the GPU job's real workspace (gs://viberick-dub-lab/workspaces/ObxjRToDAa0-1f11f598c0fa6069), replaying
`phrases.respace` for all 80 lines of the 4 languages exactly as the pipeline runs it (languages in parallel, lines
in order), M-series Mac, torch 4 threads:

| Variant | Wall | Output |
|---|---|---|
| Before: global lock around the MMS forward pass | 17.2 s | baseline |
| After: lock only guards the first model load | **9.4 s** (1.8x) | 340 wav files byte-identical to baseline |
| (tried) 8 lines in parallel, torch 1 thread | 8.4 s | not adopted: small extra gain, changes torch threading globally |

The tail after the last repair was 98–125 s on Cloud Run; alignment is most of it, so expect roughly half of that
back. Not yet measured on Cloud Run: needs the worker redeployed (Jaeho deploys the worker).
