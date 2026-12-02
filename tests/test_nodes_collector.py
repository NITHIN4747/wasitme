"""
Unit tests for NodeCollector.
Owned by Murugan (Server Engineer).
"""

from __future__ import annotations

from unittest.mock import MagicMock

from wasitme.collectors.nodes import NodeCollector
from wasitme.models import IssueKind


def test_node_collector_healthy_and_unhealthy_nodes() -> None:
    runner = MagicMock()
    runner.get_resources_json.return_value = {
        "items": [
            {
                "metadata": {"name": "node-healthy"},
                "spec": {"unschedulable": False},
                "status": {
                    "conditions": [
                        {"type": "Ready", "status": "True"},
                        {"type": "MemoryPressure", "status": "False"},
                    ]
                },
            },
            {
                "metadata": {"name": "node-bad"},
                "spec": {"unschedulable": True},
                "status": {
                    "conditions": [
                        {"type": "Ready", "status": "False"},
                        {"type": "MemoryPressure", "status": "True"},
                        {"type": "DiskPressure", "status": "True"},
                    ]
                },
            },
        ]
    }

    collector = NodeCollector(runner)
    nodes, issues = collector.collect()

    assert len(nodes) == 2
    assert nodes[0].ready is True
    assert nodes[0].pressure == []
    assert nodes[1].ready is False
    assert nodes[1].pressure == ["DiskPressure", "MemoryPressure"]

    assert len(issues) == 3
    kinds = [i.kind for i in issues]
    assert IssueKind.NODE_NOT_READY in kinds
    assert kinds.count(IssueKind.NODE_PRESSURE) == 2
    not_ready_issue = next(i for i in issues if i.kind == IssueKind.NODE_NOT_READY)
    assert "Cordoned" in not_ready_issue.detail
