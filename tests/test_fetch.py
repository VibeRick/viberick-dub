import re
from dub import fetch


def test_cmd_limits_section_and_height_when_partial():
    cmd = fetch._cmd("https://youtu.be/x", "/tmp/o.%(ext)s", max_sec=180, proxy=None)
    assert "--download-sections" in cmd and "*0-182" in cmd
    assert any("height<=720" in c for c in cmd)


def test_cmd_uses_proxy_when_given():
    cmd = fetch._cmd("https://youtu.be/x", "/tmp/o.%(ext)s", max_sec=None, proxy="http://p:1")
    assert cmd[cmd.index("--proxy") + 1] == "http://p:1"


import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest


@pytest.mark.parametrize("metadata", [
    {"duration": None}, {"duration": 0}, {"duration": float("inf")},
    {"duration": 10, "is_live": True}, {"duration": 10, "live_status": "is_upcoming"},
])
def test_unsupported_duration_or_live_fails_before_conversion(tmp_path, monkeypatch, metadata):
    (tmp_path / "source.info.json").write_text(json.dumps(metadata))
    run = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(fetch.subprocess, "run", run)
    with pytest.raises(ValueError, match="finished video"):
        fetch.fetch("https://youtu.be/test", tmp_path)
    assert run.call_count == 1
    assert run.call_args.args[0][0] == "yt-dlp"


def test_download_error_never_exposes_proxy_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("DUB_PROXY", "http://user:secret@proxy")
    run = Mock(return_value=SimpleNamespace(returncode=1, stderr="ERROR: http://user:secret@proxy"))
    monkeypatch.setattr(fetch.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="Check that it is public") as error:
        fetch.fetch("https://youtu.be/test", tmp_path)
    assert "secret" not in str(error.value)
    assert run.call_count == fetch.PROXY_ATTEMPTS   # proxy only: the direct attempt always fails on Cloud Run


def test_rotating_webshare_user_becomes_a_sticky_session_per_attempt():
    s = fetch.sticky("http://acct-rotate:pw@p.webshare.io:80")
    assert re.fullmatch(r"http://acct-\d+:pw@p\.webshare\.io:80", s)
    assert fetch.sticky("http://plain:pw@host:1") == "http://plain:pw@host:1"
    assert fetch._redact("ERROR via http://acct-7:pw@p.webshare.io:80") == "ERROR via http://***@p.webshare.io:80"


def test_source_kinds_and_ids():
    up = fetch.UPLOAD_PREFIX + "abc/talk.mp4"
    assert fetch.kind("https://www.youtube.com/watch?v=bc3_IC_5P_I") == "youtube"
    assert fetch.kind(up) == "upload"
    assert fetch.kind("https://cdn.example.com/a.mp4") == "link"
    assert fetch.video_id(up) == fetch.video_id(up) and len(fetch.video_id(up)) == 11
    for bad in ("gs://other-bucket/uploads/a.mp4", "file:///etc/passwd", fetch.UPLOAD_PREFIX + "../x"):
        with pytest.raises(ValueError):
            fetch.kind(bad)


def test_links_to_internal_hosts_are_refused():
    for url in ("http://169.254.169.254/computeMetadata/v1/", "http://127.0.0.1/a.mp4", "http://10.0.0.5/a.mp4",
                "http://metadata.google.internal/x"):
        with pytest.raises((ValueError, OSError)):
            fetch._public(url)


def test_youtube_with_proxy_never_tries_direct(tmp_path, monkeypatch):
    monkeypatch.setenv("DUB_PROXY", "http://acct-rotate:pw@proxy")
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=1, stderr="no")

    monkeypatch.setattr(fetch.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        fetch.fetch("https://youtu.be/bc3_IC_5P_I", tmp_path)
    assert calls and all("--proxy" in c for c in calls)


def test_untrusted_files_open_only_with_media_demuxers(tmp_path, monkeypatch):
    """A playlist disguised as a video must not get ffmpeg to read other files on the box."""
    import shutil
    import pytest
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe not installed")
    secret = tmp_path / "secret.txt"
    secret.write_text("GEMINI_API_KEY=x")
    evil = tmp_path / "in" / "evil.mp4"
    evil.parent.mkdir()
    evil.write_text(f"ffconcat version 1.0\nfile '{secret}'\n")
    monkeypatch.setattr(fetch, "_download_link", lambda url, dst: shutil.copy(evil, dst))
    run = tmp_path / "run"
    run.mkdir()
    with pytest.raises(ValueError, match="format"):
        fetch._file("https://example.com/evil.mp4", run, None)
