"""Command line: `shopml run`, `shopml fetch`, `shopml report`."""

from __future__ import annotations

import json
import logging

import typer

app = typer.Typer(add_completion=False, help="Ecommerce analytics pipeline")


@app.callback()
def _log(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )


@app.command()
def fetch() -> None:
    """Download the pinned datasets (checksums verified)."""
    from shopml.data.fetch import fetch_all

    for p in fetch_all():
        typer.echo(p)


@app.command()
def run(stage: list[str] = typer.Argument(None), sample: bool = False, force: bool = False) -> None:
    """Run all stages, or the ones named (stats, abtest, forecast, churn, nlp)."""
    from shopml.pipeline import run as run_pipeline

    summary = run_pipeline(stage or None, sample=sample, force=force)
    typer.echo(json.dumps({k: list(v)[:4] for k, v in summary.items()}, indent=1))


@app.command()
def report() -> None:
    """Render artifacts/report.html from the pipeline artifacts."""
    from shopml.report import render

    typer.echo(render())
