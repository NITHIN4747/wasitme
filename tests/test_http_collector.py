"""
Unit tests for HttpProber using a local ephemeral HTTP server.
Owned by Jyothika (Networking Engineer).
"""

from __future__ import annotations

import http.server
import threading
import time
from typing import Tuple

import pytest

from wasitme.collectors.http import HttpProber
from wasitme.models import IssueKind


@pytest.fixture(autouse=True)
def _bypass_proxies(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(var, raising=False)


def _start_server(
    status_code: int = 200, delay_s: float = 0.0, redirect_to: str = ""
) -> Tuple[http.server.HTTPServer, int]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if delay_s > 0:
                time.sleep(delay_s)
            if redirect_to:
                self.send_response(302)
                self.send_header("Location", redirect_to)
                self.end_headers()
                return
            self.send_response(status_code)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, format: str, *args: object) -> None:
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_sanitize_url_redacts_userinfo_and_query() -> None:
    raw = "https://admin:supersecret@api.example.com:8443/healthz?token=abc123#frag"
    assert HttpProber.sanitize_url(raw) == "https://api.example.com:8443/healthz"


def test_http_prober_healthy_200() -> None:
    server, port = _start_server(status_code=200)
    try:
        prober = HttpProber(samples=5, timeout_seconds=2.0)
        snap, issue = prober.probe("api", f"http://127.0.0.1:{port}/healthz?secret=1")
        assert snap.status_mode == 200
        assert snap.ok_count == 5
        assert snap.url == f"http://127.0.0.1:{port}/healthz"
        assert issue is None
    finally:
        server.shutdown()


def test_http_prober_503_down() -> None:
    server, port = _start_server(status_code=503)
    try:
        prober = HttpProber(samples=3, timeout_seconds=2.0)
        snap, issue = prober.probe("api", f"http://127.0.0.1:{port}/healthz")
        assert snap.status_mode == 503
        assert snap.ok_count == 0
        assert issue is not None
        assert issue.kind == IssueKind.HTTP_DOWN
    finally:
        server.shutdown()


def test_http_prober_connection_refused() -> None:
    # Grab an unused port by starting and immediately closing
    server, port = _start_server()
    server.shutdown()
    server.server_close()

    prober = HttpProber(samples=2, timeout_seconds=1.0)
    snap, issue = prober.probe("down-svc", f"http://127.0.0.1:{port}/")
    assert snap.status_mode == 0
    assert snap.error == "CONNECTION_REFUSED"
    assert issue is not None
    assert issue.kind == IssueKind.HTTP_DOWN


def test_http_prober_timeout() -> None:
    server, port = _start_server(status_code=200, delay_s=0.4)
    try:
        prober = HttpProber(samples=2, timeout_seconds=0.1)
        snap, issue = prober.probe("slow-svc", f"http://127.0.0.1:{port}/")
        assert snap.status_mode == 0
        assert snap.error == "TIMEOUT"
        assert issue is not None
        assert issue.kind == IssueKind.HTTP_DOWN
    finally:
        server.shutdown()


def test_http_prober_blocks_cross_host_redirect() -> None:
    server, port = _start_server(redirect_to="http://evil.example.com/steal")
    try:
        prober = HttpProber(samples=2, timeout_seconds=2.0)
        snap, issue = prober.probe("redir", f"http://127.0.0.1:{port}/")
        assert snap.status_mode == 0
        assert issue is not None
        assert issue.kind == IssueKind.HTTP_DOWN
    finally:
        server.shutdown()
