# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | yes |

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Instead, open a private
security advisory on the repository ("Security" → "Report a vulnerability"), or contact the
maintainers directly.

Include:

- A description of the issue and its impact
- Steps to reproduce
- Affected version or commit
- Any suggested mitigation

You can expect an acknowledgement within a few business days.

## Scope notes

This project is a reference implementation with **no authentication layer** by design; the
API is intended to be run locally or behind an authenticating gateway. Deploying it directly
to a public network without an auth proxy is out of scope and not recommended.

Known non-goals for security review: multi-tenant isolation, rate limiting, and secret
rotation are not implemented in v1 (see `docs/ROADMAP.md`).