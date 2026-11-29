"""Voice / background split with demucs htdemucs. Output: vocals.wav, bed.wav.

With DUB_SEP_URL set, the split runs on the GPU service (sep_service/, Cloud Run + L4, same model and settings) and
falls back to the local CPU run if that service fails for any reason. Without it, CPU only, as before.
"""
import logging
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

from . import config

log = logging.getLogger(__name__)
SEP_URL = os.environ.get("DUB_SEP_URL", "").rstrip("/")
SEP_TIMEOUT = float(os.environ.get("DUB_SEP_TIMEOUT", "600"))


def separate(run_dir: Path, source: Path | None = None) -> tuple[Path, Path]:
    vocals, bed = run_dir / "vocals.wav", run_dir / "bed.wav"
    if vocals.exists() and bed.exists():
        return vocals, bed
    src = source or run_dir / "source.wav"
    if SEP_URL:
        t = time.time()
        try:
            info = _gpu(src, vocals, bed)
            log.warning("separation on GPU in %.1f s %s", time.time() - t, info)
            return vocals, bed
        except Exception as e:  # any GPU-side failure must not fail the dub: the CPU path below still works
            for p in (vocals, bed):
                p.unlink(missing_ok=True)
            log.warning("GPU separation failed after %.1f s, falling back to CPU: %r", time.time() - t, e)
    return _cpu(src, run_dir, vocals, bed)


def _cpu(src: Path, run_dir: Path, vocals: Path, bed: Path) -> tuple[Path, Path]:
    out = run_dir / "sep"
    # In the container demucs is installed in the main env; locally it lives in the `sep` group.
    py = [sys.executable] if os.environ.get("DUB_IN_CONTAINER") else ["uv", "run", "--group", "sep", "python"]
    subprocess.run([*py, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-d", "cpu",
                    "-o", str(out), str(src)], check=True)
    d = out / "htdemucs" / src.stem
    shutil.move(d / "vocals.wav", vocals)
    shutil.move(d / "no_vocals.wav", bed)
    shutil.rmtree(out)
    return vocals, bed


def _gpu(src: Path, vocals: Path, bed: Path) -> dict:
    """Stage the source in the private bucket, ask the GPU service to split it, fetch both stems, clean up."""
    import google.auth.transport.requests
    import google.oauth2.id_token
    import httpx
    from google.cloud import storage

    bucket = storage.Client(project=config.GCP_PROJECT, credentials=config.gcp_credentials()).bucket(config.BUCKET)
    prefix = f"sep/{uuid.uuid4().hex}/"
    try:
        bucket.blob(prefix + "source.wav").upload_from_filename(src, content_type="audio/wav")
        token = google.oauth2.id_token.fetch_id_token(google.auth.transport.requests.Request(), SEP_URL)
        r = httpx.post(f"{SEP_URL}/separate", headers={"Authorization": f"Bearer {token}"}, timeout=SEP_TIMEOUT,
                       json={"src": f"gs://{config.BUCKET}/{prefix}source.wav", "dst": f"gs://{config.BUCKET}/{prefix}"})
        r.raise_for_status()
        bucket.blob(prefix + "vocals.wav").download_to_filename(vocals)
        bucket.blob(prefix + "bed.wav").download_to_filename(bed)
        return r.json()
    finally:
        for b in bucket.list_blobs(prefix=prefix):
            b.delete()
