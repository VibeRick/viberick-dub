from pathlib import Path

from dub import separate


def _fake_cpu(src, run_dir, vocals, bed):
    vocals.write_bytes(b"cpu")
    bed.write_bytes(b"cpu")
    return vocals, bed


def test_gpu_failure_falls_back_to_cpu(tmp_path: Path, monkeypatch):
    (tmp_path / "source.wav").write_bytes(b"x")
    monkeypatch.setattr(separate, "SEP_URL", "https://sep.example")

    def boom(src, vocals, bed):
        vocals.write_bytes(b"partial")  # a half-written stem must not survive the fallback
        raise RuntimeError("GPU down")

    monkeypatch.setattr(separate, "_gpu", boom)
    monkeypatch.setattr(separate, "_cpu", _fake_cpu)
    v, b = separate.separate(tmp_path)
    assert v.read_bytes() == b"cpu" and b.read_bytes() == b"cpu"


def test_gpu_used_when_configured(tmp_path: Path, monkeypatch):
    (tmp_path / "source.wav").write_bytes(b"x")
    monkeypatch.setattr(separate, "SEP_URL", "https://sep.example")

    def ok(src, vocals, bed):
        vocals.write_bytes(b"gpu")
        bed.write_bytes(b"gpu")
        return {"separate_sec": 9.3}

    monkeypatch.setattr(separate, "_gpu", ok)
    monkeypatch.setattr(separate, "_cpu", lambda *a: (_ for _ in ()).throw(AssertionError("CPU must not run")))
    v, _ = separate.separate(tmp_path)
    assert v.read_bytes() == b"gpu"


def test_no_url_means_cpu_only(tmp_path: Path, monkeypatch):
    (tmp_path / "source.wav").write_bytes(b"x")
    monkeypatch.setattr(separate, "SEP_URL", "")
    monkeypatch.setattr(separate, "_gpu", lambda *a: (_ for _ in ()).throw(AssertionError("GPU must not run")))
    monkeypatch.setattr(separate, "_cpu", _fake_cpu)
    v, _ = separate.separate(tmp_path)
    assert v.read_bytes() == b"cpu"
