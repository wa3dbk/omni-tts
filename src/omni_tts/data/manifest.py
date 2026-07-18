"""The omni-tts unified dataset format.

One directory, one JSONL manifest:

    mydataset/
    ├── metadata.jsonl        # one JSON object per utterance
    └── wavs/<id>.wav

Required fields per row: "audio" (path relative to the dataset dir), "text".
"speaker" is required only when the dataset has more than one speaker.
Optional: "id", "language", "duration", "emotion", "style_tags", "phonemes",
"split" (train/val).

This is the superset every fine-tuning adapter converts FROM (LJSpeech csv,
HF datasets, GPT-SoVITS .list, ...). See TTS-CLI-DESIGN.md §4.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = ("audio", "text")
KNOWN = {"id", "audio", "text", "speaker", "language", "duration",
         "emotion", "style_tags", "phonemes", "split"}


@dataclass
class ValidationReport:
    rows: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    speakers: Counter = field(default_factory=Counter)
    languages: Counter = field(default_factory=Counter)
    total_duration: float = 0.0
    missing_duration: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors


def manifest_path(dataset_dir: Path) -> Path:
    return dataset_dir / "metadata.jsonl"


def load_rows(dataset_dir: Path) -> list[dict]:
    mf = manifest_path(dataset_dir)
    rows = []
    with open(mf, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"metadata.jsonl line {lineno}: invalid JSON ({e})") from e
    return rows


def validate(dataset_dir: Path, check_audio: bool = True, fill_duration: bool = False) -> ValidationReport:
    rep = ValidationReport()
    mf = manifest_path(dataset_dir)
    if not mf.exists():
        rep.errors.append(f"missing manifest: {mf}")
        return rep

    try:
        rows = load_rows(dataset_dir)
    except ValueError as e:
        rep.errors.append(str(e))
        return rep

    updated = False
    for i, row in enumerate(rows, 1):
        rep.rows += 1
        for key in REQUIRED:
            if not row.get(key):
                rep.errors.append(f"row {i}: missing required field '{key}'")
        unknown = set(row) - KNOWN
        if unknown:
            rep.warnings.append(f"row {i}: unknown fields {sorted(unknown)} (kept, but not consumed)")

        audio_rel = row.get("audio")
        if audio_rel:
            wav = dataset_dir / audio_rel
            if check_audio and not wav.exists():
                rep.errors.append(f"row {i}: audio file not found: {audio_rel}")
            elif check_audio and (fill_duration or row.get("duration")):
                if not row.get("duration"):
                    try:
                        import soundfile as sf
                        row["duration"] = round(sf.info(str(wav)).duration, 3)
                        updated = True
                    except Exception as e:  # noqa: BLE001 — report, don't crash validation
                        rep.warnings.append(f"row {i}: could not read duration: {e}")

        if row.get("duration"):
            rep.total_duration += float(row["duration"])
        else:
            rep.missing_duration += 1
        rep.speakers[row.get("speaker", "<single>")] += 1
        rep.languages[row.get("language", "<unset>")] += 1

    if len(rep.speakers) > 1 and rep.speakers.get("<single>"):
        rep.errors.append("multi-speaker dataset has rows without a 'speaker' field")

    if updated and fill_duration:
        with open(mf, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return rep


def write_rows(dataset_dir: Path, rows: list[dict]) -> None:
    dataset_dir.mkdir(parents=True, exist_ok=True)
    with open(manifest_path(dataset_dir), "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
