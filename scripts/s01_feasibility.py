"""One-command, owner-run S01B/S01C GRID feasibility check.

Run outside the AI session with:
``uv run --frozen --extra analytics python -m scripts.s01_feasibility --confirm-authorized``.

All licensed inputs and generated reports stay outside the repository. Terminal output is limited to
an aggregate, identifier-free feasibility decision.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import cast

from scripts.s01_genome_adaptive import run_adaptive_from_grid
from scripts.s01_genome_probe import _run as run_probe
from scripts.s01_grid_audit import _run as run_audit
from scripts.s01_grid_replay import (
    csv_records,
    ensure_data_root_is_external,
    repository_root,
    validate_selection,
)
from scripts.s01_select_sample import rank_candidates

_GRID_REPOSITORY = "https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git"
_SERIES_COLUMNS = {"series_id", "event", "ability_supplement"}
_GAME_COLUMNS = {
    "title",
    "series_id",
    "game_id",
    "session",
    "session_valid",
    "map",
    "patch",
    "started_at",
    "team1_id",
    "team1_name",
    "team1_side",
    "team2_id",
    "team2_name",
    "team2_side",
}
_ROSTER_COLUMNS = {"title", "series_id", "game_id", "session", "player_id", "team_id"}
_RESOLVED_STATUSES = ("agree", "roster_only", "state_only")

JsonMap = Mapping[str, object]


def _mapping(value: object) -> JsonMap:
    return cast(JsonMap, value) if isinstance(value, Mapping) else {}


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _column_names(path: Path) -> set[str]:
    with path.open(newline="", encoding="utf-8") as stream:
        return set(csv.DictReader(stream).fieldnames or ())


def check_schema(data_root: Path) -> dict[str, list[str]]:
    """Check only documented index headers; no metadata rows are read here."""
    expected = {
        "val/series.csv": _SERIES_COLUMNS,
        "meta/games.csv": _GAME_COLUMNS,
        "meta/rosters.csv": _ROSTER_COLUMNS,
    }
    return {
        relative: sorted(columns - _column_names(data_root / relative))
        for relative, columns in expected.items()
    }


def _external_data_target(data_dir: str | None) -> Path:
    root = repository_root()
    requested = (
        Path(data_dir).expanduser() if data_dir else root.parent / "stl-hackathon-2026-grid-starter"
    )
    if not requested.is_absolute():
        requested = root / requested
    return ensure_data_root_is_external(requested, root)


def _git(root: Path, arguments: Sequence[str]) -> None:
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )


def _git_output(root: Path, arguments: Sequence[str]) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    return result.stdout


def _sparse_patterns(series_ids: Sequence[str], tracked_paths: set[str]) -> list[str]:
    base = ["/val/series.csv", "/meta/games.csv", "/meta/rosters.csv"]
    selected = [
        f"/{relative}"
        for series_id in series_ids
        for relative in (
            f"val/events_{series_id}_grid.jsonl.zst",
            f"val-ability-supplements/{series_id}.jsonl.zst",
        )
        if relative in tracked_paths
    ]
    return [*base, *selected]


def _clone_metadata(data_root: Path) -> None:
    data_root.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "git",
            "clone",
            "--filter=blob:none",
            "--sparse",
            "--branch",
            "main",
            _GRID_REPOSITORY,
            str(data_root),
        ],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    _git(
        data_root,
        [
            "sparse-checkout",
            "set",
            "--no-cone",
            "/val/series.csv",
            "/meta/games.csv",
            "/meta/rosters.csv",
        ],
    )


def _checkout_sample(data_root: Path, series_ids: Sequence[str]) -> None:
    sparse_setting = subprocess.run(
        ["git", "-C", str(data_root), "config", "--bool", "core.sparseCheckout"],
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if sparse_setting.returncode != 0 or sparse_setting.stdout.strip() != "true":
        return
    requested = [f"val/events_{series_id}_grid.jsonl.zst" for series_id in series_ids] + [
        f"val-ability-supplements/{series_id}.jsonl.zst" for series_id in series_ids
    ]
    tracked = set(
        _git_output(
            data_root, ["ls-tree", "-r", "--name-only", "HEAD", "--", *requested]
        ).splitlines()
    )
    patterns = _sparse_patterns(series_ids, tracked)
    _git(data_root, ["sparse-checkout", "set", "--no-cone", *patterns])


def prepare_data(data_dir: str | None, clone: bool) -> tuple[Path, dict[str, list[str]]]:
    """Ensure an external, sparse GRID checkout has the required index files and zstd support."""
    data_root = _external_data_target(data_dir)
    if not data_root.exists():
        if not clone:
            raise FileNotFoundError("GRID clone unavailable; rerun with --clone")
        _clone_metadata(data_root)
    if not data_root.is_dir():
        raise FileNotFoundError("GRID clone path is not a directory")
    if not (data_root / ".git").is_dir():
        raise ValueError("GRID directory is not an official Git checkout")

    required = (
        data_root / "val" / "series.csv",
        data_root / "meta" / "games.csv",
        data_root / "meta" / "rosters.csv",
    )
    if any(not path.is_file() for path in required):
        _git(
            data_root,
            [
                "sparse-checkout",
                "set",
                "--no-cone",
                "/val/series.csv",
                "/meta/games.csv",
                "/meta/rosters.csv",
            ],
        )
    if any(not path.is_file() for path in required):
        raise FileNotFoundError("required GRID index files are unavailable")
    if not (data_root / "val").is_dir():
        raise FileNotFoundError("required GRID feed directory is unavailable")

    import_module("zstandard")
    return data_root, check_schema(data_root)


def choose_sample(
    candidates: Sequence[dict[str, object]], max_series: int = 5
) -> dict[str, object]:
    """Choose the top comparable group, preferring series without documented 1 Hz movement."""
    viable = [
        candidate
        for candidate in candidates
        if candidate.get("meets_minimum_comparable_series") is True
        and isinstance(candidate.get("selected_series"), list)
        and len(cast(list[object], candidate.get("selected_series"))) >= 3
    ]
    if not viable:
        raise ValueError("no group of at least three comparable series is available")
    return min(
        viable,
        key=lambda candidate: (
            _count(candidate.get("selected_low_rate_movement_series")),
            _count(candidate.get("selected_patch_count")),
            -_count(candidate.get("available_series")),
        ),
    )


def _audit_totals(audit: JsonMap) -> dict[str, object]:
    series = audit.get("series")
    items = series if isinstance(series, list) else []
    rounds_total = 0
    eligible_rounds = 0
    resolution: dict[str, int] = {}
    join_denominator = 0
    join_numerator = 0
    for raw_item in items:
        item = _mapping(raw_item)
        replay = _mapping(item.get("replay"))
        rounds = _mapping(replay.get("rounds"))
        rounds_total += _count(rounds.get("round_count"))
        eligible_rounds += _count(rounds.get("eligible_round_count"))
        for status, value in _mapping(replay.get("actor_team_resolution")).items():
            resolution[str(status)] = resolution.get(str(status), 0) + _count(value)
        supplement = _mapping(item.get("supplement"))
        unique_join = _mapping(supplement.get("unique_join"))
        join_denominator += _count(unique_join.get("eligible_cast_count"))
        join_numerator += _count(unique_join.get("eligible_cast_joined_count"))
    resolved_count = sum(resolution.get(status, 0) for status in _RESOLVED_STATUSES)
    resolution_total = sum(resolution.values())
    return {
        "selected_series_count": len(items),
        "round_count": rounds_total,
        "eligible_round_count": eligible_rounds,
        "eligible_round_share": _ratio(eligible_rounds, rounds_total),
        "resolved_actor_team_count": resolved_count,
        "actor_team_resolution_count": resolution_total,
        "actor_team_resolution_share": _ratio(resolved_count, resolution_total),
        "actor_team_conflict_count": resolution.get("conflict", 0),
        "eligible_cast_count": join_denominator,
        "eligible_cast_joined_count": join_numerator,
        "eligible_cast_unique_join_coverage": _ratio(join_numerator, join_denominator),
    }


def evaluate_gates(
    audit: JsonMap, probe: JsonMap, missing_columns: Mapping[str, Sequence[str]] | None = None
) -> dict[str, object]:
    """Apply the owner-approved S01B feasibility thresholds to existing aggregate results."""
    metrics = _audit_totals(audit)
    probe_summary = _mapping(_mapping(probe.get("probe")).get("summary"))
    null_baseline = _mapping(probe_summary.get("null_baseline"))
    held_out = _mapping(probe_summary.get("held_out_validation"))
    folds = held_out.get("folds")
    replicated = sum(
        _count(_mapping(fold).get("replicated_in_held_out_count"))
        for fold in (folds if isinstance(folds, list) else [])
    )
    candidate_count = _count(probe_summary.get("candidate_pattern_count"))
    null_max_raw = null_baseline.get("candidate_count_max")
    null_max = _count(null_max_raw) if isinstance(null_max_raw, int) else None
    team_specific_count = _count(probe_summary.get("team_specific_candidate_count"))
    metrics.update(
        {
            "candidate_pattern_count": candidate_count,
            "team_specific_candidate_count": team_specific_count,
            "null_candidate_count_max": null_max,
            "held_out_practical": held_out.get("practical") is True,
            "held_out_replicated_candidate_count": replicated,
        }
    )

    eligible_share = metrics["eligible_round_share"]
    resolution_share = metrics["actor_team_resolution_share"]
    join_coverage = metrics["eligible_cast_unique_join_coverage"]
    schema_complete = missing_columns is None or not any(missing_columns.values())
    gates = {
        "schema_confirmed": schema_complete,
        "eligible_round_share_at_least_50_percent": (
            isinstance(eligible_share, (int, float)) and eligible_share >= 0.5
        ),
        "team_resolution_at_least_95_percent_and_no_conflicts": (
            isinstance(resolution_share, (int, float))
            and resolution_share >= 0.95
            and metrics["actor_team_conflict_count"] == 0
        ),
        "eligible_cast_join_coverage_at_least_80_percent": (
            isinstance(join_coverage, (int, float)) and join_coverage >= 0.8
        ),
        "team_specific_candidate_exists": team_specific_count >= 1,
        "observed_candidates_exceed_null_maximum": (
            null_max is not None and candidate_count > null_max
        ),
        "held_out_validation_replicates_a_candidate": (
            held_out.get("practical") is True and replicated > 0
        ),
    }
    if all(gates.values()):
        verdict = "GO"
    elif not schema_complete:
        verdict = "CONDITIONAL GO"
    elif any(
        isinstance(value, (int, float)) and value < floor
        for value, floor in ((eligible_share, 0.25), (resolution_share, 0.8), (join_coverage, 0.5))
    ):
        verdict = "NO-GO"
    elif isinstance(null_max_raw, int) and (
        candidate_count == 0 or candidate_count <= null_max_raw
    ):
        verdict = "NO-GO"
    else:
        verdict = "CONDITIONAL GO"
    return {
        "thresholds_approved_by_owner_on": "2026-12-30",
        "metrics": metrics,
        "gates": gates,
        "verdict": verdict,
        "interpretation": (
            "Observed temporal co-occurrence is not proof of intentional coordination, causation, "
            "or tactical value."
        ),
    }


def _output_directory(output: str | None, data_root: Path) -> Path:
    root = repository_root()
    if output:
        requested = Path(output).expanduser()
        if not requested.is_absolute():
            requested = Path.cwd() / requested
    elif os.environ.get("TG_LOCAL_OUT"):
        requested = Path(os.environ["TG_LOCAL_OUT"]).expanduser()
        if not requested.is_absolute():
            requested = Path.cwd() / requested
    else:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        requested = root.parent / "tacticalgenome-local" / "s01b" / stamp
    destination = ensure_data_root_is_external(requested, root)
    if (
        destination == data_root
        or data_root in destination.parents
        or destination in data_root.parents
    ):
        raise ValueError("local reports must be separate from the GRID clone")
    return destination


def _write_private(path: Path, content: str) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(content)


def run_feasibility(
    data_dir: str | None,
    output: str | None,
    clone: bool,
    authorized: bool,
    team: str | None = None,
    map_name: str | None = None,
    max_series: int = 5,
    null_runs: int = 20,
    seed: int = 20260112,
    adaptive_null_runs: int = 20,
    held_out_null_runs: int = 100,
) -> dict[str, object]:
    if not authorized:
        raise PermissionError("explicit authorization confirmation is required")
    data_root, missing_columns = prepare_data(data_dir, clone)
    output_dir = _output_directory(output, data_root)
    if any(missing_columns.values()):
        decision: dict[str, object] = {
            "verdict": "CONDITIONAL GO",
            "schema_missing_columns": missing_columns,
            "message": "Index header assumptions need review; no feed data was processed.",
        }
        output_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
        output_dir.chmod(0o700)
        _write_private(output_dir / "summary.json", json.dumps(decision, indent=2) + "\n")
        return decision

    candidates = rank_candidates(
        csv_records(data_root / "val" / "series.csv"),
        csv_records(data_root / "meta" / "games.csv"),
        team_query=team,
        map_query=map_name,
        max_series=max_series,
        top=50,
    )
    selected = choose_sample(candidates, max_series)
    selected_ids = selected.get("selected_series")
    if not isinstance(selected_ids, list) or not all(
        isinstance(item, str) for item in selected_ids
    ):
        raise ValueError("sample selector returned an invalid selection")
    series_ids = cast(list[str], selected_ids)
    validate_selection(series_ids, True)
    _checkout_sample(data_root, series_ids)

    output_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
    output_dir.chmod(0o700)
    audit = run_audit(series_ids, str(data_root), True)
    probe_detail_path = output_dir / "probe-detail.local.json"
    probe = run_probe(
        series_ids,
        str(data_root),
        True,
        null_runs,
        seed,
        str(probe_detail_path),
    )
    probe_detail_path.chmod(0o600)
    adaptive, adaptive_detail = run_adaptive_from_grid(
        series_ids,
        str(data_root),
        True,
        adaptive_null_runs,
        held_out_null_runs,
        seed,
    )
    adaptive_detail_path = output_dir / "adaptive-detail.local.json"
    adaptive_detail_json = json.dumps(adaptive_detail, indent=2, sort_keys=True) + "\n"
    _write_private(adaptive_detail_path, adaptive_detail_json)
    diagnostic_funnel = adaptive.get("diagnostic_funnel")
    if isinstance(diagnostic_funnel, dict):
        diagnostic_funnel["selected_sample_context"] = _mapping(audit.get("comparability"))
    decision = evaluate_gates(audit, probe)
    probe_summary = _mapping(_mapping(probe.get("probe")).get("summary"))
    probe_null = _mapping(probe_summary.get("null_baseline"))
    probe_holdout = _mapping(probe_summary.get("held_out_validation"))
    probe_candidate_count = _count(probe_summary.get("candidate_pattern_count"))
    probe_null_mean = probe_null.get("candidate_count_mean")
    probe_null_max = probe_null.get("candidate_count_max")
    decision["exploratory_s01c"] = {
        "approved_go_gates_changed": False,
        "recommendation": adaptive.get("recommendation"),
        "initial_exact_probe_diagnosis": {
            "candidate_pattern_count": probe_candidate_count,
            "null_candidate_count_mean": probe_null_mean,
            "null_candidate_count_max": probe_null_max,
            "null_degenerate_at_zero": (
                probe_candidate_count == 0 and probe_null_mean == 0 and probe_null_max == 0
            ),
            "held_out_practical": probe_holdout.get("practical"),
            "held_out_reason": probe_holdout.get("reason"),
        },
        "diagnostic_funnel": adaptive.get("diagnostic_funnel"),
        "configuration_test_count": adaptive.get("configuration_test_count"),
        "null_degenerate_test_count": adaptive.get("null_degenerate_test_count"),
        "selected_configuration": adaptive.get("selected_configuration"),
        "held_out_validation": adaptive.get("held_out_validation"),
        "recommendation_notice": adaptive.get("interpretation_notice"),
        "full_results_file": "adaptive.json",
        "local_detail_file": "adaptive-detail.local.json",
    }
    local_selection = {
        "notice": "LOCAL ONLY: licensed GRID metadata; never commit or share.",
        "selection": selected,
    }
    for filename, value in (
        ("selection.local.json", local_selection),
        ("audit.json", audit),
        ("probe.json", probe),
        ("adaptive.json", adaptive),
        ("summary.json", decision),
    ):
        _write_private(output_dir / filename, json.dumps(value, indent=2, sort_keys=True) + "\n")
    return decision


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Owner-run sample selection, GRID audit, and genome feasibility probe."
    )
    parser.add_argument("--data-dir", default=os.environ.get("STL_DATA_DIR"))
    parser.add_argument("--out", default=os.environ.get("TG_LOCAL_OUT"))
    parser.add_argument(
        "--clone", action="store_true", help="sparse-clone the official GRID starter if absent"
    )
    parser.add_argument("--team", help="case-insensitive team-name filter")
    parser.add_argument("--map", dest="map_name", help="exact map-name filter")
    parser.add_argument("--max-series", type=int, default=5, choices=range(3, 6))
    parser.add_argument("--null-runs", type=int, default=20, choices=range(0, 201))
    parser.add_argument("--adaptive-null-runs", type=int, default=20, choices=range(0, 201))
    parser.add_argument("--held-out-null-runs", type=int, default=100, choices=range(0, 201))
    parser.add_argument("--seed", type=int, default=20260112)
    parser.add_argument("--confirm-authorized", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    stage = "authorization"
    try:
        if not args.confirm_authorized:
            raise PermissionError
        stage = "data preparation"
        decision = run_feasibility(
            args.data_dir,
            args.out,
            args.clone,
            args.confirm_authorized,
            args.team,
            args.map_name,
            args.max_series,
            args.null_runs,
            args.seed,
            args.adaptive_null_runs,
            args.held_out_null_runs,
        )
    except Exception as error:
        print(
            f"Feasibility run stopped during {stage} ({type(error).__name__}); "
            "no paths or licensed input content were printed.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(decision, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
