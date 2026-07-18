"""Importers INTO the unified format.

v1 ships LJSpeech and generic-CSV importers (stdlib + soundfile only).
The HF-datasets importer needs the optional `datasets` dep: pip install omni-tts[hf].
Exporters to each trainer's native format land with the fine-tuning adapters (v1.1).
"""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

from .manifest import write_rows


def from_ljspeech(src: Path, dest: Path, language: str = "en", speaker: str | None = None) -> int:
    """LJSpeech layout: <src>/metadata.csv (id|text|normalized_text) + <src>/wavs/<id>.wav.

    Copies wavs into <dest>/wavs and writes metadata.jsonl. Returns row count.
    """
    meta = src / "metadata.csv"
    if not meta.exists():
        raise FileNotFoundError(f"not an LJSpeech dataset (no metadata.csv): {src}")
    wavs_out = dest / "wavs"
    wavs_out.mkdir(parents=True, exist_ok=True)

    rows = []
    with open(meta, encoding="utf-8") as f:
        for parts in csv.reader(f, delimiter="|", quoting=csv.QUOTE_NONE):
            if not parts:
                continue
            uid = parts[0].strip()
            # prefer normalized text (3rd col) when present, else raw (2nd)
            text = (parts[2] if len(parts) > 2 and parts[2].strip() else parts[1]).strip()
            wav_src = src / "wavs" / f"{uid}.wav"
            if not wav_src.exists():
                continue
            shutil.copy2(wav_src, wavs_out / f"{uid}.wav")
            row = {"id": uid, "audio": f"wavs/{uid}.wav", "text": text, "language": language}
            if speaker:
                row["speaker"] = speaker
            rows.append(row)

    write_rows(dest, rows)
    return len(rows)


def from_csv(src_csv: Path, dest: Path, *, audio_col: str = "audio", text_col: str = "text",
             speaker_col: str | None = None, language: str = "en") -> int:
    """Generic CSV with a header row. Audio paths are resolved relative to the CSV's directory
    and copied into <dest>/wavs. Returns row count."""
    base = src_csv.parent
    wavs_out = dest / "wavs"
    wavs_out.mkdir(parents=True, exist_ok=True)

    rows = []
    with open(src_csv, encoding="utf-8", newline="") as f:
        for i, rec in enumerate(csv.DictReader(f)):
            audio_rel = rec.get(audio_col, "").strip()
            text = rec.get(text_col, "").strip()
            if not audio_rel or not text:
                continue
            wav_src = (base / audio_rel).resolve()
            if not wav_src.exists():
                continue
            uid = f"utt{i:06d}"
            shutil.copy2(wav_src, wavs_out / f"{uid}{wav_src.suffix}")
            row = {"id": uid, "audio": f"wavs/{uid}{wav_src.suffix}", "text": text, "language": language}
            if speaker_col and rec.get(speaker_col):
                row["speaker"] = rec[speaker_col].strip()
            rows.append(row)

    write_rows(dest, rows)
    return len(rows)


def from_hf(repo_id: str, dest: Path, *, audio_col: str = "audio", text_col: str = "text",
            speaker_col: str | None = None, split: str = "train", language: str = "en") -> int:
    """Import a Hugging Face dataset with an Audio column. Needs `pip install omni-tts[hf]`."""
    try:
        import datasets  # type: ignore
        import soundfile as sf
    except ImportError as e:
        raise ImportError("the HF importer needs the optional dependency: pip install omni-tts[hf]") from e

    ds = datasets.load_dataset(repo_id, split=split)
    wavs_out = dest / "wavs"
    wavs_out.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, rec in enumerate(ds):
        audio = rec.get(audio_col)
        text = (rec.get(text_col) or "").strip()
        if audio is None or not text:
            continue
        uid = f"utt{i:06d}"
        sf.write(str(wavs_out / f"{uid}.wav"), audio["array"], audio["sampling_rate"])
        row = {"id": uid, "audio": f"wavs/{uid}.wav", "text": text, "language": language}
        if speaker_col and rec.get(speaker_col) is not None:
            row["speaker"] = str(rec[speaker_col])
        rows.append(row)

    write_rows(dest, rows)
    return len(rows)
