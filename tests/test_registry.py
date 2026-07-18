"""Registry integrity: every engine TOML parses, references a real cluster and worker."""

from omni_tts import registry

VALID_KINDS = {"predefined", "cloning", "both"}
VALID_CLONE_REFS = {"none", "wav", "wav_txt", "voice_name"}


def test_engines_load():
    engines = registry.load_engines()
    assert len(engines) >= 19


def test_engine_fields():
    clusters = registry.load_clusters()
    for e in registry.load_engines().values():
        assert e.kind in VALID_KINDS, e.name
        assert e.clone_ref in VALID_CLONE_REFS, e.name
        assert e.cluster in clusters, f"{e.name}: unknown cluster {e.cluster}"
        assert e.languages, f"{e.name}: no languages"
        assert e.sample_rate > 0, f"{e.name}: no sample rate"
        assert e.license_weights != "?", f"{e.name}: missing weights license"
        # install spec must give SOME way to install (pip, or a git clone)
        assert e.pip or e.git, f"{e.name}: empty install spec"


def test_worker_scripts_exist():
    for e in registry.load_engines().values():
        assert e.worker_path.exists(), f"{e.name}: missing worker {e.worker}"


def test_cloning_flags_consistent():
    for e in registry.load_engines().values():
        if e.kind == "cloning":
            assert e.can_clone, f"{e.name}: kind=cloning but clone_ref={e.clone_ref}"
        if e.kind == "predefined":
            assert not e.can_clone, f"{e.name}: kind=predefined but clone_ref={e.clone_ref}"
