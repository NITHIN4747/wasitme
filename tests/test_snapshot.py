"""
Unit tests for SnapshotManager capture, save, and load validation.
Owned by Samantha Ruth Prabhu (Senior Backend Engineer).
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from wasitme.models import (
    ClusterScope,
    HttpCheckSnapshot,
    Issue,
    IssueKind,
    IssueSeverity,
    Snapshot,
)
from wasitme.snapshot import SnapshotError, SnapshotManager


def test_snapshot_save_and_load_roundtrip(tmp_path: Path) -> None:
    snap = Snapshot(
        schema_version="1.0",
        tool_version="0.1.0",
        taken_at="2026-12-01T10:00:00Z",
        cluster=ClusterScope(
            context="kind", server="https://127.0.0.1", namespaces=["default"], selector=None
        ),
        workloads=[],
        pods=[],
        nodes=[],
        events=[],
        http_checks=[],
        issues=[
            Issue(
                key="POD_CRASHLOOP:default:Deployment:web",
                kind=IssueKind.POD_CRASHLOOP,
                severity=IssueSeverity.ERROR,
                detail="CrashLoopBackOff",
            )
        ],
    )
    out = tmp_path / "snap.json"
    SnapshotManager.save(snap, str(out))
    loaded = SnapshotManager.load(str(out))
    assert loaded.schema_version == "1.0"
    assert len(loaded.issues) == 1
    assert loaded.issues[0].key == "POD_CRASHLOOP:default:Deployment:web"


def test_snapshot_load_error_cases(tmp_path: Path) -> None:
    # 1. Missing file
    with pytest.raises(SnapshotError) as e1:
        SnapshotManager.load(str(tmp_path / "missing.json"))
    assert e1.value.exit_code == 3

    # 2. Corrupt JSON
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(SnapshotError) as e2:
        SnapshotManager.load(str(bad_json))
    assert e2.value.exit_code == 3

    # 3. Missing schema_version
    no_ver = tmp_path / "nover.json"
    no_ver.write_text(json.dumps({"cluster": {}}), encoding="utf-8")
    with pytest.raises(SnapshotError) as e3:
        SnapshotManager.load(str(no_ver))
    assert e3.value.exit_code == 3

    # 4. Incompatible major schema_version
    bad_ver = tmp_path / "badver.json"
    bad_ver.write_text(json.dumps({"schema_version": "2.0"}), encoding="utf-8")
    with pytest.raises(SnapshotError) as e4:
        SnapshotManager.load(str(bad_ver))
    assert e4.value.exit_code == 3


def test_snapshot_capture_deduplicates_issues_and_runs_http() -> None:
    runner = MagicMock()
    runner.get_cluster_context.return_value = {
        "context": "kind-test",
        "server": "https://127.0.0.1",
    }

    mgr = SnapshotManager(runner)
    warn_issue = Issue(
        key="DUP:key",
        kind=IssueKind.POD_NOT_READY,
        severity=IssueSeverity.WARNING,
        detail="warn",
    )
    err_issue = Issue(
        key="DUP:key",
        kind=IssueKind.POD_CRASHLOOP,
        severity=IssueSeverity.ERROR,
        detail="err",
    )
    http_snap = HttpCheckSnapshot(
        name="api",
        url="https://api/health",
        samples=5,
        ok_count=5,
        status_mode=200,
        p50_ms=10.0,
        error=None,
    )

    with (
        patch.object(mgr.k8s_collector, "collect", return_value=([], [], [], [warn_issue])),
        patch.object(mgr.node_collector, "collect", return_value=([], [err_issue])),
        patch.object(mgr.http_prober, "probe", return_value=(http_snap, None)),
    ):
        snap = mgr.capture(namespaces=["default"], http_urls={"api": "https://api/health"})

    assert len(snap.issues) == 1
    assert snap.issues[0].severity == IssueSeverity.ERROR
    assert len(snap.http_checks) == 1
