"""Unified dataset format: validate + LJSpeech import round-trip."""

import json
import math
import wave

from omni_tts.data import convert, manifest


def _write_silence_wav(path, seconds=0.25, sr=16000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"\x00\x00" * int(sr * seconds))


def test_validate_good_dataset(tmp_path):
    _write_silence_wav(tmp_path / "wavs" / "a.wav")
    manifest.write_rows(tmp_path, [
        {"id": "a", "audio": "wavs/a.wav", "text": "hello world", "language": "en"},
    ])
    rep = manifest.validate(tmp_path, fill_duration=True)
    assert rep.ok, rep.errors
    assert rep.rows == 1
    # duration was filled and persisted
    rows = manifest.load_rows(tmp_path)
    assert math.isclose(rows[0]["duration"], 0.25, abs_tol=0.01)


def test_validate_catches_errors(tmp_path):
    manifest.write_rows(tmp_path, [
        {"audio": "wavs/missing.wav", "text": ""},          # empty text + missing file
        {"audio": "wavs/also-missing.wav", "text": "ok", "speaker": "s1"},  # mixed speaker presence
    ])
    rep = manifest.validate(tmp_path)
    assert not rep.ok
    assert any("missing required field 'text'" in e for e in rep.errors)
    assert any("not found" in e for e in rep.errors)
    assert any("without a 'speaker'" in e for e in rep.errors)


def test_ljspeech_import(tmp_path):
    src = tmp_path / "lj"
    _write_silence_wav(src / "wavs" / "LJ001-0001.wav")
    (src / "metadata.csv").write_text(
        "LJ001-0001|Printing, in the only sense.|Printing, in the only sense.\n", encoding="utf-8")
    dest = tmp_path / "unified"
    n = convert.from_ljspeech(src, dest, speaker="lj")
    assert n == 1
    rep = manifest.validate(dest)
    assert rep.ok, rep.errors
    row = json.loads((dest / "metadata.jsonl").read_text().strip())
    assert row["speaker"] == "lj"
    assert row["text"].startswith("Printing")
