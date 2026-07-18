#!/usr/bin/env bash
# 06 — Build a unified-format dataset (the input format for v1.1 fine-tuning).
#
# Self-contained: synthesizes a tiny 3-utterance "recording session" with
# piper (stand-in for your real recordings), builds a CSV, imports it into
# the unified format, validates, and prints stats.
#
# The unified format (see docs/manual.pdf and TTS-CLI-DESIGN.md §4):
#   dataset/
#   ├── metadata.jsonl   {"audio": "wavs/x.wav", "text": "...", "speaker": ...}
#   └── wavs/
set -euo pipefail
cd "$(dirname "$0")"
omni-tts install piper

RAW=out/raw-recordings
DS=out/my-dataset
rm -rf "$RAW" "$DS" && mkdir -p "$RAW"

# --- stand-in for your real per-utterance recordings + transcripts ----------
i=0
while IFS= read -r line; do
  i=$((i+1))
  omni-tts say "$line" -m piper -o "$RAW/utt$i.wav" >/dev/null
  printf '%s\n' "$line" > "$RAW/utt$i.txt"
done <<'LINES'
The unified dataset format has one JSON object per utterance.
Audio paths are relative to the dataset directory.
Speaker labels are required only for multi-speaker datasets.
LINES

# --- build a generic CSV (audio,text) — one of three import paths ----------
# (the others: --from ljspeech <dir>, --from hf <repo_id>)
{
  echo "audio,text"
  for j in 1 2 3; do
    echo "raw-recordings/utt$j.wav,\"$(cat "$RAW/utt$j.txt")\""
  done
} > out/session.csv

omni-tts data convert --from csv out/session.csv -o "$DS" --language en
omni-tts data validate "$DS" --fill-duration     # checks files, fills durations
omni-tts data stats "$DS"                        # speakers / languages / hours

echo "dataset ready at $DS — this is what 'omni-tts finetune --data' will consume in v1.1"
