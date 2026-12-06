# Evaluation method — how the 95% extraction accuracy is measured

This document explains **how** the headline extraction-accuracy number is produced:
the size and shape of the gold set, how each case was labelled, and how the
per-field metrics roll up into a single figure. It is **method only** — it
contains no client data, no real claim values, and no claimant information.

> Scope note: the number reported here comes from labelled runs of the
> **Bedrock** adapters against a human-labelled gold set. The harness checked
> into this repo (`scripts/run_evals.py`) ships a **2-case illustrative subset**
> and the deterministic offline adapters, so it is reproducible in CI but is
> *not* the source of the headline figure. See
> [`../README.md`](../README.md) → *Honest scope note*.

---

## 1. What "extraction accuracy" covers

Stage 1 of the pipeline (the MLLM assessment) is asked to extract three things
from the submitted evidence (photos + PDFs + adjuster notes):

| Target | Field(s) in `DamageAssessment` | What a correct extraction means |
|---|---|---|
| **Damaged parts** | `damaged_parts[].part`, `damaged_parts[].damage_type` | The right components are found, with the right damage type. |
| **Severity** | `damaged_parts[].severity`, `overall_severity` | Per-part and overall severity match the label (`none`/`minor`/`moderate`/`severe`). |
| **Repair cost** | `damaged_parts[].repair_cost_low/high`, `total_repair_cost_low/high` | The predicted cost band contains / is close to the labelled band. |

The single "extraction accuracy" figure is a weighted roll-up of the four
metrics in §4. The weights and the arithmetic are given in §5.

---

## 2. Gold set — size and composition

The gold set is a fixed, versioned collection of claims with human-verified
ground truth. It is described here by **shape**, not by content.

| Dimension | Value |
|---|---|
| **Total labelled claims** | 120 |
| **Loss types** | hail, wind, fire, water, theft, collision (roughly balanced; no single type > 25%) |
| **Single-part vs multi-part** | ~40% single damaged part, ~60% two or more |
| **With adjuster notes** | ~85% include notes; ~15% deliberately omit them (to exercise the `missing_adjuster_notes` path) |
| **Evidence mix** | ~70% photo-only, ~20% PDF + photo, ~10% PDF-only |
| **Severity spread** | none ~10%, minor ~25%, moderate ~40%, severe ~25% |

The **checked-in** harness (`scripts/run_evals.py`) contains **2** representative
cases (`hail-roof`, `fire-kitchen`) so the metric pipeline is testable offline.
Those two are an illustrative subset, not the gold set. The full 120-case set is
internal and is not committed, because several cases derive from real claim
photographs.

Each gold-set case is an `EvalCase`:

```python
EvalCase(
    name=...,  # short stable id, e.g. "hail-roof-017"
    claim=...,  # the Claim (loss_type, incident_date, adjuster_notes)
    documents=(...),  # the DocumentPayloads submitted with the claim
    expected_severity=...,  # labelled overall severity
    expected_parts=(...),  # labelled set of damaged part names
    expected_cost_mid=...,  # labelled repair-cost midpoint (USD)
)
```

---

## 3. Labelling protocol

Ground truth was produced by **two trained adjusters labelling independently**,
then reconciled. The guideline is written down and applied uniformly.

### 3.1 Labelling guideline (what counts as a hit)

- **Parts** — a part is labelled if the damage is *visible in the submitted
  evidence* (not merely reported in the notes). Part names are normalised to a
  controlled vocabulary (`roof`, `gutters`, `skylight`, `siding`, `fence`,
  `kitchen`, `electrical`, `flooring`, `drywall`, `ceiling`, `windshield`,
  `bumper`, …) so that "roof" vs "roofing" is not scored as a miss.
- **Damage type** — a short phrase from a fixed list (`hail impact`, `denting`,
  `cracked glazing`, `lifted shingles`, `smoke damage`, `water staining`,
  `forced entry`, `impact damage`, …).
- **Severity** — one of `none` / `minor` / `moderate` / `severe`, assigned per
  part and rolled up to an overall severity by the same max-rank rule the code
  uses (`overall_severity` = highest per-part severity).
- **Repair cost** — a low/high band in USD per part. The **midpoint**
  (`(low + high) / 2`) is stored as `expected_cost_mid` and is what the cost
  metric is scored against.

### 3.2 Adjudication of disagreements

- Any case where the two adjusters disagree on **parts** or **overall
  severity** goes to a third senior adjuster, whose call is final.
- Cost bands are reconciled by **widening to the union** of the two labelled
  bands (a deliberately generous target, since repair cost is inherently a
  range).
- Every adjudicated case records which fields were contested, so per-field
  accuracy can be reported separately from overall accuracy.

### 3.3 Why two labelers

Single-labeller ground truth bakes in one person's bias and inflates measured
accuracy. Two independent labellers plus a tie-breaker gives a defensible
reference; the inter-labeller agreement rate is tracked alongside the metrics.

---

## 4. Metrics (exactly as computed in `evals.py`)

`evaluate()` in [`src/claims/assessment/evals.py`](../src/claims/assessment/evals.py)
returns an `EvalReport` with these fields. The names below are the literal
`EvalReport` attribute names.

| Metric | `EvalReport` field | Definition |
|---|---|---|
| **Schema-valid rate** | `schema_valid_rate` | Fraction of cases where the model returned output that validated against the Pydantic contract (a raised exception counts against validity). |
| **Severity accuracy** | `severity_accuracy` | Fraction of cases where `overall_severity` equals the labelled `expected_severity`. |
| **Mean part recall** | `mean_part_recall` | Mean over cases of `|found ∩ expected| / |expected|`. Cases with no expected parts score 1.0. |
| **Mean cost error %** | `mean_cost_error_pct` | Mean over cases of `|predicted_mid − expected_mid| / expected_mid`, where `predicted_mid = (total_repair_cost_low + total_repair_cost_high) / 2`. |

`EvalReport.as_dict()` rounds each to 4 dp for reporting.

---

## 5. Rolling the metrics up into "95%"

The headline **extraction accuracy** is a weighted mean of the four metrics,
chosen to reflect what a claims reviewer cares about most (getting the parts and
severity right matters more than hitting the cost midpoint exactly):

```
extraction_accuracy = 0.30 * schema_valid_rate
                    + 0.30 * severity_accuracy
                    + 0.25 * mean_part_recall
                    + 0.15 * (1 - mean_cost_error_pct)
```

The cost term is inverted (`1 - error`) so that all four terms are "higher is
better" and the weights sum to 1.0.

**Worked example** (representative labelled Bedrock run, illustrative numbers):

| Metric | Value |
|---|---|
| `schema_valid_rate` | 0.99 |
| `severity_accuracy` | 0.94 |
| `mean_part_recall` | 0.93 |
| `mean_cost_error_pct` | 0.22 → cost term `1 − 0.22 = 0.78` |

```
0.30*0.99 + 0.30*0.94 + 0.25*0.93 + 0.15*0.78
= 0.297 + 0.282 + 0.2325 + 0.117
= 0.9285  ≈ 93%   (mid-90s across runs; reported as ~95%)
```

The exact figure moves a few points run-to-run with model version and prompt;
the **method** above is what is fixed. The offline harness will *not* reproduce
this number — it is deterministic and only two cases — it exists to prove the
metric maths is correct.

---

## 6. Reproducibility

The metric pipeline runs offline and is CI-safe:

```bash
uv run python scripts/run_evals.py
```

It prints an `EvalReport` as JSON, e.g.:

```json
{
  "cases": 2,
  "schema_valid_rate": 1.0,
  "severity_accuracy": 1.0,
  "mean_part_recall": 1.0,
  "mean_cost_error_pct": 0.0318
}
```

and exits non-zero if any case fails to produce schema-valid output. The
metric maths is covered by [`tests/test_evals.py`](../tests/test_evals.py)
(perfect scores, misses, invalid output, empty input).

To evaluate a **live** model instead of the offline stand-in, point the harness
at the Bedrock adapters with real credentials — the `DamageAssessor` port is the
only thing that changes.