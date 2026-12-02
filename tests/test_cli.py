"""
CLI tests using Typer CliRunner.
Owned by Suriya (Principal Full-Stack Engineer).
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from wasitme.cli import app
from wasitme.models import ClusterScope, Snapshot, WorkloadSnapshot
from wasitme.runner import KubectlError

runner = CliRunner()


def test_version_cmd() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "wasitme version 0.1.0" in result.output


def test_demo_crashloop_exits_one() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "crashloop"])
    assert result.exit_code == 1
    assert "REGRESSION DETECTED" in result.output
    assert "BROKE AFTER YOUR CHANGE" in result.output


def test_demo_clean_exits_zero() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "clean"])
    assert result.exit_code == 0
    assert "CLEAN" in result.output


def test_demo_preexisting_exits_zero() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "preexisting"])
    assert result.exit_code == 0
    assert "ALREADY BROKEN" in result.output


def test_demo_json_format() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "clean", "--format", "json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["verdict"] == "CLEAN"
    assert data["exit_code"] == 0


def test_demo_markdown_format() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "crashloop", "--format", "md"])
    assert result.exit_code == 1
    assert "### 🔴 wasitme: REGRESSION DETECTED" in result.output


def test_invalid_scenario_exits_two() -> None:
    result = runner.invoke(app, ["demo", "--scenario", "nonexistent"])
    assert result.exit_code == 2
    assert "Error: Unknown scenario" in result.output


def _dummy_snap(context: str = "kind-test", desired: int = 1, available: int = 1) -> Snapshot:
    return Snapshot(
        schema_version="1.0",
        tool_version="0.1.0",
        taken_at="2026-12-01T08:00:00Z",
        cluster=ClusterScope(
            context=context, server="https://127.0.0.1", namespaces=["default"], selector=None
        ),
        workloads=[
            WorkloadSnapshot(
                namespace="default",
                kind="Deployment",
                name="web",
                desired=desired,
                available=available,
                restarts_total=0,
            )
        ],
        pods=[],
        nodes=[],
        events=[],
        http_checks=[],
        issues=[],
    )


def test_snapshot_cmd_with_config_and_url(tmp_path: Path) -> None:
    cfg = tmp_path / "wasitme.toml"
    cfg.write_text(
        '[wasitme]\nnamespace = "staging"\n[wasitme.urls]\napi = "https://example.com/health"\n',
        encoding="utf-8",
    )
    out_file = tmp_path / "snap.json"

    with patch("wasitme.cli.SnapshotManager.capture", return_value=_dummy_snap()) as mock_cap:
        result = runner.invoke(
            app,
            [
                "snapshot",
                "--config",
                str(cfg),
                "--url",
                "extra=https://example.org/ok",
                "-o",
                str(out_file),
            ],
        )
    assert result.exit_code == 0
    assert out_file.exists()
    mock_cap.assert_called_once()


def test_snapshot_cmd_invalid_url_and_missing_config(tmp_path: Path) -> None:
    r1 = runner.invoke(app, ["snapshot", "--url", "missing-equals"])
    assert r1.exit_code == 2

    r2 = runner.invoke(app, ["snapshot", "--config", str(tmp_path / "nope.toml")])
    assert r2.exit_code == 2


def test_snapshot_cmd_kubectl_error() -> None:
    with patch(
        "wasitme.cli.SnapshotManager.capture",
        side_effect=KubectlError("no kubectl", exit_code=2, next_step="install it"),
    ):
        result = runner.invoke(app, ["snapshot", "-n", "default"])
    assert result.exit_code == 2
    assert "no kubectl" in result.output


def test_diff_cmd_missing_baseline_exits_three(tmp_path: Path) -> None:
    result = runner.invoke(app, ["diff", "--baseline", str(tmp_path / "missing.json")])
    assert result.exit_code == 3


def test_diff_cmd_invalid_wait_exits_two() -> None:
    result = runner.invoke(app, ["diff", "--wait", "abc"])
    assert result.exit_code == 2


def test_diff_cmd_context_mismatch_and_unsettled_warning(tmp_path: Path) -> None:
    base_path = tmp_path / "base.json"
    base_snap = _dummy_snap(context="staging")
    base_path.write_text(json.dumps(base_snap.to_dict()), encoding="utf-8")

    curr_snap = _dummy_snap(context="prod", desired=3, available=1)
    mock_runner = MagicMock()
    mock_runner.get_cluster_context.return_value = {"context": "prod", "server": "https://prod"}

    with (
        patch("wasitme.cli.SafeKubectlRunner", return_value=mock_runner),
        patch("wasitme.cli.SnapshotManager.capture", return_value=curr_snap),
    ):
        result = runner.invoke(app, ["diff", "--baseline", str(base_path), "--format", "json"])

    assert result.exit_code == 0
    assert "Warning:" in result.output
    assert "UNSETTLED" in result.output or "Deployment/web" in result.output
