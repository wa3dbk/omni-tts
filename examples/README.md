# Examples

Runnable, self-contained walkthroughs. Each script assumes `omni-tts` is on
your PATH (see the top-level README quick start) and states which engines it
installs. Full narrative documentation: [`../docs/manual.pdf`](../docs/manual.pdf).

| # | Example | What it shows |
|---|---|---|
| 01 | [`01-quickstart.sh`](01-quickstart.sh) | Install an engine, synthesize, inspect timing |
| 02 | [`02-voice-cloning.sh`](02-voice-cloning.sh) | Zero-shot cloning: wav-only vs wav+transcript engines |
| 03 | [`03-compare-engines.sh`](03-compare-engines.sh) | A/B the same sentence across engines |
| 04 | [`04-batch-synthesis.sh`](04-batch-synthesis.sh) | Bulk synthesis from a JSONL manifest |
| 05 | [`05-python-api.py`](05-python-api.py) | Using omni-tts as a Python library |
| 06 | [`06-dataset-preparation.sh`](06-dataset-preparation.sh) | Build + validate a unified-format dataset (the fine-tuning input) |
| 07 | [`07-finetuning-orpheus.md`](07-finetuning-orpheus.md) | Fine-tuning tutorial (v1.1 preview — data prep runnable today) |

Inference examples default to CPU-friendly engines (piper, kittentts,
chatterbox) so they run on a laptop. Swap in `indextts2` / `qwen3tts` on a
GPU box — the commands are identical.
