"""
Unit tests for SafeKubectlRunner using a fake kubectl binary on PATH.
Owned by Trisha Krishnan (Linux Systems Engineer).
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from wasitme.runner import KubectlError, SafeKubectlRunner


def _make_fake_kubectl(tmp_path: Path, script_body: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    kubectl = bin_dir / "kubectl"
    kubectl.write_text(f"#!/usr/bin/env bash\n{script_body}\n", encoding="utf-8")
    kubectl.chmod(kubectl.stat().st_mode | stat.S_IEXEC)
    return bin_dir


def test_unauthorized_resource_rejected() -> None:
    runner = SafeKubectlRunner()
    with pytest.raises(KubectlError) as exc_info:
        runner.get_resources_json("secrets")
    assert exc_info.value.exit_code == 2
    assert "Unauthorized resource type" in exc_info.value.message


def test_kubectl_missing_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "/nonexistent-dir-only")
    runner = SafeKubectlRunner()
    with pytest.raises(KubectlError) as exc_info:
        runner.get_resources_json("pods")
    assert exc_info.value.exit_code == 2
    assert "Unable to find 'kubectl'" in exc_info.value.message


def test_fake_kubectl_success_and_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir = _make_fake_kubectl(
        tmp_path,
        """
if [[ "$1" == "config" ]]; then
  echo '{"current-context": "kind-demo", "clusters": [{"cluster": {"server": "https://127.0.0.1:6443"}}]}'
  exit 0
fi
if [[ "$1" == "get" ]]; then
  echo '{"items": [{"metadata": {"name": "pod-1"}}]}'
  exit 0
fi
if [[ "$1" == "rollout" ]]; then
  echo "deployment successfully rolled out"
  exit 0
fi
""",
    )
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    runner = SafeKubectlRunner(context="kind-demo", kubeconfig="/tmp/fake-kc")

    ctx = runner.get_cluster_context()
    assert ctx["context"] == "kind-demo"
    assert ctx["server"] == "https://127.0.0.1:6443"

    data = runner.get_resources_json("pods", namespace="default", selector="app=web")
    assert len(data["items"]) == 1

    all_ns = runner.get_resources_json("pods", all_namespaces=True)
    assert len(all_ns["items"]) == 1

    runner.wait_for_rollout("deployment/web", namespace="default", timeout_seconds=10)


@pytest.mark.parametrize(
    ("stderr_msg", "expected_substr"),
    [
        ("Error from server (Forbidden): pods is forbidden", "authorization error"),
        ('Error from server (NotFound): namespaces "nope" not found', "namespace not found"),
        ("The connection to the server localhost:8080 was refused", "Unable to connect"),
        ("Unknown generic kubectl failure", "exit code 1"),
    ],
)
def test_fake_kubectl_error_mappings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stderr_msg: str,
    expected_substr: str,
) -> None:
    bin_dir = _make_fake_kubectl(
        tmp_path,
        f"echo '{stderr_msg}' >&2\nexit 1",
    )
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    runner = SafeKubectlRunner()

    with pytest.raises(KubectlError) as exc_info:
        runner.get_resources_json("pods")
    assert exc_info.value.exit_code == 2
    assert expected_substr.lower() in exc_info.value.message.lower()


def test_fake_kubectl_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir = _make_fake_kubectl(tmp_path, "sleep 2")
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    runner = SafeKubectlRunner(timeout_seconds=1)
    with pytest.raises(KubectlError) as exc_info:
        runner.get_resources_json("pods")
    assert exc_info.value.exit_code == 2
    assert "timed out" in exc_info.value.message


def test_wait_for_rollout_rejects_invalid_target() -> None:
    runner = SafeKubectlRunner()
    with pytest.raises(KubectlError) as exc_info:
        runner.wait_for_rollout("secret/my-secret")
    assert exc_info.value.exit_code == 2
    assert "Invalid rollout target" in exc_info.value.message
