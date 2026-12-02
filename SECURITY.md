# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Security Model

`wasitme` is designed with strict least-privilege and privacy guarantees:
- **Read-Only Cluster Access:** Only executes allowlisted `kubectl get ... -o json` commands. Never mutates cluster state and never uses `shell=True`.
- **No Secrets Access:** Never requests or reads Kubernetes `Secret` objects.
- **Credential Redaction:** Automatically strips HTTP basic-auth userinfo and query strings from probed URLs before writing snapshot JSON files.
- **Zero Telemetry:** No analytics, phone-home, or outbound network calls beyond your own `kubectl` context and explicit `--url` targets.

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues.**

Instead, please report them privately via:
- **GitHub Security Advisories:** Use the "Report a vulnerability" button under the **Security** tab of `NITHIN4747/wasitme`.
- **Email:** `nithinofficial47@gmail.com` with subject `[SECURITY] wasitme: <short summary>`.

### Response Commitment
- **Acknowledgement:** Within 48 hours of receiving your report.
- **Initial Assessment:** Within 5 business days with severity triage and next steps.
- **Disclosure:** Coordinated disclosure once a fix is released.
