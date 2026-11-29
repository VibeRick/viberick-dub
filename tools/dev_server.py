"""Run the studio and the API together on one local origin: http://localhost:8790

    uv run python -m tools.dev_server

/api/** goes to server.app (as on Firebase Hosting); everything else is served from web/.
Jobs start the dev worker (viberick-dub-worker-dev) unless DUB_WORKER_JOB says otherwise.
Credentials: the viberick gcloud account (dub.config.gcp_credentials), never the Mac's default ADC."""
import os

os.environ.setdefault("DUB_WORKER_JOB", "viberick-dub-worker-dev")
os.environ["DUB_LOCAL"] = "1"

import uvicorn  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from server.app import app  # noqa: E402

app.mount("/", StaticFiles(directory="web", html=True), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8790")))
