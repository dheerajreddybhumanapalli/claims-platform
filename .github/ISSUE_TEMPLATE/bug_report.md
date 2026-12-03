---
name: Bug report
about: Something is broken
title: "[bug] "
labels: bug
---

**What happened**

**What you expected**

**Steps to reproduce**

```bash
# exact commands
```

**Environment**

- Python version:
- OS:
- `CLAIM_*` env vars set (redact secrets):

**Claim status output** (if a claim failed)

```bash
curl -s http://127.0.0.1:8000/claims/<id>/status | python -m json.tool
```