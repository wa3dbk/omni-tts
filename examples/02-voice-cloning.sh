#!/usr/bin/env bash
# 02 — Zero-shot voice cloning.
#
# Engines differ in what a "reference" is:
#   wav only      : chatterbox, indextts2, styletts2, voxcpm, ...
#   wav + .txt    : f5tts, qwen3tts, neutts, omnivoice, sesame
#                   (a transcript file with the SAME basename, containing the
#                    literal words spoken in the wav — omni-tts checks this)
# `omni-tts models list --clone` shows the column.
#
# Provide your own reference: 5-15s of clean speech, one speaker, no music.
set -euo pipefail
cd "$(dirname "$0")"
REF="${1:?usage: 02-voice-cloning.sh /path/to/reference.wav}"

omni-tts install chatterbox               # wav-only cloning, MIT, CPU-viable (slow but works)

omni-tts say "This sentence should sound like the reference speaker." \
  -m chatterbox --ref "$REF" -o out/clone-chatterbox.wav

# ChatterBox Turbo variant: faster AR model, [laugh]-style tags:
omni-tts say "That is honestly hilarious. [laugh] Anyway, back to work." \
  -m chatterbox --variant turbo --ref "$REF" -o out/clone-turbo.wav

# On a GPU box, the quality pick is IndexTTS-2 (also wav-only):
#   omni-tts install indextts2
#   omni-tts say "Same reference, higher fidelity." \
#     -m indextts2 --ref "$REF" --device cuda -o out/clone-indextts2.wav
