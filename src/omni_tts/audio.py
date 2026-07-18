"""Audio playback + inspection helpers (CLI side, no torch)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def play(path: Path) -> None:
    """Play a wav out loud, best-effort per platform."""
    if sys.platform == "darwin":
        subprocess.run(["afplay", str(path)], check=False)
    elif sys.platform.startswith("linux"):
        for player in ("aplay", "paplay", "ffplay"):
            if shutil.which(player):
                extra = ["-nodisp", "-autoexit", "-loglevel", "quiet"] if player == "ffplay" else []
                subprocess.run([player, *extra, str(path)], check=False)
                return
        print("no audio player found (tried aplay/paplay/ffplay)", file=sys.stderr)
    elif sys.platform == "win32":
        import winsound
        winsound.PlaySound(str(path), winsound.SND_FILENAME)


def wav_info(path: Path) -> tuple[float, int]:
    """Return (duration_seconds, sample_rate)."""
    import soundfile as sf
    info = sf.info(str(path))
    return info.duration, info.samplerate
