"""Essential synthetic-only smoke coverage for the local product data path."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from scripts.genome_build import build_genome
from scripts.genome_build import main as genome_build_main
from scripts.genome_synthetic import create_synthetic_grid
from scripts.s01_grid_replay import repository_root

from app.genome import _read_artifact
from app.main import app


@pytest.fixture
def synthetic_artifact(tmp_path: Path) -> Path:
    pytest.importorskip("zstandard")
    root = create_synthetic_grid(tmp_path / "synthetic-grid")
    output = tmp_path / "external-results" / "genome.json"
    result = build_genome(root, output_path=output, null_runs=2)

    assert result["source"] == "synthetic"
    assert result["pattern_count"] >= 1
    assert output.exists()
    assert output.stat().st_mode & 0o777 == 0o600
    assert repository_root() not in output.resolve().parents
    return output


def test_synthetic_builder_finds_same_team_pattern_with_position_evidence(
    synthetic_artifact: Path,
) -> None:
    payload = json.loads(synthetic_artifact.read_text(encoding="utf-8"))
    team = next(item for item in payload["teams"] if item["name"] == "Synthetic Vanguard")
    pattern = next(
        item
        for item in team["patterns"]
        if item["groups"] == [["synthetic-signal", "synthetic-smoke"]]
    )
    occurrence = pattern["occurrences"][0]

    assert payload["source"] == "synthetic"
    assert pattern["round_support"] == 16
    assert pattern["series_support"] == 4
    assert [event["ability"] for event in occurrence["events"]] == [
        "synthetic-smoke",
        "synthetic-signal",
    ]
    assert all(event["position"] is not None for event in occurrence["events"])
    assert all(event["position_quality"] == "ok" for event in occurrence["events"])
    assert all(event["player_id"] != "synthetic-b1" for event in occurrence["events"])
    assert occurrence["outcome"] == "win"
    assert len(team["rounds"]) == 24
    assert {round_record["map"] for round_record in team["rounds"]} == {
        "Synthetic Haven",
        "Synthetic Split",
    }
    assert {round_record["side"] for round_record in team["rounds"]} == {
        "attacker",
        "defender",
    }
    assert {round_record["outcome"] for round_record in team["rounds"]} == {"win", "loss"}


def test_builder_reuses_external_partial_order_configuration(tmp_path: Path) -> None:
    pytest.importorskip("zstandard")
    data_root = create_synthetic_grid(tmp_path / "synthetic-grid")
    summary = tmp_path / "s01c" / "summary.json"
    summary.parent.mkdir()
    summary.write_text(
        json.dumps(
            {
                "exploratory_s01c": {
                    "selected_configuration": {
                        "method": "partial_order",
                        "token_view": "ability",
                        "window_seconds": 12,
                        "max_gap_seconds": 8,
                        "min_rounds": 5,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "external-results" / "genome.json"

    build_genome(data_root, output_path=output, s01c_summary=summary, null_runs=0)
    parameters = json.loads(output.read_text(encoding="utf-8"))["parameters"]

    assert parameters["method"] == "partial_order"
    assert parameters["window_seconds"] == 12
    assert parameters["max_gap_seconds"] == 8
    assert parameters["min_rounds"] == 5
    assert parameters["configuration_source"] == "latest local S01C partial-order selection"


def test_owner_builder_cli_runs_with_default_selected_parameters(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("zstandard")
    data_root = create_synthetic_grid(tmp_path / "synthetic-grid")
    output = tmp_path / "external-results" / "genome.json"

    result = genome_build_main(
        [
            "--data-dir",
            str(data_root),
            "--out",
            str(output),
            "--null-runs",
            "0",
        ]
    )

    assert result == 0
    assert json.loads(capsys.readouterr().out)["source"] == "synthetic"
    assert output.is_file()


def test_api_serves_filtered_graph_and_evidence(
    synthetic_artifact: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TG_GENOME_PATH", str(synthetic_artifact))
    _read_artifact.cache_clear()
    client = TestClient(app)

    meta = client.get("/api/genome/meta")
    assert meta.status_code == 200
    assert meta.json()["source"] == "synthetic"
    team = next(item for item in meta.json()["teams"] if item["name"] == "Synthetic Vanguard")

    graph = client.get(
        f"/api/genome/teams/{team['id']}/graph",
        params={"map": "Synthetic Split", "side": "attacker", "min_rounds": 3},
    )
    assert graph.status_code == 200
    pattern_node = next(node for node in graph.json()["nodes"] if node["type"] == "pattern")
    assert pattern_node["round_support"] == 4
    assert pattern_node["round_share"] == pytest.approx(4 / 6)
    assert pattern_node["players"] == ["A1", "A2"]
    assert pattern_node["agents"] == ["Synthetic Agent"]
    assert pattern_node["median_start_seconds"] is not None
    assert pattern_node["median_span_seconds"] == pytest.approx(0.7)
    assert any(edge["type"] == "pattern_ability" for edge in graph.json()["edges"])
    ability_node = next(
        node for node in graph.json()["nodes"] if node["label"] == "synthetic-signal"
    )
    assert ability_node["occurrence_count"] == 4

    evidence = client.get(
        f"/api/genome/teams/{team['id']}/patterns/{pattern_node['id']}",
        params={"map": "Synthetic Split", "side": "attacker"},
    )
    assert evidence.status_code == 200
    assert evidence.json()["filtered_round_support"] == 4
    assert evidence.json()["context"]["analyzed_rounds"] == 6
    assert evidence.json()["context"]["pattern_rounds"] == 4
    assert evidence.json()["context"]["pattern_outcomes"]["rounds"] == 4
    assert evidence.json()["context"]["team_baseline"]["wins"] == 4
    assert len(evidence.json()["variations"]) == 2
    assert {item["map"] for item in evidence.json()["variations"]} == {"Synthetic Split"}
    assert evidence.json()["occurrences"][0]["events"][0]["position"]["x"] > 0

    brief = client.get(
        f"/api/genome/teams/{team['id']}/brief",
        params={"map": "Synthetic Split", "side": "attacker"},
    )
    assert brief.status_code == 200
    brief_payload = brief.json()
    assert brief_payload["analyzed_rounds"] == 6
    assert brief_payload["team_baseline"]["wins"] == 4
    assert brief_payload["artifact_pattern_count"] >= brief_payload["pattern_count"]
    assert brief_payload["pattern_count"] >= 1
    assert "not recomputed" in brief_payload["null_scope"]
    brief_finding = next(
        item for item in brief_payload["findings"] if item["pattern_id"] == pattern_node["id"]
    )
    assert brief_finding["round_support"] == 4
    assert brief_finding["series_support"] == 2
    assert brief_finding["dominant_map"] == "Synthetic Split"
    assert brief_finding["dominant_map_share"] == 1
    assert brief_finding["dominant_side"] == "attacker"
    assert brief_finding["distinct_players"] == 2
    assert brief_finding["small_sample"] is True
    assert "descriptive association" in brief_finding["evidence_summary"]

    opposite_side = client.get(f"/api/genome/teams/{team['id']}/graph", params={"side": "defender"})
    opposite_pattern = next(
        node for node in opposite_side.json()["nodes"] if node["type"] == "pattern"
    )
    assert opposite_pattern["round_support"] == 8
    assert client.get("/api/genome/teams/missing-team/graph").status_code == 404
    assert client.get("/api/genome/teams/missing-team/brief").status_code == 404


def test_demo_profile_has_readable_fictional_patterns_for_both_teams(tmp_path: Path) -> None:
    pytest.importorskip("zstandard")
    data_root = create_synthetic_grid(tmp_path / "demo-grid", profile="demo")
    output = tmp_path / "external-results" / "demo-genome.json"

    result = build_genome(data_root, output_path=output, null_runs=0)
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert result["source"] == "synthetic"
    assert "profile=demo" in (data_root / "SYNTHETIC").read_text(encoding="utf-8")
    assert len(payload["teams"]) == 2
    for team in payload["teams"]:
        assert len(team["patterns"]) >= 5
        assert all(
            len({event["player_id"] for event in pattern["occurrences"][0]["events"]}) >= 2
            for pattern in team["patterns"]
        )
        assert all("synthetic" not in pattern["label"].casefold() for pattern in team["patterns"])


def test_api_reports_missing_local_artifact_without_fabricating_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TG_GENOME_PATH", str(tmp_path / "not-built.json"))
    _read_artifact.cache_clear()

    response = TestClient(app).get("/api/genome/meta")

    assert response.status_code == 503
    assert "not built" in response.json()["detail"]
