"""
Unit tests for terminal and markdown renderers.
Owned by Suriya (Principal Full-Stack Engineer) & Alia Bhatt (UI/UX).
"""

from __future__ import annotations

import pytest

from wasitme.models import DiffResult, Issue, IssueKind, IssueSeverity
from wasitme.renderers.markdown import render_markdown
from wasitme.renderers.terminal import render_terminal


def _sample_diff_result(verdict: str = "REGRESSION_DETECTED") -> DiffResult:
    broke = (
        [
            Issue(
                key="POD_CRASHLOOP:prod:Deployment:api",
                kind=IssueKind.POD_CRASHLOOP,
                severity=IssueSeverity.ERROR,
                detail="CrashLoopBackOff",
                metrics={"restarts": 4},
            )
        ]
        if verdict == "REGRESSION_DETECTED"
        else []
    )
    already = [
        Issue(
            key=f"WARNING_EVENT:prod:BackOff:Pod/w-{i}",
            kind=IssueKind.WARNING_EVENT,
            severity=IssueSeverity.WARNING,
            detail=f"BackOff {i}",
        )
        for i in range(5)
    ]
    fixed = [
        Issue(
            key="WORKLOAD_UNAVAILABLE:prod:Deployment:web",
            kind=IssueKind.WORKLOAD_UNAVAILABLE,
            severity=IssueSeverity.ERROR,
            detail="Restored 3/3",
        )
    ]
    return DiffResult(
        verdict=verdict,
        broke_after=broke,
        already_broken=already if verdict != "CLEAN" else [],
        fixed=fixed,
        baseline_taken_at="2026-12-01T08:00:00Z",
        current_taken_at="2026-12-01T08:05:00Z",
        exit_code=1 if verdict == "REGRESSION_DETECTED" else 0,
        unsettled=["Deployment/checkout"] if verdict == "REGRESSION_DETECTED" else [],
    )


def test_render_terminal_no_color_and_verbose(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    res = _sample_diff_result("REGRESSION_DETECTED")
    render_terminal(res, verbose=True)
    out = capsys.readouterr().out
    assert "[FAIL] VERDICT: REGRESSION DETECTED" in out
    assert "[!] BROKE AFTER YOUR CHANGE (1)" in out
    assert "[~] ALREADY BROKEN (5)" in out
    assert "[+] FIXED (1)" in out
    assert "UNSETTLED WORKLOADS ACTIVE" in out


def test_render_terminal_preexisting_collapsed(capsys: pytest.CaptureFixture[str]) -> None:
    res = _sample_diff_result("PREEXISTING_ISSUES_ONLY")
    render_terminal(res, verbose=False)
    out = capsys.readouterr().out
    assert "more pre-existing issues" in out
    assert "ALREADY BROKEN (5)" in out


def test_render_markdown_all_verdicts() -> None:
    md_reg = render_markdown(_sample_diff_result("REGRESSION_DETECTED"))
    assert "### 🔴 wasitme: REGRESSION DETECTED" in md_reg
    assert "#### 🔴 Broke After Your Change (1)" in md_reg
    assert "Already Broken (5)" in md_reg
    assert "#### 🟢 Fixed (1)" in md_reg

    md_pre = render_markdown(_sample_diff_result("PREEXISTING_ISSUES_ONLY"))
    assert "### 🟡 wasitme: CLEAN (Pre-existing Issues Only)" in md_pre

    md_clean = render_markdown(_sample_diff_result("CLEAN"))
    assert "### 🟢 wasitme: CLEAN" in md_clean
