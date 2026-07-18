#!/usr/bin/env python3
"""05 — omni-tts as a Python library.

The CLI is a thin layer; everything is importable. This drives the same
worker protocol programmatically — useful for eval harnesses and services.

Run: python 05-python-api.py   (after: omni-tts install piper)
"""
from pathlib import Path

from omni_tts import registry, runner

out_dir = Path(__file__).parent / "out"
out_dir.mkdir(exist_ok=True)

# 1) Introspect the registry
engines = registry.load_engines()
cloners = [e.name for e in engines.values() if e.can_clone]
print(f"{len(engines)} engines, {len(cloners)} support cloning: {', '.join(cloners)}")

# 2) Synthesize (blocking; one worker subprocess per call)
piper = registry.get_engine("piper")
results = runner.synth(piper, "Programmatic synthesis through the worker protocol.",
                       out_dir / "api.wav", runs=2)
for r in results:
    if r.ok:
        print(f"run {r.run_index}: ttfa={r.ttfa_ms:.0f}ms rtf={r.rtf:.1f}x")
    else:
        raise SystemExit(f"failed: {r.error}")

# 3) Capability-driven engine selection (how you build fallback chains)
best_fr = [e.name for e in engines.values() if "fr" in e.languages]
print(f"engines listing French: {', '.join(best_fr)}")
