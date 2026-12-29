from pathlib import Path

from scripts.check_repository_safety import inspect_files, path_violations


def test_restricted_raw_and_processed_paths_are_rejected() -> None:
    assert path_violations("data/raw/matches.parquet")
    assert path_violations("data/processed/events.csv")


def test_grid_starter_repository_path_is_rejected() -> None:
    assert path_violations("stl-hackathon-2026-grid-starter/val/series.csv")
    assert path_violations("vendor/stl-hackathon-2026-grid-starter/meta/teams.csv")


def test_sqlite_and_duckdb_files_are_rejected() -> None:
    assert path_violations("exports/matches.sqlite")
    assert path_violations("exports/analysis.duckdb")


def test_synthetic_dataset_path_is_an_explicit_allowlist() -> None:
    assert path_violations("data/synthetic/example.csv") == []


def test_local_environment_files_are_rejected_but_examples_are_allowed() -> None:
    assert path_violations(".env.local")
    assert path_violations(".env.example") == []
    assert path_violations(".env.test.example") == []


def test_secret_patterns_are_reported_without_echoing_secret_values(tmp_path: Path) -> None:
    candidate = tmp_path / "settings.py"
    candidate.write_text(
        "api" + "_key = \"" + "not-a-real-" + "but-long-value-1234" + "\"\n",
        encoding="utf-8",
    )

    violations = inspect_files(["settings.py"], root=tmp_path)

    assert violations == ["settings.py: potential credential material"]
    assert "not-a-real" not in " ".join(violations)


def test_non_data_documentation_is_allowed(tmp_path: Path) -> None:
    candidate = tmp_path / "README.md"
    candidate.write_text("No credentials are included.\n", encoding="utf-8")

    assert inspect_files(["README.md"], root=tmp_path) == []