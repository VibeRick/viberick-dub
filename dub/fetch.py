"""Source → source.mp4, source.wav (48 kHz stereo), source.stt.flac (16 kHz mono), info.json.

Three kinds of source:
- an uploaded file, gs://<DUB_UPLOAD_BUCKET>/uploads/… (the web app PUTs it there through a signed URL);
- a public http(s) link straight to a media file (public IPs only, every redirect re-checked);
- a YouTube link.

YouTube asks cloud IPs to sign in, so when DUB_PROXY (a Webshare residential proxy) is set every attempt goes
through it; the direct attempt only runs without a proxy (local development). A "-rotate" user changes IP on every request, but YouTube binds media URLs to the IP
that fetched the page, so each attempt instead pins one sticky session (user-N) for the whole download. With max_sec only that section is downloaded, at ≤720p, to keep proxy bandwidth small."""
import json
import logging
import math
import os
import random
import re
import hashlib
import ipaddress
import socket
import subprocess
from pathlib import Path
from urllib.parse import urljoin, urlparse

_ID = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})")
_YT = re.compile(r"^https?://([a-z0-9-]+\.)?(youtube\.com|youtu\.be)/", re.I)
UPLOAD_BUCKET = os.environ.get("DUB_UPLOAD_BUCKET", "viberick-dub-uploads")
UPLOAD_PREFIX = f"gs://{UPLOAD_BUCKET}/uploads/"
MAX_BYTES = 2 * 1024 ** 3
# Untrusted files are opened only by these demuxers, over the local-file protocol only. Playlist and script
# formats (hls, concat, ffmetadata, subtitles …) can make ffmpeg read other files on the box, including
# /proc/self/environ, which holds the API keys, so they never get a chance to load.
MEDIA_DEMUXERS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,mp3,wav,ogg,flac,aac,avi,mpegts,asf"
SAFE_INPUT = ["-protocol_whitelist", "file", "-format_whitelist", MEDIA_DEMUXERS]


class SourceError(ValueError):
    """A problem with the video the user gave us; the message is written for them and shown as is."""


def kind(url: str) -> str:
    if url.startswith(UPLOAD_PREFIX) and ".." not in url:
        return "upload"
    if _YT.match(url):
        return "youtube"
    if urlparse(url).scheme in ("http", "https"):
        return "link"
    raise SourceError("Use an uploaded file, a public link to a media file, or a YouTube link.")


def video_id(url: str) -> str:
    """11-char id: the YouTube id, or a stable hash of the upload path / link (names the run directory)."""
    if kind(url) != "youtube":
        return "u" + hashlib.sha256(url.encode()).hexdigest()[:10]
    if m := _ID.search(url):
        return m.group(1)
    out = subprocess.run(["yt-dlp", "--get-id", url], capture_output=True, text=True, check=True)
    return out.stdout.strip().splitlines()[-1]


def _cmd(url: str, out_tmpl: str, max_sec: float | None, proxy: str | None) -> list[str]:
    h = 720 if max_sec else 1080
    cmd = ["yt-dlp", "-f", f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/b[ext=mp4][height<={h}]/bv*[height<={h}]+ba/b",
           "--merge-output-format", "mp4", "-o", out_tmpl, "--write-info-json", "--no-playlist",
           "--force-overwrites", url]
    if max_sec:
        cmd[1:1] = ["--download-sections", f"*0-{int(max_sec) + 2}"]
    if proxy:
        cmd[1:1] = ["--proxy", proxy]
    return cmd


PROXY_ATTEMPTS = 3
WEBSHARE_SESSIONS = 20000   # sticky sessions user-1 … user-20000 on the same account


def sticky(proxy: str) -> str:
    """http://acct-rotate:pw@host → http://acct-<random N>:pw@host; other proxies are used as given."""
    return re.sub(r"-rotate:", f"-{random.randint(1, WEBSHARE_SESSIONS)}:", proxy, count=1)


def _redact(text: str) -> str:
    return re.sub(r"//[^/@\s]+@", "//***@", text)


def _youtube(url: str, run_dir: Path, max_sec: float | None) -> dict:
    tmpl = str(run_dir / "source.%(ext)s")
    proxy = os.environ.get("DUB_PROXY")
    # Cloud IPs are always asked to sign in, so with a proxy the direct attempt is skipped (it cost ~10 s per job).
    attempts = [sticky(proxy) for _ in range(PROXY_ATTEMPTS)] if proxy else [None]
    for p in attempts:
        r = subprocess.run(_cmd(url, tmpl, max_sec, p), capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads((run_dir / "source.info.json").read_text())
        logging.warning("download attempt failed: %s", _redact((r.stderr or "").strip()[-300:]))
    raise RuntimeError("Could not download the video. Check that it is public and available, then retry.")


def _public(url: str) -> None:
    """Refuse links that resolve to private, loopback, link-local (metadata server) or otherwise internal hosts."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise SourceError("Use an http(s) link.")
    for info in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80)):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise SourceError("That link points to a private address.")


def _download_link(url: str, dst: Path) -> None:
    import httpx
    for _ in range(5):  # follow redirects by hand so every hop is checked
        _public(url)
        with httpx.stream("GET", url, follow_redirects=False, timeout=60) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers["location"])
                continue
            r.raise_for_status()
            n = 0
            with open(dst, "wb") as f:
                for chunk in r.iter_bytes(1 << 20):
                    n += len(chunk)
                    if n > MAX_BYTES:
                        raise SourceError("The file is larger than 2 GB.")
                    f.write(chunk)
            return
    raise SourceError("Too many redirects.")


def _file(url: str, run_dir: Path, max_sec: float | None) -> dict:
    """Uploaded file or direct media link → source.mp4 (+ an info dict shaped like yt-dlp's)."""
    name = Path(urlparse(url).path).name or "video"
    raw_p = run_dir / ("upload" + (Path(name).suffix[:8] or ".bin"))
    if kind(url) == "upload":
        from google.cloud import storage
        from . import config
        bucket, _, obj = url[5:].partition("/")
        storage.Client(project=config.GCP_PROJECT, credentials=config.gcp_credentials()).bucket(bucket).blob(
            obj).download_to_filename(raw_p)
    else:
        _download_link(url, raw_p)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", *SAFE_INPUT, "-print_format", "json", "-show_format",
                                       "-show_streams", str(raw_p)], capture_output=True, text=True).stdout or "{}")
    if not probe.get("format"):
        raise SourceError("That file isn't a video or audio format we can read.")
    streams = probe.get("streams", [])
    if not any(s.get("codec_type") == "audio" for s in streams):
        raise SourceError("The file has no audio track.")
    cut = ["-t", str(max_sec + 2)] if max_sec else []
    mp4 = run_dir / "source.mp4"
    if any(s.get("codec_type") == "video" for s in streams):
        # Copy when the codecs fit an mp4; otherwise re-encode once (H.264/AAC) so the player and muxer can use it.
        if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *SAFE_INPUT, "-i", str(raw_p), *cut, "-map", "0:v:0", "-map", "0:a:0",
                           "-c", "copy", "-movflags", "+faststart", str(mp4)]).returncode != 0:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *SAFE_INPUT, "-i", str(raw_p), *cut, "-map", "0:v:0", "-map", "0:a:0",
                            "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-movflags", "+faststart", str(mp4)],
                           check=True)
    else:  # audio only: still produce source.mp4 so later steps find the audio in one place
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *SAFE_INPUT, "-i", str(raw_p), *cut, "-vn", "-c:a", "aac", str(mp4)],
                       check=True)
    import hashlib
    with open(raw_p, "rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()   # lets the creator's own known files keep his consent (config.CONSENTED_FILES)
    raw_p.unlink()
    title = Path(name).stem.replace("_", " ")[:120] or "Uploaded video"
    return {"id": video_id(url), "title": title, "channel": None, "channel_id": None, "sha256": sha,
            "duration": float(probe.get("format", {}).get("duration") or 0), "description": "", "tags": [],
            "thumbnail": None}


def _readable(path: Path) -> bool:
    return path.exists() and subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                            capture_output=True).returncode == 0


def fetch(url: str, run_dir: Path, max_sec: float | None = None) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    info_p = run_dir / "info.json"
    if info_p.exists() and (run_dir / "source.wav").exists():
        info = json.loads(info_p.read_text())
        if not info.get("partial_sec") or (max_sec and info["partial_sec"] >= max_sec):
            return info
    raw = _youtube(url, run_dir, max_sec) if kind(url) == "youtube" else _file(url, run_dir, max_sec)
    duration = raw.get("duration")
    if raw.get("is_live") or raw.get("live_status") in {"is_live", "is_upcoming", "post_live"}:
        raise SourceError("Live streams are not supported. Use a finished video with a known duration.")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        raise SourceError("This video's duration is unavailable. Use a finished video with a known duration.")
    if kind(url) == "youtube" and (run_dir / "source.mp4").exists() and not _readable(run_dir / "source.mp4"):
        (run_dir / "source.mp4").unlink()   # a cut-off download ("moov atom not found"): fetch it once more
        raw = _youtube(url, run_dir, max_sec)
    for args, name in ((["-ac", "2", "-ar", "48000"], "source.wav"),
                       (["-ac", "1", "-ar", "16000", "-c:a", "flac"], "source.stt.flac")):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(run_dir / "source.mp4"), "-vn",
                        *args, str(run_dir / name)], check=True)
    info = {k: raw.get(k) for k in ("id", "title", "channel", "channel_id", "duration", "description", "tags",
                                    "thumbnail", "sha256")}
    if max_sec and raw.get("duration", 0) > max_sec:
        info["partial_sec"] = max_sec
    info_p.write_text(json.dumps(info, ensure_ascii=False, indent=1))
    return info
