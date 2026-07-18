"""omni-tts command-line interface."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from . import __version__, envs, paths, registry, runner

console = Console()


@click.group()
@click.version_option(__version__, prog_name="omni-tts")
def main() -> None:
    """One CLI for many open TTS models — inference, cloning, benchmarking.

    Engines run in isolated per-cluster environments (created lazily by
    `omni-tts install`), so conflicting model dependencies never meet.
    """


# --------------------------------------------------------------------------- models

@main.group()
def models() -> None:
    """Discover engines and their capabilities."""


@models.command("list")
@click.option("--installed", is_flag=True, help="Only engines whose cluster env exists.")
@click.option("--clone", "clone_only", is_flag=True, help="Only engines that support voice cloning.")
@click.option("--lang", default=None, help="Only engines supporting this language code (e.g. fr).")
def models_list(installed: bool, clone_only: bool, lang: str | None) -> None:
    """List all engines."""
    engines = registry.load_engines()
    table = Table(title=f"omni-tts engines ({len(engines)})")
    for col in ("engine", "cluster", "kind", "clone", "langs", "sr", "weights license", "installed"):
        table.add_column(col)
    for e in engines.values():
        if clone_only and not e.can_clone:
            continue
        if lang and lang not in e.languages:
            continue
        is_installed = envs.engine_installed(e)
        if installed and not is_installed:
            continue
        langs = ",".join(e.languages[:4]) + ("…" if len(e.languages) > 4 else "")
        plat = "" if e.platform_ok() else " [red](unsupported here)[/red]"
        table.add_row(
            e.name + plat, e.cluster, e.kind, e.clone_ref if e.can_clone else "—",
            langs, str(e.sample_rate or "?"), e.license_weights,
            "[green]yes[/green]" if is_installed else "no",
        )
    console.print(table)


@models.command("info")
@click.argument("name")
def models_info(name: str) -> None:
    """Show everything known about one engine."""
    try:
        e = registry.get_engine(name)
    except KeyError as err:
        raise click.ClickException(str(err)) from err
    console.print(f"[bold]{e.display}[/bold] ({e.name})")
    console.print(f"  cluster:      {e.cluster}")
    console.print(f"  kind:         {e.kind}")
    console.print(f"  cloning:      {e.clone_ref if e.can_clone else 'no'}")
    console.print(f"  streaming:    {'yes' if e.streaming else 'no'}")
    console.print(f"  emotion:      {e.emotion}")
    console.print(f"  languages:    {', '.join(e.languages)}")
    console.print(f"  sample rate:  {e.sample_rate}")
    console.print(f"  license:      code={e.license_code} | weights={e.license_weights} | outputs={e.license_outputs}")
    if e.gated:
        console.print("  [yellow]gated:        Hugging Face accept-terms / access approval required[/yellow]")
    if e.platforms:
        console.print(f"  platforms:    {', '.join(e.platforms)} only")
    for variant, repo in e.models.items():
        console.print(f"  weights\\[{variant}]: {repo}")
    console.print(f"  installed:    {'yes' if envs.engine_installed(e) else 'no'} (cluster env: {paths.env_dir(e.cluster)})")
    if e.notes:
        console.print(f"\n  {e.notes}")


# --------------------------------------------------------------------------- install / doctor

@main.command()
@click.argument("names", nargs=-1, required=True)
@click.option("-v", "--verbose", is_flag=True, help="Stream uv/git output.")
def install(names: tuple[str, ...], verbose: bool) -> None:
    """Install one or more engines (creates cluster envs lazily). Use 'all' for everything."""
    engines = registry.load_engines()
    clusters = registry.load_clusters()
    targets = list(engines.values()) if names == ("all",) else []
    if not targets:
        for n in names:
            if n not in engines:
                raise click.ClickException(f"unknown engine '{n}' — see: omni-tts models list")
            targets.append(engines[n])

    failed = []
    for e in targets:
        if not e.platform_ok():
            console.print(f"[yellow]skip[/yellow] {e.name}: not supported on this platform ({', '.join(e.platforms)} only)")
            continue
        console.print(f"[bold]installing[/bold] {e.name} → cluster '{e.cluster}' …")
        t0 = time.perf_counter()
        try:
            envs.install_engine(e, clusters[e.cluster], verbose=verbose)
            console.print(f"  [green]ok[/green] ({time.perf_counter() - t0:.0f}s)")
            if e.gated:
                console.print("  [yellow]note: this engine is HF-gated — accept terms / request access and `hf auth login` before first use[/yellow]")
        except envs.InstallError as err:
            failed.append(e.name)
            console.print(f"  [red]failed[/red]: {err}")
    if failed:
        raise click.ClickException(f"failed: {', '.join(failed)}")


@main.command()
def doctor() -> None:
    """Report tool + environment health."""
    import shutil as _sh
    console.print(f"omni-tts {__version__}  |  home: {paths.home()}")
    uv = _sh.which("uv")
    console.print(f"uv:        {uv or '[red]MISSING — install from https://github.com/astral-sh/uv[/red]'}")
    git = _sh.which("git")
    console.print(f"git:       {git or '[red]MISSING[/red]'}")
    nvidia = _sh.which("nvidia-smi")
    console.print(f"cuda:      {'nvidia-smi found' if nvidia else 'no nvidia-smi (CPU/MPS only)'}")

    clusters = registry.load_clusters()
    engines = registry.load_engines()
    table = Table(title="cluster environments")
    for col in ("cluster", "python", "exists", "engines"):
        table.add_column(col)
    for name, spec in clusters.items():
        members = [e.name for e in engines.values() if e.cluster == name]
        table.add_row(
            name, spec.get("python", "?"),
            "[green]yes[/green]" if envs.cluster_exists(name) else "no",
            ", ".join(members) or "—",
        )
    console.print(table)

    missing = [e.name for e in engines.values() if not e.worker_path.exists()]
    if missing:
        console.print(f"[red]engines with missing worker scripts: {', '.join(missing)}[/red]")


# --------------------------------------------------------------------------- say / batch / compare

def _resolve_reference(e, ref: str | None, voice: str | None) -> str | None:
    """Map CLI --ref/--voice onto the worker's overloaded --reference flag.

    tts-bench semantics: for cloning engines --reference is a wav path; for
    predefined engines it is a voice/preset name.
    """
    if ref and voice:
        raise click.ClickException("--ref and --voice are mutually exclusive")
    if ref:
        if not e.can_clone:
            raise click.ClickException(f"{e.name} does not support voice cloning (kind={e.kind}); use --voice for presets")
        if e.clone_ref == "wav_txt" and not Path(ref).with_suffix(".txt").exists():
            raise click.ClickException(
                f"{e.name} needs a transcript next to the reference: {Path(ref).with_suffix('.txt')} "
                "(the literal words spoken in the wav)")
        return ref
    return voice


def _report(results: list[runner.RunResult], out: Path) -> None:
    last_ok = None
    for r in results:
        if r.ok:
            last_ok = r
            rtf = f"{r.rtf:.1f}x" if r.rtf else "?"
            ttfa = f"{r.ttfa_ms:.0f}ms" if r.ttfa_ms is not None else "?"
            console.print(f"  run {r.run_index}: ttfa {ttfa} | gen {r.gen_s:.2f}s | audio {r.audio_s:.2f}s | rtf {rtf}")
        else:
            console.print(f"  [red]run {r.run_index} failed:[/red] {r.error}")
    if last_ok:
        console.print(f"[green]wrote[/green] {out}")


@main.command()
@click.argument("text")
@click.option("-m", "--model", "model_name", required=True, help="Engine name (see: omni-tts models list).")
@click.option("-o", "--out", type=click.Path(path_type=Path), default=Path("out.wav"), show_default=True)
@click.option("--ref", default=None, help="Reference wav for voice cloning.")
@click.option("--voice", default=None, help="Preset voice name (predefined engines).")
@click.option("--variant", default=None, help="Engine variant (e.g. chatterbox: base|turbo, neutts: air|nano).")
@click.option("--language", default="en", show_default=True)
@click.option("--device", default="cpu", show_default=True, type=click.Choice(["cpu", "cuda", "mps"]))
@click.option("--runs", default=1, show_default=True, help="Repeat N times (run 1 cold, rest warm) — for timing.")
@click.option("--timeout", default=600, show_default=True)
@click.option("--play", is_flag=True, help="Play the result out loud.")
def say(text: str, model_name: str, out: Path, ref: str | None, voice: str | None,
        variant: str | None, language: str, device: str, runs: int, timeout: int, play: bool) -> None:
    """Synthesize TEXT with one engine."""
    try:
        e = registry.get_engine(model_name)
    except KeyError as err:
        raise click.ClickException(str(err)) from err
    if language not in e.languages and e.languages:
        console.print(f"[yellow]warning: {e.name} does not list language '{language}' "
                      f"(supported: {', '.join(e.languages)})[/yellow]")
    reference = _resolve_reference(e, ref, voice)
    out.parent.mkdir(parents=True, exist_ok=True)
    results = runner.synth(e, text, out, device=device, reference=reference,
                           variant=variant, language=language, runs=runs, timeout=timeout)
    _report(results, out)
    if not any(r.ok for r in results):
        sys.exit(1)
    if play:
        from .audio import play as _play
        _play(out)


@main.command()
@click.argument("manifest", type=click.Path(exists=True, path_type=Path))
@click.option("-m", "--model", "model_name", required=True)
@click.option("-o", "--outdir", type=click.Path(path_type=Path), default=Path("outputs"), show_default=True)
@click.option("--device", default="cpu", show_default=True, type=click.Choice(["cpu", "cuda", "mps"]))
@click.option("--language", default="en", show_default=True)
@click.option("--ref", default=None, help="Reference wav applied to every line.")
@click.option("--timeout", default=600, show_default=True)
def batch(manifest: Path, model_name: str, outdir: Path, device: str,
          language: str, ref: str | None, timeout: int) -> None:
    """Bulk synthesis. MANIFEST is JSONL with {"id": ..., "text": ...} per line (id optional)."""
    import json as _json
    try:
        e = registry.get_engine(model_name)
    except KeyError as err:
        raise click.ClickException(str(err)) from err
    reference = _resolve_reference(e, ref, None)
    outdir.mkdir(parents=True, exist_ok=True)

    jobs = []
    with open(manifest, encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            d = _json.loads(line)
            jobs.append((d.get("id", f"utt{i:06d}"), d["text"]))

    ok = 0
    for uid, text in jobs:
        out = outdir / f"{uid}.wav"
        results = runner.synth(e, text, out, device=device, reference=reference,
                               language=language, timeout=timeout)
        if any(r.ok for r in results):
            ok += 1
        else:
            console.print(f"[red]{uid} failed:[/red] {results[-1].error}")
    console.print(f"[green]{ok}/{len(jobs)}[/green] synthesized → {outdir}")
    if ok < len(jobs):
        sys.exit(1)


@main.command()
@click.argument("text")
@click.option("-m", "--models", "model_names", required=True,
              help="Comma-separated engine names, e.g. kokoro,piper,chatterbox.")
@click.option("-o", "--outdir", type=click.Path(path_type=Path), default=Path("outputs/compare"), show_default=True)
@click.option("--device", default="cpu", show_default=True, type=click.Choice(["cpu", "cuda", "mps"]))
@click.option("--language", default="en", show_default=True)
@click.option("--ref", default=None, help="Reference wav (cloning engines only; ignored elsewhere).")
@click.option("--play", is_flag=True, help="Play each result as it finishes.")
def compare(text: str, model_names: str, outdir: Path, device: str,
            language: str, ref: str | None, play: bool) -> None:
    """A/B one sentence across several engines."""
    engines = registry.load_engines()
    names = [n.strip() for n in model_names.split(",") if n.strip()]
    outdir.mkdir(parents=True, exist_ok=True)

    table = Table(title=f"compare: {text[:60]!r}")
    for col in ("engine", "ttfa", "gen", "rtf", "out"):
        table.add_column(col)
    for n in names:
        if n not in engines:
            table.add_row(n, "[red]unknown engine[/red]", "", "", "")
            continue
        e = engines[n]
        reference = ref if (ref and e.can_clone) else None
        out = outdir / f"{n}.wav"
        results = runner.synth(e, text, out, device=device, reference=reference, language=language)
        r = next((x for x in results if x.ok), results[-1])
        if r.ok:
            table.add_row(n, f"{r.ttfa_ms:.0f}ms" if r.ttfa_ms is not None else "?",
                          f"{r.gen_s:.2f}s", f"{r.rtf:.1f}x" if r.rtf else "?", str(out))
            if play:
                from .audio import play as _play
                _play(out)
        else:
            table.add_row(n, f"[red]{(r.error or 'failed')[:70]}[/red]", "", "", "")
    console.print(table)


# --------------------------------------------------------------------------- data

@main.group()
def data() -> None:
    """Unified dataset tooling (see TTS-CLI-DESIGN.md §4)."""


@data.command("validate")
@click.argument("dataset", type=click.Path(exists=True, path_type=Path))
@click.option("--fill-duration", is_flag=True, help="Compute and persist missing durations.")
def data_validate(dataset: Path, fill_duration: bool) -> None:
    """Validate a unified-format dataset directory."""
    from .data.manifest import validate
    rep = validate(dataset, fill_duration=fill_duration)
    for w in rep.warnings[:20]:
        console.print(f"[yellow]warn:[/yellow] {w}")
    for err in rep.errors[:50]:
        console.print(f"[red]error:[/red] {err}")
    status = "[green]VALID[/green]" if rep.ok else "[red]INVALID[/red]"
    console.print(f"{status} — {rep.rows} rows, {len(rep.speakers)} speaker(s), "
                  f"{rep.total_duration/3600:.2f}h labeled audio"
                  + (f" ({rep.missing_duration} rows missing duration)" if rep.missing_duration else ""))
    if not rep.ok:
        sys.exit(1)


@data.command("stats")
@click.argument("dataset", type=click.Path(exists=True, path_type=Path))
def data_stats(dataset: Path) -> None:
    """Speaker / language / duration breakdown."""
    from .data.manifest import validate
    rep = validate(dataset, check_audio=False)
    console.print(f"rows: {rep.rows}   total: {rep.total_duration/3600:.2f}h")
    t = Table(title="speakers")
    t.add_column("speaker"); t.add_column("utterances")
    for spk, n in rep.speakers.most_common(20):
        t.add_row(spk, str(n))
    console.print(t)
    t = Table(title="languages")
    t.add_column("language"); t.add_column("utterances")
    for lg, n in rep.languages.most_common():
        t.add_row(lg, str(n))
    console.print(t)


@data.command("convert")
@click.option("--from", "src_format", required=True, type=click.Choice(["ljspeech", "csv", "hf"]))
@click.argument("source")
@click.option("-o", "--out", "dest", type=click.Path(path_type=Path), required=True)
@click.option("--language", default="en", show_default=True)
@click.option("--speaker", default=None, help="Speaker label to stamp on every row (single-speaker sets).")
@click.option("--audio-col", default="audio", show_default=True)
@click.option("--text-col", default="text", show_default=True)
@click.option("--speaker-col", default=None)
@click.option("--split", default="train", show_default=True, help="HF split (hf source only).")
def data_convert(src_format: str, source: str, dest: Path, language: str, speaker: str | None,
                 audio_col: str, text_col: str, speaker_col: str | None, split: str) -> None:
    """Import a dataset into the unified format."""
    from .data import convert as cv
    if src_format == "ljspeech":
        n = cv.from_ljspeech(Path(source), dest, language=language, speaker=speaker)
    elif src_format == "csv":
        n = cv.from_csv(Path(source), dest, audio_col=audio_col, text_col=text_col,
                        speaker_col=speaker_col, language=language)
    else:
        n = cv.from_hf(source, dest, audio_col=audio_col, text_col=text_col,
                       speaker_col=speaker_col, split=split, language=language)
    console.print(f"[green]imported {n} rows[/green] → {dest}  (next: omni-tts data validate {dest} --fill-duration)")


# --------------------------------------------------------------------------- finetune (v1.1)

@main.command()
@click.argument("args", nargs=-1)
def finetune(args: tuple[str, ...]) -> None:
    """Fine-tune an engine on a unified-format dataset. [v1.1 — not yet implemented]"""
    raise click.ClickException(
        "fine-tuning lands in v1.1 (adapters: orpheus LoRA → piper VITS → gpt-sovits few-shot → qwen3-tts LoRA).\n"
        "The dataset format is already final — start collecting with `omni-tts data`."
    )


if __name__ == "__main__":
    main()
