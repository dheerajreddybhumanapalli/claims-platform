# API Reference

Base URL (local): `http://127.0.0.1:8000`
Interactive docs: `http://127.0.0.1:8000/docs`

All request and response bodies are JSON unless noted. Errors use the standard FastAPI shape:
`{"detail": "..."}`.

---

## `GET /healthz`

Liveness probe.

**200**
```json
{ "status": "ok" }
```

---

## `POST /claims`

Create a claim and attach evidence. `multipart/form-data`.

| Field | Type | Required | Notes |
|---|---|---|---|
| `claim_number` | string | yes | Unique; `409` on duplicate |
| `claimant_name` | string | yes | |
| `policy_number` | string | yes | |
| `loss_type` | string | yes | e.g. `hail`, `wind`, `fire`, `water` |
| `incident_date` | string (YYYY-MM-DD) | yes | |
| `adjuster_notes` | string | no | Free text, cross-checked by stage 2 |
| `images` | file[] | no | Repeatable; images or `application/pdf` |

**201**
```json
{
  "id": "0f0c9a52-...",
  "claim_number": "CLM-1001",
  "claimant_name": "Jane Doe",
  "policy_number": "P-88",
  "loss_type": "hail",
  "incident_date": "2026-02-14",
  "adjuster_notes": "Roof hail hits, two windows cracked.",
  "status": "received",
  "risk_score": null,
  "assessment_confidence": null,
  "estimated_cost_low": null,
  "estimated_cost_high": null,
  "fraud_risk": null,
  "reviewed_by": "",
  "reviewed_at": null,
  "review_notes": "",
  "images": [
    {
      "id": "6b1e...",
      "filename": "roof.jpg",
      "content_type": "image/jpeg",
      "storage_key": "claims/0f0c.../0_9f2a_roof.jpg",
      "width": null,
      "height": null
    }
  ]
}
```

**409** — `{"detail": "claim_number already exists"}`

---

## `GET /claims`

List claims, newest first. Optional `?status=` filter (e.g. `needs_review`).

**200**
```json
{
  "items": [ { "...": "ClaimOut" } ],
  "total": 1
}
```

---

## `GET /claims/{claim_id}`

Full claim detail including findings and summary.

**200**
```json
{
  "id": "0f0c9a52-...",
  "claim_number": "CLM-1001",
  "status": "assessed",
  "risk_score": 0.5,
  "assessment_confidence": 0.88,
  "estimated_cost_low": 1010.0,
  "estimated_cost_high": 4500.0,
  "fraud_risk": "low",
  "images": [ { "...": "ClaimImageOut" } ],
  "findings": [
    {
      "id": "d1...",
      "part": "roof",
      "damage_type": "hail impact",
      "severity": "moderate",
      "confidence": 0.92,
      "description": "Dented shingles on the north face.",
      "repair_cost_low": 650.0,
      "repair_cost_high": 3200.0,
      "model": "us.anthropic.claude-sonnet-4-20250514-v1:0"
    }
  ],
  "summary": {
    "summary_text": "Claim CLM-1001 for Jane Doe ...",
    "reviewer_report": "Reviewer report for CLM-1001\n...",
    "fraud_risk": "low",
    "recommendation": "approve",
    "confidence": 0.92,
    "fraud_signals": [],
    "model": "us.anthropic.claude-sonnet-4-20250514-v1:0"
  }
}
```

**404** — claim not found.

---

## `POST /claims/{claim_id}/process`

Queue the claim for assessment.

**202**
```json
{ "accepted": true, "execution": "local-0f0c9a52-..." }
```

`execution` is an opaque id: `local-{claim_id}` locally, a Step Functions execution ARN in AWS.

**404** — claim not found.

---

## `POST /claims/{claim_id}/review`

Record a human adjuster's decision on a claim that was routed to `needs_review` (or is
already `assessed`).

| Field | Type | Required | Notes |
|---|---|---|---|
| `decision` | `approve` \| `deny` \| `escalate` | yes | Anything else → `422` |
| `reviewer` | string | yes | Adjuster name |
| `notes` | string | no | Free-text rationale |

**200** — the updated `ClaimDetail`, with `status` set to `approved`, `denied` or
`escalated`, plus `reviewed_by`, `reviewed_at` and `review_notes`.

**404** — claim not found.
**409** — the claim is already closed (`approved` / `denied` / `escalated`) or still
`received` / `processing` / `failed`.

---

## `GET /claims/{claim_id}/status`

Lightweight status for polling.

**200**
```json
{
  "claim_id": "0f0c9a52-...",
  "status": "needs_review",
  "job": { "state": "succeeded", "error": "" }
}
```

`status` is one of `received`, `processing`, `assessed`, `needs_review`, `approved`,
`denied`, `escalated`, `failed`.
`job.state` is one of `queued`, `running`, `succeeded`, `failed`.

**404** — claim not found.

---

## `GET /claims/{claim_id}/images/{image_id}`

Streams the stored image or PDF bytes.

**200** — `Content-Type` from the stored evidence, body is the raw bytes.

**404** — image not found, or the image does not belong to `claim_id`.

---

## `GET /`

Server-rendered intake and review UI (HTML). Not part of the JSON API.

---

## Typical flow

```bash
# 1. intake
CID=$(curl -s -X POST http://127.0.0.1:8000/claims \
  -F claim_number=CLM-1001 -F claimant_name=Jane -F policy_number=P-88 \
  -F loss_type=hail -F incident_date=2026-02-14 \
  -F adjuster_notes="Hail hits across the roof." \
  -F images=@roof.jpg | python -c 'import sys,json;print(json.load(sys.stdin)["id"])')

# 2. process
curl -s -X POST http://127.0.0.1:8000/claims/$CID/process

# 3. poll until done
until [ "$(curl -s http://127.0.0.1:8000/claims/$CID/status | \
  python -c 'import sys,json;print(json.load(sys.stdin)["status"])')" = "assessed" ] || \
     [ "$(curl -s http://127.0.0.1:8000/claims/$CID/status | \
  python -c 'import sys,json;print(json.load(sys.stdin)["status"])')" = "needs_review" ]; do
  sleep 1
done

# 4. read
curl -s http://127.0.0.1:8000/claims/$CID | python -m json.tool

# 5. if a human is needed
curl -s -X POST http://127.0.0.1:8000/claims/$CID/review \
  -H 'Content-Type: application/json' \
  -d '{"decision":"approve","reviewer":"Dana","notes":"Photos match."}'