# GPU separation service for VibeRick Dub (Cloud Run + NVIDIA L4). Same htdemucs model as the CPU worker.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg build-essential && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "demucs==4.0.1" soundfile "fastapi>=0.110" "uvicorn>=0.29" "google-cloud-storage>=2.18"
# Bake the weights so a cold start never downloads them.
RUN python -c "from demucs.pretrained import get_model; get_model('htdemucs')"
WORKDIR /srv
COPY app.py .
ENV PYTHONUNBUFFERED=1
CMD exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1
