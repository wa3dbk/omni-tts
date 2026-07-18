"""Engine registry.

Engines are declarative TOML files under engines/. The CLI never imports a
TTS library; everything it knows about a model comes from these files, and
everything it does with a model goes through a worker subprocess in the
engine's cluster environment (see runner.py).
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import paths


@dataclass
class Engine:
    name: str
    display: str
    cluster: str
    kind: str                      # predefined | cloning | both
    worker: str
    languages: list[str] = field(default_factory=list)
    sample_rate: int = 0
    default_voice: str | None = None
    notes: str = ""
    # capabilities
    clone_ref: str = "none"        # none | wav | wav_txt | voice_name
    streaming: bool = False
    tags: bool = False
    emotion: str = "none"          # none | tags | desc | knob | vector | ref
    # license triple
    license_code: str = "?"
    license_weights: str = "?"
    license_outputs: str = "?"
    # install spec
    pip: list[str] = field(default_factory=list)
    pip_post: list[str] = field(default_factory=list)   # ordered pin fixups, installed after `pip`
    git: str | None = None                              # source clone, installed editable
    git_requirements: bool = False                      # also `pip install -r <src>/requirements.txt`
    platforms: list[str] = field(default_factory=list)  # empty = all; else e.g. ["linux"]
    gated: bool = False                                 # HF accept-terms / token needed
    # model repos
    models: dict[str, str] = field(default_factory=dict)

    @property
    def can_clone(self) -> bool:
        return self.clone_ref in ("wav", "wav_txt")

    def platform_ok(self) -> bool:
        if not self.platforms:
            return True
        current = {"darwin": "mac", "linux": "linux", "win32": "windows"}.get(sys.platform, sys.platform)
        return current in self.platforms

    @property
    def worker_path(self) -> Path:
        return paths.WORKERS_DIR / self.worker


def _load_one(path: Path) -> Engine:
    with open(path, "rb") as f:
        d = tomllib.load(f)
    caps = d.get("capabilities", {})
    lic = d.get("license", {})
    inst = d.get("install", {})
    return Engine(
        name=d["name"],
        display=d.get("display", d["name"]),
        cluster=d["cluster"],
        kind=d.get("kind", "predefined"),
        worker=d["worker"],
        languages=d.get("languages", []),
        sample_rate=d.get("sample_rate", 0),
        default_voice=d.get("default_voice"),
        notes=d.get("notes", ""),
        clone_ref=caps.get("clone_ref", "none"),
        streaming=caps.get("streaming", False),
        tags=caps.get("tags", False),
        emotion=caps.get("emotion", "none"),
        license_code=lic.get("code", "?"),
        license_weights=lic.get("weights", "?"),
        license_outputs=lic.get("outputs", "?"),
        pip=inst.get("pip", []),
        pip_post=inst.get("pip_post", []),
        git=inst.get("git"),
        git_requirements=inst.get("git_requirements", False),
        platforms=inst.get("platforms", []),
        gated=inst.get("gated", False),
        models=d.get("models", {}),
    )


def load_engines() -> dict[str, Engine]:
    engines = {}
    for f in sorted(paths.ENGINES_DIR.glob("*.toml")):
        e = _load_one(f)
        engines[e.name] = e
    return engines


def load_clusters() -> dict[str, dict]:
    with open(paths.CLUSTERS_FILE, "rb") as f:
        return tomllib.load(f)


def get_engine(name: str) -> Engine:
    engines = load_engines()
    if name not in engines:
        known = ", ".join(sorted(engines))
        raise KeyError(f"unknown engine '{name}' — known engines: {known}")
    return engines[name]
