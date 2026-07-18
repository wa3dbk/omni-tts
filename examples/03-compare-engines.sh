#!/usr/bin/env bash
# 03 — A/B the same sentence across engines, one table, one wav per engine.
# Add --play to hear each as it finishes. Add --ref voice.wav to compare clones.
set -euo pipefail
cd "$(dirname "$0")"

omni-tts install piper kittentts
omni-tts compare "The quick brown fox jumps over the lazy dog." \
  -m piper,kittentts -o out/compare
# GPU version:
#   omni-tts install kokoro chatterbox indextts2
#   omni-tts compare "..." -m kokoro,chatterbox,indextts2 --device cuda --ref voice.wav
