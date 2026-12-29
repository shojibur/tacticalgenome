"""Reject tracked restricted datasets and likely credential material."""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESTRICTED_DATA_DIRS = {("data", "raw"), ("data", "processed")}
RESTRICTED_DATA_DIR_NAMES = {"stl-hackathon-2026-grid-starter"}
DATA_EXTENSIONS = {
    ".arrow",
    ".csv",
    ".duckdb",
    ".feather",
    ".jsonl",
    ".ndjson",
    ".parquet",
    ".sqlite",
    ".zst",
}
SECRET_FILE_SUFFIXES = {".key", ".p12", ".pem", ".pfx"}
MAX_SCAN_BYTES = 5 * 1024 * 1024
DATA_SIGNATURES = (
    (0, b"\x28\xb5\x2f\xfd"),
    (0, b"PAR1"),
    (0, b"SQLite format 3\x00"),
    (0, b"ARROW1"),
    (8, b"DUCK"),
)
SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|password|secret[_-]?key)"
        r"\b\s*[:=]\s*['\"]?([A-Za-z0-9_./+=-]{16,})"
    ),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def is_synthetic_data(parts: tuple[str, ...]) -> bool:
    return len(parts) >= 2 and parts[:2] == ("data", "synthetic")


def path_violations(relative_path: str) -> list[str]:
    normalized = relative_path.replace("\\", "/")
    parts = tuple(part.lower() for part in normalized.split("/"))
    findings: list[str] = []

    if any(parts[index : index + 2] in RESTRICTED_DATA_DIRS for index in range(len(parts) - 1)):
        findings.append("restricted raw or processed data path")
    if any(part in RESTRICTED_DATA_DIR_NAMES for part in parts):
        findings.append("GRID starter data repository path")

    suffix = Path(parts[-1]).suffix
    if suffix in SECRET_FILE_SUFFIXES:
        findings.append("credential or private-key file")
    if parts[-1].startswith(".env") and not parts[-1].endswith(".example"):
        findings.append("local environment file")
    if suffix in DATA_EXTENSIONS and not is_synthetic_data(parts):
        findings.append("analytical data file outside the synthetic-data allowlist")

    return findings


def content_has_secret(content: bytes) -> bool:
    text = content.decode("latin-1").replace("\x00", "")
    text = re.sub(r"[^\x00-\x7f]", " ", text)
    return any(pattern.search(text) for pattern in SECRET_PATTERNS)


def content_has_restricted_data_signature(content: bytes) -> bool:
    for offset, signature in DATA_SIGNATURES:
        if content[offset : offset + len(signature)] == signature:
            return True
    return content.endswith((b"PAR1", b"ARROW1"))


def inspect_files(relative_paths: Iterable[str], root: Path = ROOT) -> list[str]:
    violations: list[str] = []
    for relative_path in relative_paths:
        for finding in path_violations(relative_path):
            violations.append(f"{relative_path}: {finding}")

        candidate = root / relative_path
        if candidate.is_symlink() or not candidate.is_file():
            continue
        try:
            if candidate.stat().st_size > MAX_SCAN_BYTES:
                violations.append(f"{relative_path}: exceeds the 5 MiB credential-scan size limit")
                continue
            content = candidate.read_bytes()
        except OSError:
            violations.append(f"{relative_path}: could not inspect tracked file")
            continue
        if content_has_secret(content):
            violations.append(f"{relative_path}: potential credential material")
        path_parts = tuple(relative_path.replace("\\", "/").lower().split("/"))
        if not is_synthetic_data(path_parts):
            if content_has_restricted_data_signature(content):
                violations.append(
                    f"{relative_path}: restricted analytical data container signature"
                )
    return violations


def repository_paths(root: Path = ROOT) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return [path.decode("utf-8") for path in result.stdout.split(b"\0") if path]


def main() -> int:
    violations = inspect_files(repository_paths())
    if violations:
        print("Repository safety check failed:")
        for violation in violations:
            print(f"- {violation}")
        return 1
    print("Repository safety check passed for tracked and non-ignored files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())