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
    data_root = root / "synthetic-grid-demo"
    artifact = root / "genome.json"
    profile_marker = root / ".demo-profile"

    if not data_root.exists():
        create_synthetic_grid(data_root, profile="demo")
    elif not (data_root / "SYNTHETIC").is_file():
        raise ValueError("demo data directory exists but is not marked synthetic")
    elif "profile=demo" not in (data_root / "SYNTHETIC").read_text(encoding="utf-8"):
        raise ValueError("demo data directory does not contain the demo synthetic profile")

    rebuild = (
        not profile_marker.is_file() or profile_marker.read_text(encoding="utf-8") != "demo-v2\n"
    )
    if artifact.is_file():
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        if payload.get("source") != "synthetic":
            raise ValueError("existing demo artifact is not marked synthetic")
    if not artifact.is_file() or rebuild:
        build_genome(data_root, output_path=artifact, null_runs=20)
        profile_marker.write_text("demo-v2\n", encoding="utf-8")
        profile_marker.chmod(0o600)
    artifact.chmod(0o600)
    return artifact


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local synthetic TacticalGenome demo.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Create and validate the synthetic artifact without starting the API.",
    )
    args = parser.parse_args(argv)
    artifact = prepare_demo()
    if args.prepare_only:
        print("Synthetic-only demo artifact prepared.")
        return 0

    web_dist = repository_root() / "apps" / "web" / "dist"
    if not web_dist.is_dir():
        raise RuntimeError("built web app not found; run npm run demo from the repository root")
    os.environ["TG_GENOME_PATH"] = str(artifact)
    os.environ["TG_WEB_DIST"] = str(web_dist)

    import uvicorn

    print(f"Synthetic-only demo listening on {args.host}:{args.port}")
    print("The generated fictional data and artifact are stored outside the repository.")
    uvicorn.run(
        "app.main:app",
        app_dir=str(repository_root() / "apps" / "api"),
        host=args.host,
        port=args.port,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
