"""Run the browser demo with an explicitly fictional local dataset."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from pathlib import Path

from scripts.genome_build import build_genome
from scripts.genome_synthetic import create_synthetic_grid
from scripts.s01_grid_replay import ensure_data_root_is_external, repository_root


def prepare_demo(output_root: str | Path | None = None) -> Path:
    root = Path(output_root or repository_root().parent / "tacticalgenome-local" / "demo")
    root = root.expanduser().resolve()
    ensure_data_root_is_external(root, repository_root())
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    data_root = root / "synthetic-grid"
    artifact = root / "genome.json"

    if not data_root.exists():
        create_synthetic_grid(data_root)
    elif not (data_root / "SYNTHETIC").is_file():
        raise ValueError("demo data directory exists but is not marked synthetic")

    if artifact.is_file():
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        if payload.get("source") != "synthetic":
            raise ValueError("existing demo artifact is not marked synthetic")
    else:
        build_genome(data_root, output_path=artifact, null_runs=20)
    artifact.chmod(0o600)
    return artifact


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local synthetic TacticalGenome demo.")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    artifact = prepare_demo()
    web_dist = repository_root() / "apps" / "web" / "dist"
    if not web_dist.is_dir():
        raise RuntimeError("built web app not found; run npm run demo from the repository root")
    os.environ["TG_GENOME_PATH"] = str(artifact)
    os.environ["TG_WEB_DIST"] = str(web_dist)

    import uvicorn

    print(f"Synthetic-only demo ready at http://127.0.0.1:{args.port}")
    print("The generated fictional data and artifact are stored outside the repository.")
    uvicorn.run(
        "app.main:app",
        app_dir=str(repository_root() / "apps" / "api"),
        host="127.0.0.1",
        port=args.port,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
