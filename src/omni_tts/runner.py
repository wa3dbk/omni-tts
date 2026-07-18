"""Worker orchestration.

Workers are standalone scripts under workers/ (vendored from tts-bench's
MIT-licensed runners) executed with the cluster env's Python. The protocol
is tts-bench's runner protocol, unchanged:

  single-shot:  python <worker> --text T --out F.wav --runs N
                [--device cpu|cuda|mps] [--reference X] [--variant V]
                [--language xx]
                -> one JSON line per run on stdout:
                   {"ok": true, "run_index": i, "ttfa_ms": ..., "gen_s": ...,
                    "audio_s": ..., "peak_mem_mb": ..., "peak_vram_mb": ...}

  REPL:         python <worker> --stdin
                -> {"ready": true} after load, then one job per stdin line:
                   {"text": "...", "out": "path.wav"} -> one JSON line per job.

Because this is exactly the tts-bench protocol, tts-bench's bench.py /
compare.py / speak.py can drive these workers with a one-line MODELS entry.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .registry import Engine


@dataclass
class RunResult:
    ok: bool
    run_index: int = 0
    ttfa_ms: float | None = None
    gen_s: float | None = None
    audio_s: float | None = None
    peak_mem_mb: float | None = None
    peak_vram_mb: float | None = None
    error: str | None = None

    @property
    def rtf(self) -> float | None:
        """Real-time factor: audio seconds per wall-clock second (higher = faster)."""
        if self.audio_s and self.gen_s:
            return self.audio_s / self.gen_s
        return None


def _parse_lines(stdout: str) -> list[RunResult]:
    results = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "ok" not in d:
            continue
        results.append(RunResult(
            ok=d.get("ok", False),
            run_index=d.get("run_index", 0),
            ttfa_ms=d.get("ttfa_ms"),
            gen_s=d.get("gen_s"),
            audio_s=d.get("audio_s"),
            peak_mem_mb=d.get("peak_mem_mb"),
            peak_vram_mb=d.get("peak_vram_mb"),
            error=d.get("error"),
        ))
    return results


def synth(
    engine: Engine,
    text: str,
    out: Path,
    *,
    device: str = "cpu",
    reference: str | None = None,
    variant: str | None = None,
    language: str = "en",
    runs: int = 1,
    timeout: int = 600,
) -> list[RunResult]:
    """Run one synthesis job through the engine's worker. Blocking."""
    py = paths.env_python(engine.cluster)
    if not py.exists():
        return [RunResult(ok=False, error=(
            f"cluster env '{engine.cluster}' not installed — run: omni-tts install {engine.name}"
        ))]
    worker = engine.worker_path
    if not worker.exists():
        return [RunResult(ok=False, error=f"worker script missing: {worker}")]

    # Workers run with cwd=WORKERS_DIR (so their sibling imports resolve), so
    # caller-relative paths must be absolutized. `reference` is only a path
    # for cloning engines — for predefined engines it is a voice NAME.
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if reference and Path(reference).exists():
        reference = str(Path(reference).resolve())

    cmd = [str(py), str(worker),
           "--text", text, "--out", str(out),
           "--device", device, "--language", language,
           "--runs", str(runs)]
    if reference:
        cmd += ["--reference", reference]
    if variant:
        cmd += ["--variant", variant]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              cwd=str(paths.WORKERS_DIR), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return [RunResult(ok=False, error=f"worker timed out after {timeout}s")]

    results = _parse_lines(proc.stdout)
    if not results:
        tail = (proc.stderr or proc.stdout or "")[-2000:]
        return [RunResult(ok=False, error=f"worker produced no protocol output (exit {proc.returncode}):\n{tail}")]
    return results
