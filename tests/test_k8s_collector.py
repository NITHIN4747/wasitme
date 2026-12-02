"""
Unit tests for K8sCollector.
Owned by Samantha Ruth Prabhu (Senior Backend Engineer).
"""

from __future__ import annotations

from typing import Any, Dict, Optional
from unittest.mock import MagicMock

from wasitme.collectors.k8s import K8sCollector
from wasitme.models import ClusterScope, IssueKind


def _mock_runner(
    workloads: Dict[str, Any],
    pods: Dict[str, Any],
    events: Dict[str, Any],
) -> MagicMock:
    runner = MagicMock()

    def fake_get(
        resources: str,
        namespace: Optional[str] = None,
        selector: Optional[str] = None,
        all_namespaces: bool = False,
    ) -> Dict[str, Any]:
        if "deployments" in resources:
            return workloads
        if resources == "pods":
            return pods
        if resources == "events":
            return events
        return {"items": []}

    runner.get_resources_json.side_effect = fake_get
    return runner


def test_k8s_collector_workloads_and_pods() -> None:
    workloads_json = {
        "items": [
            {
                "kind": "Deployment",
                "metadata": {"name": "api", "namespace": "prod"},
                "spec": {"replicas": 3},
                "status": {"availableReplicas": 1},
            },
            {
                "kind": "DaemonSet",
                "metadata": {"name": "fluentd", "namespace": "prod"},
                "status": {"desiredNumberScheduled": 2, "numberAvailable": 2},
            },
        ]
    }
    pods_json = {
        "items": [
            # 1. CrashLoopBackOff owned by ReplicaSet -> Deployment/api
            {
                "metadata": {
                    "name": "api-79f8b449b-abcde",
                    "namespace": "prod",
                    "creationTimestamp": "2026-12-01T00:00:00Z",
                    "ownerReferences": [{"kind": "ReplicaSet", "name": "api-79f8b449b"}],
                },
                "status": {
                    "phase": "Running",
                    "containerStatuses": [
                        {
                            "ready": False,
                            "restartCount": 5,
                            "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                            "lastState": {"terminated": {"reason": "Error", "exitCode": 1}},
                        }
                    ],
                },
            },
            # 2. ImagePullBackOff bare pod
            {
                "metadata": {"name": "standalone-img", "namespace": "prod"},
                "status": {
                    "phase": "Pending",
                    "containerStatuses": [
                        {
                            "ready": False,
                            "restartCount": 0,
                            "state": {"waiting": {"reason": "ImagePullBackOff"}},
                        }
                    ],
                },
            },
            # 3. OOMKilled via lastState
            {
                "metadata": {
                    "name": "oom-pod",
                    "namespace": "prod",
                    "ownerReferences": [{"kind": "StatefulSet", "name": "cache"}],
                },
                "status": {
                    "phase": "Running",
                    "containerStatuses": [
                        {
                            "ready": False,
                            "restartCount": 2,
                            "state": {"running": {}},
                            "lastState": {"terminated": {"reason": "OOMKilled", "exitCode": 137}},
                        }
                    ],
                },
            },
            # 4. Pending pod
            {
                "metadata": {
                    "name": "pend-pod",
                    "namespace": "prod",
                    "ownerReferences": [{"kind": "Deployment", "name": "web"}],
                },
                "status": {"phase": "Pending", "containerStatuses": []},
            },
            # 5. Running but not ready
            {
                "metadata": {
                    "name": "notready-pod",
                    "namespace": "prod",
                    "ownerReferences": [{"kind": "Deployment", "name": "worker"}],
                },
                "status": {
                    "phase": "Running",
                    "containerStatuses": [{"ready": False, "restartCount": 0, "state": {}}],
                },
            },
            # 6. Succeeded CronJob pod (must be excluded)
            {
                "metadata": {
                    "name": "nightly-123456-xyz",
                    "namespace": "prod",
                    "ownerReferences": [{"kind": "Job", "name": "nightly-123456"}],
                },
                "status": {"phase": "Succeeded", "containerStatuses": []},
            },
        ]
    }
    events_json = {
        "items": [
            {
                "type": "Normal",
                "metadata": {"namespace": "prod"},
                "involvedObject": {"kind": "Pod", "name": "api-1"},
                "reason": "Scheduled",
            },
            {
                "type": "Warning",
                "metadata": {"namespace": "prod"},
                "involvedObject": {"kind": "Pod", "name": "api-79f8b449b-abcde"},
                "reason": "BackOff",
                "count": 4,
                "lastTimestamp": "2026-12-01T01:00:00Z",
                "message": "Back-off restarting failed container",
            },
        ]
    }

    collector = K8sCollector(_mock_runner(workloads_json, pods_json, events_json))
    scope = ClusterScope(context="ctx", server="https://k8s", namespaces=["prod"], selector=None)
    workloads, pods, events, issues = collector.collect(scope)

    assert len(workloads) == 2
    api_wl = next(w for w in workloads if w.name == "api")
    assert api_wl.restarts_total == 5

    # CronJob Succeeded pod was excluded -> 5 pods remain
    assert len(pods) == 5
    # Normal event ignored -> 1 Warning event
    assert len(events) == 1

    kinds = {i.kind for i in issues}
    assert IssueKind.WORKLOAD_UNAVAILABLE in kinds
    assert IssueKind.POD_CRASHLOOP in kinds
    assert IssueKind.POD_IMAGE_PULL in kinds
    assert IssueKind.POD_OOMKILLED in kinds
    assert IssueKind.POD_PENDING in kinds
    assert IssueKind.POD_NOT_READY in kinds
    assert IssueKind.WARNING_EVENT in kinds


def test_k8s_collector_handles_unexpected_or_missing_fields() -> None:
    collector = K8sCollector(
        _mock_runner(
            {"items": [{}]},
            {"items": [{"metadata": {"creationTimestamp": "invalid-date"}}]},
            {"items": [{}]},
        )
    )
    scope = ClusterScope(context="ctx", server="https://k8s", namespaces=[], selector=None)
    workloads, pods, events, issues = collector.collect(scope)
    assert len(workloads) == 1
    assert len(pods) == 1
    assert len(events) == 0
