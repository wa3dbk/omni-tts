# 07 — Fine-tuning tutorial: custom voice with Orpheus (v1.1 preview)

> **Status:** `omni-tts finetune` ships in **v1.1**. This tutorial shows the
> complete intended workflow so you can prepare data **today** (steps 1–2 are
> fully runnable now) and understand what lands in v1.1 (steps 3–5). The
> adapter order for v1.1: **orpheus LoRA → piper VITS → gpt-sovits few-shot →
> qwen3-tts LoRA**. Orpheus is first because it is the best-documented open
> fine-tune (Llama-3B backbone, official + Unsloth LoRA recipes) — note it is
> Linux + CUDA only.

## 1. Collect data (runnable today)

You need clean, single-speaker recordings with exact transcripts. Rough
guidance from the Orpheus/Unsloth community: **~50 utterances** already shifts
the voice; **300–1000** (≈0.5–2h) gives a stable custom voice.

```bash
# import whatever you have into the unified format:
omni-tts data convert --from ljspeech /path/to/recordings -o ds/myvoice   # LJSpeech layout
omni-tts data convert --from csv session.csv -o ds/myvoice               # audio,text CSV
omni-tts data convert --from hf your-org/your-dataset -o ds/myvoice      # HF dataset
```

Tips that matter more than quantity: consistent mic + room across takes,
transcripts verbatim (including "um" if spoken), no clipping, 5–15s
utterances. If you have untranscribed audio, transcribe it with your ASR
stack first — transcript quality caps voice quality.

## 2. Validate (runnable today)

```bash
omni-tts data validate ds/myvoice --fill-duration
omni-tts data stats ds/myvoice        # aim: one speaker, >= 0.5h
```

## 3. Train (v1.1)

```bash
omni-tts finetune -m orpheus --data ds/myvoice --preset lora -o runs/myvoice
```

What the adapter will do under the hood: convert `metadata.jsonl` to an HF
dataset with an Audio column, tokenize audio through Orpheus's SNAC codec,
and run Unsloth LoRA (r=16–64) on the Llama-3B backbone — a single 24GB GPU
is enough. `--preset full` will exist for 48–80GB cards.

## 4. Package + use (v1.1)

```bash
omni-tts finetune package runs/myvoice     # registers engine variant orpheus@myvoice
omni-tts say "Hello in my custom voice." -m orpheus --variant myvoice
```

## 5. Evaluate (v1.1; manual today)

Compare against the base model + your reference recordings — the metrics are
the ASR/SpkID toolkit: WER (transcribe output, compare to input text), SIM
(speaker-verification similarity vs the reference speaker), and blind A/B by
ear. Until `omni-tts eval` exists, `omni-tts batch` + your ASR stack does it.

## Zero-training alternatives (today)

- **Zero-shot cloning** needs no training at all: `omni-tts say --ref voice.wav
  -m indextts2` (see example 02). Fine-tune only when zero-shot fidelity or
  consistency is not enough.
- **Voice design**: `maya1` builds a voice from a text description — no
  reference audio, no consent chain.
