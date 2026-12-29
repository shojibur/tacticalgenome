from pathlib import Path

import pytest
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


@pytest.mark.parametrize(
    "content",
    [
        b"\x89PNG\r\n\x1a\nrandom-prefix-----BEGIN " + b"PRIVATE KEY-----\x00\xff",
        b"\x00\xff" + b"AKIA" + b"A" * 16 + b"\x00",
    ],
)
def test_binary_secrets_are_detected_without_echoing_values(
    tmp_path: Path, content: bytes
) -> None:
    candidate = tmp_path / "opaque.bin"
    candidate.write_bytes(content)

    violations = inspect_files([candidate.name], root=tmp_path)

    assert violations == ["opaque.bin: potential credential material"]
    assert "AKIA" not in " ".join(violations)
    assert "PRIVATE KEY" not in " ".join(violations)


def test_utf16_encoded_secret_is_detected(tmp_path: Path) -> None:
    candidate = tmp_path / "utf16.bin"
    candidate.write_bytes(("api" + "_key = '" + "0123456789" + "abcdef'").encode("utf-16-le"))

    assert inspect_files([candidate.name], root=tmp_path) == [
        "utf16.bin: potential credential material"
    ]


@pytest.mark.parametrize(
    "payload",
    [
        b"\x28\xb5\x2f\xfd" + b"opaque",
        b"PAR1" + b"opaque" + b"PAR1",
        b"SQLite format 3\x00" + b"opaque",
        b"ARROW1" + b"opaque" + b"ARROW1",
        b"\x00" * 8 + b"DUCK" + b"opaque",
    ],
)
def test_data_container_signatures_are_rejected_with_any_extension(
    tmp_path: Path, payload: bytes
) -> None:
    candidate = tmp_path / "renamed.bin"
    candidate.write_bytes(payload)

    assert inspect_files([candidate.name], root=tmp_path) == [
        "renamed.bin: restricted analytical data container signature"
    ]


def test_binary_without_secret_or_restricted_signature_is_allowed(tmp_path: Path) -> None:
    candidate = tmp_path / "image.png"
    candidate.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(32)))

    assert inspect_files([candidate.name], root=tmp_path) == []


def test_synthetic_binary_with_data_signature_is_allowlisted(tmp_path: Path) -> None:
    candidate = tmp_path / "data" / "synthetic" / "fixture.bin"
    candidate.parent.mkdir(parents=True)
    candidate.write_bytes(b"PAR1synthetic fixturePAR1")

    assert inspect_files(["data/synthetic/fixture.bin"], root=tmp_path) == []


def test_non_data_documentation_is_allowed(tmp_path: Path) -> None:
    candidate = tmp_path / "README.md"
    candidate.write_text("No credentials are included.\n", encoding="utf-8")

    assert inspect_files(["README.md"], root=tmp_path) == []