"""Worker protocol: drive runner.synth() against a fake worker to pin the contract."""

from pathlib import Path

from omni_tts import runner
from omni_tts.registry import Engine


FAKE_WORKER = '''
import argparse, json, sys
p = argparse.ArgumentParser()
p.add_argument("--text"); p.add_argument("--out"); p.add_argument("--device", default="cpu")
p.add_argument("--reference", default=None); p.add_argument("--variant", default=None)
p.add_argument("--runs", type=int, default=1); p.add_argument("--language", default="en")
p.add_argument("--stdin", action="store_true")
a = p.parse_args()
for i in range(a.runs):
    print(json.dumps({"ok": True, "run_index": i, "ttfa_ms": 12.0, "gen_s": 0.05,
                      "audio_s": 1.0, "peak_mem_mb": 100.0, "peak_vram_mb": None}), flush=True)
'''


def _fake_engine(tmp_path, monkeypatch, worker_body=FAKE_WORKER):
    import sys

    from omni_tts import paths
    workers = tmp_path / "workers"
    workers.mkdir()
    (workers / "fake_runner.py").write_text(worker_body)
    envdir = tmp_path / "envs" / "fake"
    bindir = envdir / "bin"
    bindir.mkdir(parents=True)
    (bindir / "python").symlink_to(sys.executable)
    monkeypatch.setattr(paths, "WORKERS_DIR", workers)
    monkeypatch.setenv("OMNI_TTS_HOME", str(tmp_path))
    return Engine(name="fake", display="Fake", cluster="fake", kind="predefined",
                  worker="fake_runner.py")


def test_synth_parses_protocol(tmp_path, monkeypatch):
    e = _fake_engine(tmp_path, monkeypatch)
    results = runner.synth(e, "hello", tmp_path / "o.wav", runs=3)
    assert len(results) == 3
    assert all(r.ok for r in results)
    assert results[0].rtf == 1.0 / 0.05
    assert results[2].run_index == 2


def test_synth_resolves_relative_out_path(tmp_path, monkeypatch):
    """Workers run with cwd=WORKERS_DIR — a caller-relative --out must still
    land relative to the caller (regression: examples wrote into workers/)."""
    body = FAKE_WORKER + '\nimport pathlib; pathlib.Path(a.out).write_bytes(b"RIFF")\n'
    e = _fake_engine(tmp_path, monkeypatch, worker_body=body)
    monkeypatch.chdir(tmp_path)
    results = runner.synth(e, "hello", Path("sub/o.wav"))
    assert results[0].ok
    assert (tmp_path / "sub" / "o.wav").exists()


def test_synth_missing_env_is_actionable(tmp_path, monkeypatch):
    from omni_tts import paths
    monkeypatch.setenv("OMNI_TTS_HOME", str(tmp_path / "nowhere"))
    monkeypatch.setattr(paths, "WORKERS_DIR", tmp_path)
    e = Engine(name="ghost", display="Ghost", cluster="ghost", kind="predefined", worker="x.py")
    results = runner.synth(e, "hi", tmp_path / "o.wav")
    assert not results[0].ok
    assert "omni-tts install ghost" in results[0].error


def test_synth_reports_worker_error(tmp_path, monkeypatch):
    bad = 'import json; print(json.dumps({"ok": False, "run_index": 0, "error": "load failed: boom"}))'
    e = _fake_engine(tmp_path, monkeypatch, worker_body=bad)
    results = runner.synth(e, "hello", tmp_path / "o.wav")
    assert not results[0].ok
    assert "boom" in results[0].error
