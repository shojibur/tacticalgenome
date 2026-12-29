"""Owner-run helper that ranks comparable VALORANT series using only the local CSV indexes.

Run from the repository root:
``uv run --frozen python -m scripts.s01_select_sample --confirm-authorized [--team NAME]``.

LOCAL ONLY: the output contains series IDs, team names, maps, and patches from licensed metadata.
Do not paste it into AI tools, commit it, or publish it. No ``.zst`` file is opened.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence

from scripts.s01_grid_replay import as_object, as_text, csv_records, parse_flag, resolve_data_root

_MIN_COMPARABLE_SERIES = 3


def _low_rate_event(event_name: str) -> bool:
    """README caveat: VCT Americas 2025 movement is sampled at 1 Hz in the supplement."""
    return event_name.startswith("VCT Americas") and "2025" in event_name


def rank_candidates(
    series_rows: Iterable[object],
    game_rows: Iterable[object],
    team_query: str | None = None,
    map_query: str | None = None,
    max_series: int = 5,
    top: int = 10,
) -> list[dict[str, object]]:
    """Rank team/map groups whose valid, single-session series share a patch where possible."""
    series_events: dict[str, str] = {}
    for raw_row in series_rows:
        row = as_object(raw_row)
        series_id = as_text(row.get("series_id")) if row is not None else None
        if row is None or series_id is None or as_text(row.get("ability_supplement")) is None:
            continue
        series_events[series_id] = as_text(row.get("event")) or ""

    games_by_series: defaultdict[str, list[dict[str, str]]] = defaultdict(list)
    series_usable: dict[str, bool] = {}
    for raw_row in game_rows:
        row = as_object(raw_row)
        if row is None or row.get("title") != "val":
            continue
        series_id = as_text(row.get("series_id"))
        if series_id is None or series_id not in series_events:
            continue
        usable = parse_flag(row.get("session_valid")) is True and row.get("session") in (None, "1")
        series_usable[series_id] = series_usable.get(series_id, True) and usable
        games_by_series[series_id].append(
            {key: as_text(row.get(key)) or "" for key in _GAME_COLUMNS}
        )

    groups: defaultdict[tuple[str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    team_names: dict[str, str] = {}
    for series_id, games in games_by_series.items():
        if not series_usable.get(series_id):
            continue
        for game in games:
            if map_query and game["map"].lower() != map_query.lower():
                continue
            for slot in ("team1", "team2"):
                team_id = game[f"{slot}_id"]
                team_name = game[f"{slot}_name"]
                if not team_id or (team_query and team_query.lower() not in team_name.lower()):
                    continue
                team_names[team_id] = team_name
                groups[(team_id, game["map"])].setdefault(
                    series_id,
                    {
                        "series_id": series_id,
                        "patch": game["patch"],
                        "started_at": game["started_at"],
                        "start_side": game[f"{slot}_side"],
                        "event": series_events[series_id],
                    },
                )

    ranked: list[tuple[tuple[int, int, int], dict[str, object]]] = []
    for (team_id, map_name), members in groups.items():
        entries = sorted(members.values(), key=lambda item: item["started_at"], reverse=True)
        patch_counts = Counter(entry["patch"] for entry in entries)
        modal_patch, modal_count = patch_counts.most_common(1)[0]
        selected = [entry for entry in entries if entry["patch"] == modal_patch][:max_series]
        if len(selected) < min(max_series, _MIN_COMPARABLE_SERIES):
            extra = [entry for entry in entries if entry not in selected]
            selected.extend(extra[: max_series - len(selected)])
        selected_patches = {entry["patch"] for entry in selected}
        start_sides = Counter(entry["start_side"] for entry in selected)
        score = (
            int(len(selected) >= _MIN_COMPARABLE_SERIES),
            min(modal_count, max_series),
            len(entries),
        )
        ranked.append(
            (
                score,
                {
                    "team_name": team_names[team_id],
                    "team_id": team_id,
                    "map": map_name,
                    "available_series": len(entries),
                    "modal_patch": modal_patch,
                    "selected_series": [entry["series_id"] for entry in selected],
                    "selected_patch_count": len(selected_patches),
                    "selected_start_side_counts": dict(sorted(start_sides.items())),
                    "selected_low_rate_movement_series": sum(
                        1 for entry in selected if _low_rate_event(entry["event"])
                    ),
                    "meets_minimum_comparable_series": len(selected) >= _MIN_COMPARABLE_SERIES,
                },
            )
        )
    ranked.sort(key=lambda item: (item[0], item[1]["team_name"], item[1]["map"]), reverse=True)
    return [candidate for _, candidate in ranked[:top]]


_GAME_COLUMNS = (
    "map",
    "patch",
    "started_at",
    "team1_id",
    "team1_name",
    "team1_side",
    "team2_id",
    "team2_name",
    "team2_side",
)


def audit_commands(series_ids: Sequence[str]) -> list[str]:
    selection = " ".join(f"--series {series_id}" for series_id in series_ids)
    prefix = "uv run --frozen --extra analytics python -m"
    return [
        f"{prefix} scripts.s01_grid_audit {selection} --confirm-authorized",
        f"{prefix} scripts.s01_genome_probe {selection} --confirm-authorized",
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rank comparable VALORANT series from local metadata only (LOCAL ONLY output)."
    )
    parser.add_argument("--data-dir", default=os.environ.get("STL_DATA_DIR"))
    parser.add_argument("--team", help="case-insensitive substring of a team name")
    parser.add_argument("--map", dest="map_name", help="exact map name (case-insensitive)")
    parser.add_argument("--max-series", type=int, default=5, choices=range(3, 6))
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--confirm-authorized", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if not args.confirm_authorized:
            raise ValueError("explicit authorization confirmation is required")
        data_root = resolve_data_root(args.data_dir)
        candidates = rank_candidates(
            csv_records(data_root / "val" / "series.csv"),
            csv_records(data_root / "meta" / "games.csv"),
            team_query=args.team,
            map_query=args.map_name,
            max_series=args.max_series,
            top=args.top,
        )
    except Exception:
        print(
            "Selection stopped. Confirm authorization and the external metadata files; "
            "no paths or input content were printed.",
            file=sys.stderr,
        )
        return 2
    for candidate in candidates:
        selected = candidate["selected_series"]
        if isinstance(selected, list):
            candidate["commands"] = audit_commands([str(item) for item in selected])
    print(
        "LOCAL ONLY: contains licensed GRID metadata. "
        "Do not commit, publish, or paste into AI tools.",
        file=sys.stderr,
    )
    print(json.dumps(candidates, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
