# omni-tts

One CLI for many open TTS models — unified **inference**, **voice cloning**, and
**benchmarking** across 21 engines, without dependency hell. Fine-tuning on a
unified dataset format lands in v1.1.

- **Manual** (complete documentation with examples): [`docs/manual.pdf`](docs/manual.pdf)
  — rebuild with `cd docs && tectonic manual.tex`
- **Runnable examples & tutorials** (inference, cloning, batch, Python API,
  dataset prep, fine-tuning): [`examples/`](examples/)

## How it works

- **The CLI never imports a TTS library.** Every engine runs as a worker
  subprocess speaking a JSON-lines protocol (tts-bench's runner protocol,
  unchanged — so tts-bench's bench/compare/speak tools can drive these
  workers too).
- **Engines are declarative TOML** (`src/omni_tts/engines/*.toml`):
  capabilities, languages, license triple (code/weights/outputs — recorded as
  metadata, never gating), and install spec.
- **Dependencies live in per-cluster uv environments** under `~/.omni-tts/envs/`,
  created lazily. Conflicting stacks (transformers 4 vs 5, torch pins, Python
  3.11 vs 3.12) never meet. uv's hardlinked cache keeps disk cost low.
- Model weights download to the standard Hugging Face cache, not into this tool.

## Quick start

```bash
# needs: python >= 3.11, uv, git
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
source .venv/bin/activate

omni-tts models list                 # all 21 engines, capabilities, licenses
omni-tts install piper kokoro        # builds the 'lite' + 'core' cluster envs
omni-tts say "Hello from omni_tts." -m piper -o hello.wav --play

# zero-shot cloning (wav-only reference)
omni-tts install chatterbox
omni-tts say "Cloned voice test." -m chatterbox --ref myvoice.wav

# A/B across engines
omni-tts compare "One sentence, many voices." -m piper,kokoro,chatterbox --play

# datasets (the v1.1 fine-tuning input format — final now)
omni-tts data convert --from ljspeech /path/to/LJSpeech-1.1 -o ds/
omni-tts data validate ds/ --fill-duration
omni-tts data stats ds/
```

## Engines (v1)

| Cluster | Engines |
|---|---|
| lite (CPU-first) | piper, kittentts, supertonic, pocket |
| core | kokoro, chatterbox, indextts2, dia, maya1, sesame, voxcpm, styletts2, f5tts |
| ggml | neutts |
| py312 | outetts |
| qwen | qwen3tts |
| moss | moss_nano |
| vllm (Linux) | orpheus |
| legacy | xtts |
| own env | omnivoice, zipvoice |

`omni-tts models info <name>` shows cloning type (wav vs wav+transcript),
emotion controls, sample rate, license, gating, and platform limits.
The full catalog with per-engine notes is in the manual (§5), generated from
the live registry by `docs/gen_engine_table.py`.

## Examples

Start with [`examples/README.md`](examples/README.md) — seven self-contained
walkthroughs, CPU-friendly by default and verified end-to-end:
quickstart (`01`), voice cloning (`02`), engine A/B (`03`), batch synthesis
(`04`), the Python API (`05`), unified-dataset preparation (`06`), and the
fine-tuning tutorial (`07`, v1.1 preview — its data-prep steps run today).

## Notes

- Workers under `src/omni_tts/workers/` are vendored from
  [tts-bench](https://github.com/5uck1ess/tts-bench) (MIT) — see
  `workers/README.md`. Install recipes encode tts-bench's known workarounds
  (`setuptools<80` for ChatterBox, `datasets<3.0` for F5-TTS, …).
- Gated engines (sesame, pocket cloning) need HF access approval +
  `hf auth login` before first use.
- OmniVoice runs the torch path today; it moves to a sherpa-onnx backend when
  k2-fsa ships the ONNX export. ZipVoice: prefer `--device cpu` (its k2-less
  CUDA fallback is memory-hungry).
- `omni-tts finetune` is a stub until v1.1 (adapter order: orpheus LoRA →
  piper VITS → gpt-sovits few-shot → qwen3-tts LoRA).

## Development

```bash
pytest                    # registry integrity, dataset format, worker protocol
omni-tts doctor           # env health
python docs/gen_engine_table.py && (cd docs && tectonic manual.tex)  # refresh docs
```

Adding an engine: write `engines/<name>.toml`, drop a protocol-compatible
worker in `workers/` (copy the closest tts-bench runner), run `pytest`.
