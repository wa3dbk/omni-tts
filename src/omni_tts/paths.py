"""Filesystem layout.

Everything mutable lives under OMNI_TTS_HOME (default ~/.omni-tts):

    ~/.omni-tts/
    ├── envs/<cluster>/     # one uv venv per dependency cluster, created lazily
    └── src/<engine>/       # git clones for source-install engines

Model weights are NOT stored here — every engine downloads to the standard
Hugging Face cache (~/.cache/huggingface), same convention as tts-bench.
"""

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
ENGINES_DIR = PACKAGE_DIR / "engines"
WORKERS_DIR = PACKAGE_DIR / "workers"
CLUSTERS_FILE = PACKAGE_DIR / "clusters.toml"


def home() -> Path:
    return Path(os.environ.get("OMNI_TTS_HOME", Path.home() / ".omni-tts"))


def envs_dir() -> Path:
    return home() / "envs"


def env_dir(cluster: str) -> Path:
    return envs_dir() / cluster


def env_python(cluster: str) -> Path:
    d = env_dir(cluster)
    win = d / "Scripts" / "python.exe"
    return win if win.exists() else d / "bin" / "python"


def src_dir(engine: str) -> Path:
    return home() / "src" / engine
