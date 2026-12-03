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

Create a claim and attach images. `multipart/form-data`.

| Field | Type | Required | Notes |
|---|---|---|---|
| `claim_number` | string | yes | Unique; `409` on duplicate |
| `claimant_name` | string | yes | |
| `policy_number` | string | yes | |
| `loss_type` | string | yes | e.g. `hail`, `wind`, `fire`, `water` |
| `incident_date` | string (YYYY-MM-DD) | yes | |
| `adjuster_notes` | string | no | Free text, used by the summarizer |
| `images` | file[] | no | Repeatable; any image type |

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

List claims, newest first.

**200**
```json
{
  "items": [ { "...": "ClaimOut" } ],
  "total": 1
}
```

---

## `GET /claims/{claim_id}`

Full claim detail including detections and summary.

**200**
```json
{
  "id": "0f0c9a52-...",
  "claim_number": "CLM-1001",
  "status": "assessed",
  "risk_score": 0.5,
  "images": [ { "...": "ClaimImageOut" } ],
  "detections": [
    {
      "id": "d1...",
      "label": "damage",
      "confidence": 0.8123,
      "severity": "moderate",
      "bbox": { "x1": 0, "y1": 0, "x2": 320, "y2": 480 },
      "model": "hybrid(TilingProposer+ClipSeverityScorer)"
    }
  ],
  "summary": {
    "summary_text": "Claim CLM-1001 for Jane Doe ... Overall severity: moderate. ...",
    "reviewer_report": "Reviewer report for CLM-1001\n- Regions detected: 4\n...",
    "model": "extractive-v1"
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

## `GET /claims/{claim_id}/status`

Lightweight status for polling.

**200**
```json
{
  "claim_id": "0f0c9a52-...",
  "status": "assessed",
  "job": { "state": "succeeded", "error": "" }
}
```

`status` is one of `received`, `processing`, `assessed`, `failed`.
`job.state` is one of `queued`, `running`, `succeeded`, `failed`.

**404** — claim not found.

---

## `GET /claims/{claim_id}/images/{image_id}`

Streams the stored image bytes.

**200** — `Content-Type` from the stored image, body is the raw image.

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
  -F images=@roof.jpg | python -c 'import sys,json;print(json.load(sys.stdin)["id"])')

# 2. process
curl -s -X POST http://127.0.0.1:8000/claims/$CID/process

# 3. poll until done
until [ "$(curl -s http://127.0.0.1:8000/claims/$CID/status | \
  python -c 'import sys,json;print(json.load(sys.stdin)["status"])')" = "assessed" ]; do
  sleep 1
done

# 4. read
curl -s http://127.0.0.1:8000/claims/$CID | python -m json.tool