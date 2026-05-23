#!/usr/bin/env python3
"""CLI for Aegis Discovery pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from src.pipeline import DiscoveryPipeline

app = typer.Typer(help="Aegis Discovery — normalize, correlate, risk, policy")


@app.command()
def run(
    input_path: Path = typer.Argument(
        Path("data/samples"),
        help="JSON file or directory of event files",
    ),
    output: Path = typer.Option(
        Path("data/output/pipeline_result.json"),
        "--output",
        "-o",
        help="Write full pipeline output JSON",
    ),
) -> None:
    """Run end-to-end pipeline on sample or custom events."""
    pipeline = DiscoveryPipeline()
    if input_path.is_file():
        pipeline.run_file(input_path)
    elif input_path.is_dir():
        pipeline.run_directory(input_path)
    else:
        typer.echo(f"Input not found: {input_path}", err=True)
        raise typer.Exit(1)

    result = pipeline.export_results()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    typer.echo(f"Processed {result['count']} agent(s). Output: {output}")
    for agent in result["agents"]:
        typer.echo(json.dumps(agent, indent=2))


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
) -> None:
    """Start FastAPI server."""
    import uvicorn

    uvicorn.run("src.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
