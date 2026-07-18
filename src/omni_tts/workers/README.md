# Workers

Worker scripts are standalone (they never import `omni-tts`) and run inside
their engine's cluster environment. They speak the tts-bench runner protocol
— see `omni_tts/runner.py` for the spec.

These files are vendored from [tts-bench](https://github.com/5uck1ess/tts-bench)
(`runners/*.py` + `_meminfo.py`), MIT license, and kept diffable against
upstream (same filenames, minimal local edits). When porting a new engine,
copy the closest existing worker and keep the protocol intact.
