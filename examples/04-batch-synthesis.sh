#!/usr/bin/env bash
# 04 — Bulk synthesis from a JSONL manifest ({"id": ..., "text": ...} per line).
# Useful for generating eval sets, narration segments, or ASR training data.
set -euo pipefail
cd "$(dirname "$0")"

omni-tts install piper
omni-tts batch data/batch-manifest.jsonl -m piper -o out/batch
ls out/batch/
