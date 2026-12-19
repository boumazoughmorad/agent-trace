# Security Policy

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately via GitHub Security Advisories on this repository (or contact the maintainer directly via their GitHub profile). Include:
- Affected version (`agent-trace --version`)
- Minimal reproduction steps (using synthetic data — never send real private transcripts)
- Expected vs. actual behavior

We will acknowledge reports as quickly as possible and coordinate a fix before public disclosure.

## Scope

See [docs/security.md](docs/security.md) for the local-first threat model (loopback-only binding, `Host` header check, no CORS, opaque session IDs, no `innerHTML`, and redaction defaults).
