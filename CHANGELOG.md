# Changelog

All notable changes to `wasitme` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-02

### Added
- **CLI Commands:** `snapshot`, `diff`, `demo`, and `version` with deterministic exit codes (`0` clean, `1` regression, `2` environment/usage error, `3` invalid/incompatible snapshot).
- **Attribution Engine (`differ.py`):** Pure, I/O-free diffing classifying issues into `BROKE AFTER YOUR CHANGE`, `ALREADY BROKEN`, and `FIXED`.
- **Rolling Update Re-Keying:** Resolves `ReplicaSet` owners to parent `Deployment` so pod name changes during rollouts do not trigger false regressions.
- **Collectors:**
  - Kubernetes pods, workloads (`Deployment`, `StatefulSet`, `DaemonSet`), and warning events (`collectors/k8s.py`).
  - Cluster node conditions (`Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, `NetworkUnavailable`) with autoscaler churn safety (`collectors/nodes.py`).
  - Stdlib `urllib` 5-sample HTTP prober with majority-status consensus, p50 latency, TLS verification, and URL credential/query redaction (`collectors/http.py`).
- **Safe Subprocess Boundary (`runner.py`):** Allowlisted `kubectl get` invocations only, zero `shell=True`, bounded output size (10 MB), and actionable error messages.
- **Renderers:** Accessible Rich terminal output (`NO_COLOR` & ASCII-safe, 80/120 columns), GitHub PR Markdown, and machine-readable JSON.
- **Offline Demo:** Bundled `crashloop`, `clean`, and `preexisting` scenarios via `wasitme demo`.
- **Launch Site & Docs:** Static launch site in `site/`, RBAC least-privilege manifests in `docs/permissions.md`, and full architectural specs.
