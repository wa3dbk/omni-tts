#!/usr/bin/env bash
# 01 — Quickstart: install one engine and synthesize.
#
# Piper is the fastest CPU engine (real-time on anything); its ~25MB voice
# model auto-downloads on first use.
set -euo pipefail
cd "$(dirname "$0")"

omni-tts models list                       # what exists, what is installed
omni-tts install piper                     # creates the 'lite' cluster env (once)

# --runs 2 shows cold (run 0: model load + first synth) vs warm timing.
omni-tts say "Hello! This is the omni T T S quickstart." \
  -m piper -o out/quickstart.wav --runs 2

omni-tts models info piper                 # capabilities, license, voices
# French, with an explicit preset voice:
omni-tts say "Bonjour, ceci est un exemple en français." \
  -m piper --voice fr_FR-siwis-medium --language fr -o out/quickstart-fr.wav
