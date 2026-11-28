"""Lay dubbed clips on the original timeline, then mix with the background bed."""
import array
import math
import subprocess
import wave
from pathlib import Path

from . import voice


GAP = 0.08
MAX_EARLY = 0.35  # local breathing adjustment, never a multi-second dialogue shift


def place(units: list[dict], clips: list[Path], total: float, out: Path,
          flow: list[float | None] | None = None) -> dict:
    """Place complete clips; respect anchors unless same-speaker content would overlap.

    Overlapping turns mix additively instead of pushing the next speaker late. Same-speaker
    overflow remains visible in metrics; no content is silently cut to satisfy an anchor.
    """
    rate = voice.RATE
    buf = array.array("i", [0]) * int(total * rate)
    cursor, starts, ends, offsets = None, [], [], []
    overlaps = 0
    speaker_ends = {}
    anchor_violations = 0
    flow = flow or [None] * len(units)
    for i, (u, c) in enumerate(zip(units, clips)):
        hard = i > 0 and (u.get("spk") != units[i - 1].get("spk")
                            or u.get("hard_anchor") or u.get("scene_cut"))
        if cursor is None or hard:
            start = u["start"]
        elif flow[i] is not None:
            start = max(cursor + flow[i], u["start"] - MAX_EARLY)
        else:
            start = max(u["start"], cursor + GAP)
        own_end = speaker_ends.get(u.get("spk") or "default")
        if own_end is not None:
            start = max(start, own_end + (0.0 if flow[i] == 0 and not hard else GAP))
        start = max(0.0, start)
        if (u.get("hard_anchor") or u.get("scene_cut")) and start > u["start"] + .001:
            anchor_violations += 1
        pcm = array.array("h", voice.pcm(c))
        end = start + len(pcm) / rate
        if cursor is not None and start < cursor:
            overlaps += 1
        starts.append(round(start, 3)); ends.append(round(end, 3))
        offsets.append(start - u["start"])
        a = int(start * rate)
        if a + len(pcm) > len(buf):
            buf.extend([0] * (a + len(pcm) - len(buf)))
        if cursor is None or start >= cursor:
            buf[a:a + len(pcm)] = array.array("i", pcm)
        else:
            for k, sample in enumerate(pcm):
                buf[a + k] += sample
        cursor = max(cursor or 0.0, end)
        speaker_ends[u.get("spk") or "default"] = end
    peak = max((abs(x) for x in buf), default=0)
    gain = min(1.0, 32767 / peak) if peak else 1.0
    pcm_out = array.array("h", (int(x * gain) for x in buf))
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(pcm_out.tobytes())
    stats = {"starts": starts, "ends": ends, "overlap_lines": overlaps, "anchor_violation_lines": anchor_violations,
             "overlap_headroom_gain_db": round(20 * math.log10(gain), 3),
             "tail_overflow": round(max(0.0, max(ends, default=0.0) - total), 3)}
    for name, values in (("late", [max(0., x) for x in offsets]),
                         ("early", [max(0., -x) for x in offsets]),
                         ("absolute", [abs(x) for x in offsets])):
        ordered = sorted(values) or [0.0]
        stats.update({f"{name}_max": round(ordered[-1], 3),
                      f"{name}_p95": round(ordered[min(len(ordered)-1, int(len(ordered)*.95))], 3),
                      f"{name}_lines": sum(x > .3 for x in values)})
    return stats


# The voice is mixed at the level the model gave it: no loudness normalization, no filters (2026-10-11,
# matching Inzeum's hosted readings: normalizing to -14 LUFS lifted the take's faint hiss along with the
# voice). Under the whole track runs a constant room tone at about -80 dBFS, so the hiss inside each clip
# does not switch on and off at every gap between lines (digital zeros there were heard as crackle).
# The limiter only catches peaks where voice and bed add up past full scale; it never changes the level.
ROOM_TONE = "anoisesrc=color=pink:sample_rate=48000:amplitude=0.0003:seed=7"
PEAK_GUARD = "alimiter=limit=0.95:level=disabled"


def mix(voice_wav: Path, bed: Path | None, out: Path) -> None:
    inputs = ["-i", str(voice_wav)] + (["-i", str(bed)] if bed else [])
    streams = "[v][b][t]" if bed else "[v][t]"
    fc = ("[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0[v];"
          + ("[1:a]aresample=48000[b];" if bed else "")
          + f"{ROOM_TONE},pan=stereo|c0=c0|c1=c0[t];"
          + f"{streams}amix=inputs={3 if bed else 2}:normalize=0:duration=first,{PEAK_GUARD}")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-ar", "48000",
                    "-c:a", "aac", "-b:a", "160k", str(out)], check=True)


def rms_db(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "astats=metadata=0:measure_overall=RMS_level:measure_perchannel=0",
                        "-f", "null", "-"], capture_output=True, text=True)
    vals = [line.rsplit(":", 1)[1].strip() for line in r.stderr.splitlines() if "RMS level dB" in line]
    try:
        return float(vals[-1])
    except (IndexError, ValueError):
        return -math.inf


BED_FLOOR_DB = 20.0   # a bed this far under the voice is separation residue (crackle on a talk with no music), not a score


def bed_gap_db(vocals: Path, bed: Path) -> float:
    """How far the separated bed sits under the voice, in dB (positive = quieter)."""
    return rms_db(vocals) - rms_db(bed)


def peaks(path: Path, hop: float = 0.05) -> list[int]:
    """Loudest sample in every `hop` seconds, 0-100 of full scale: enough for the studio to draw a waveform."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x, n = array.array("h", raw), int(8000 * hop)
    return [round(max(map(abs, x[i:i + n])) * 100 / 32768) for i in range(0, max(0, len(x) - n + 1), n)]
