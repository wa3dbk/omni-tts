"""Cluster environment management via uv.

A cluster is a group of engines whose dependencies coexist in one venv
(see clusters.toml). Environments are created lazily by `omni-tts install`
and shared by every engine in the cluster. uv's hardlinked wheel cache
means N clusters sharing torch cost roughly one torch on disk.

Install recipes are ported from tts-bench's install.sh (MIT), which
encodes the known workarounds per model (setuptools<80 for ChatterBox,
datasets<3.0 for F5-TTS, protobuf<3.21 for IndexTTS-2, ...).
"""

from __future__ import annotations

import shutil
import subprocess

from . import paths
from .registry import Engine


class InstallError(RuntimeError):
    pass


def uv_bin() -> str:
    uv = shutil.which("uv")
    if not uv:
        raise InstallError("`uv` not found on PATH — install it from https://github.com/astral-sh/uv")
    return uv


def cluster_exists(cluster: str) -> bool:
    return paths.env_python(cluster).exists()


def _run(cmd: list[str], verbose: bool) -> None:
    r = subprocess.run(cmd, capture_output=not verbose, text=True)
    if r.returncode != 0:
        tail = ("\n" + (r.stderr or "")[-2000:]) if not verbose else ""
        raise InstallError(f"command failed ({r.returncode}): {' '.join(cmd)}{tail}")


def ensure_cluster(cluster: str, spec: dict, verbose: bool = False) -> None:
    """Create the cluster venv (idempotent) and install its base deps."""
    uv = uv_bin()
    if not cluster_exists(cluster):
        paths.envs_dir().mkdir(parents=True, exist_ok=True)
        _run([uv, "venv", str(paths.env_dir(cluster)), "--python", spec.get("python", "3.11")], verbose)
    base = spec.get("pip", [])
    if base:
        _run([uv, "pip", "install", "--python", str(paths.env_python(cluster)), *base], verbose)


def install_engine(engine: Engine, cluster_spec: dict, verbose: bool = False) -> None:
    """Install one engine into its cluster env (creating the env if needed)."""
    if not engine.platform_ok():
        raise InstallError(
            f"{engine.name} is not supported on this platform (needs: {', '.join(engine.platforms)})"
        )
    uv = uv_bin()
    ensure_cluster(engine.cluster, cluster_spec, verbose)
    py = str(paths.env_python(engine.cluster))

    if engine.git:
        src = paths.src_dir(engine.name)
        if not src.exists():
            src.parent.mkdir(parents=True, exist_ok=True)
            _run(["git", "clone", "--depth", "1", engine.git, str(src)], verbose)
        _run([uv, "pip", "install", "--python", py, "-e", str(src)], verbose)
        if engine.git_requirements:
            req = src / "requirements.txt"
            if req.exists():
                _run([uv, "pip", "install", "--python", py, "-r", str(req)], verbose)

    if engine.pip:
        _run([uv, "pip", "install", "--python", py, *engine.pip], verbose)
    # Ordered pin fixups AFTER the main install so they win the resolution.
    if engine.pip_post:
        _run([uv, "pip", "install", "--python", py, *engine.pip_post], verbose)


def engine_installed(engine: Engine) -> bool:
    """Cheap heuristic: the cluster env exists. `omni-tts doctor` does the real probe."""
    return cluster_exists(engine.cluster)
