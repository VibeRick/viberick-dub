"""GPU voice / background split (Cloud Run service with an NVIDIA L4).

POST /separate {"src": "gs://bucket/prefix/source.wav", "dst": "gs://bucket/prefix/"}
→ writes vocals.wav and bed.wav under dst and returns timings. Runs the same demucs command as dub/separate.py,
on CUDA instead of CPU, so the output is the same model and settings. One request at a time per instance.
"""
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from google.cloud import storage
from pydantic import BaseModel

app = FastAPI()
gcs = storage.Client()


class Req(BaseModel):
    src: str
    dst: str


def _split(uri: str) -> tuple[str, str]:
    if not uri.startswith("gs://"):
        raise HTTPException(400, "gs:// URIs only")
    bucket, _, name = uri[5:].partition("/")
    return bucket, name


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.post("/separate")
def separate(r: Req) -> dict:
    sb, sn = _split(r.src)
    db, dn = _split(r.dst.rstrip("/") + "/")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "source.wav"
        t0 = time.time()
        gcs.bucket(sb).blob(sn).download_to_filename(src)
        t1 = time.time()
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-d", "cuda",
                        "-o", str(tmp / "sep"), str(src)], check=True, capture_output=True)
        t2 = time.time()
        d = tmp / "sep" / "htdemucs" / "source"
        out = gcs.bucket(db)
        out.blob(dn + "vocals.wav").upload_from_filename(d / "vocals.wav", content_type="audio/wav")
        out.blob(dn + "bed.wav").upload_from_filename(d / "no_vocals.wav", content_type="audio/wav")
        shutil.rmtree(tmp / "sep")
        return {"download_sec": round(t1 - t0, 1), "separate_sec": round(t2 - t1, 1),
                "upload_sec": round(time.time() - t2, 1)}
