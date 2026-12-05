"use strict";

const tbody = document.querySelector("#t tbody");
const detail = document.querySelector("#detail");
const msg = document.querySelector("#msg");

const STATUS_CLASS = {
  assessed: "s-assessed",
  failed: "s-failed",
  processing: "s-processing",
  needs_review: "s-review",
  approved: "s-assessed",
  denied: "s-failed",
  escalated: "s-review",
};

function usd(value) {
  if (value === null || value === undefined) return "-";
  return "$" + Number(value).toLocaleString("en-US", { maximumFractionDigits: 0 });
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

async function refresh() {
  const res = await fetch("/claims");
  if (!res.ok) return;
  const data = await res.json();
  tbody.innerHTML = "";
  for (const c of data.items) {
    const tr = document.createElement("tr");
    const cls = STATUS_CLASS[c.status] || "";
    tr.innerHTML = `
      <td>${esc(c.claim_number)}</td>
      <td>${esc(c.claimant_name)}</td>
      <td><span class="badge ${cls}">${esc(c.status)}</span></td>
      <td>${esc(c.fraud_risk ?? "-")}</td>
      <td><button type="button" data-id="${esc(c.id)}">Open</button></td>`;
    tr.querySelector("button").onclick = () => open(c.id);
    tbody.appendChild(tr);
  }
  if (!data.items.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted">No claims yet.</td></tr>`;
  }
}

async function open(id) {
  const res = await fetch(`/claims/${id}`);
  if (!res.ok) return;
  const c = await res.json();

  const rows = (c.findings || []).map((f) => `
    <tr><td>${esc(f.part)}</td><td>${esc(f.damage_type)}</td><td>${esc(f.severity)}</td>
        <td>${Number(f.confidence).toFixed(2)}</td>
        <td>${usd(f.repair_cost_low)}–${usd(f.repair_cost_high)}</td></tr>`).join("");

  const imgs = (c.images || []).map((i) => `
    <figure>
      <img src="/claims/${esc(id)}/images/${esc(i.id)}" alt="${esc(i.filename)}"
           loading="lazy" />
      <figcaption>${esc(i.filename)}</figcaption>
    </figure>`).join("");

  const signals = ((c.summary && c.summary.fraud_signals) || []).map((s) => `
    <li>[${esc(s.risk)}] ${esc(s.code)}: ${esc(s.detail)}</li>`).join("");

  detail.innerHTML = `
    <h2>${esc(c.claim_number)}</h2>
    <p class="muted">${esc(c.loss_type)} &middot; ${esc(c.incident_date)} &middot;
      policy ${esc(c.policy_number)} &middot; fraud ${esc(c.fraud_risk ?? "-")} &middot;
      estimate ${usd(c.estimated_cost_low)}–${usd(c.estimated_cost_high)}</p>
    <button type="button" id="proc">Run assessment</button>
    <h3 style="font-size:14px">Evidence</h3>
    <div class="grid">${imgs || '<p class="muted">No photos or PDFs.</p>'}</div>
    <h3 style="font-size:14px">Damaged parts</h3>
    <table>
      <thead><tr><th>Part</th><th>Damage</th><th>Severity</th><th>Conf</th><th>Repair estimate</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="5" class="muted">Not assessed yet.</td></tr>'}</tbody>
    </table>
    <h3 style="font-size:14px">Summary</h3>
    <pre>${esc(c.summary ? c.summary.summary_text : "not generated yet")}</pre>
    ${c.summary ? `<p class="muted">Recommendation ${esc(c.summary.recommendation)} &middot;
      decision confidence ${Number(c.summary.confidence).toFixed(2)} &middot;
      model ${esc(c.summary.model)}</p>
      <h3 style="font-size:14px">Fraud signals</h3>
      <ul class="muted">${signals || "<li>No fraud indicators.</li>"}</ul>
      <h3 style="font-size:14px">Reviewer report</h3>
      <pre>${esc(c.summary.reviewer_report)}</pre>` : ""}
    ${["needs_review", "assessed"].includes(c.status) ? `
      <h3 style="font-size:14px">Human review</h3>
      <input id="reviewer" placeholder="Adjuster name" />
      <div>
        <button type="button" data-decision="approve">Approve</button>
        <button type="button" data-decision="deny">Deny</button>
        <button type="button" data-decision="escalate">Escalate</button>
      </div>` : ""}
    ${c.reviewed_by ? `<p class="muted">Reviewed by ${esc(c.reviewed_by)}${c.review_notes ? ": " + esc(c.review_notes) : ""}</p>` : ""}`;

  const proc = document.querySelector("#proc");
  if (proc) {
    proc.onclick = async () => {
      proc.disabled = true;
      proc.textContent = "Processing…";
      await fetch(`/claims/${id}/process`, { method: "POST" });
      setTimeout(() => { open(id); refresh(); }, 1200);
    };
  }

  for (const button of document.querySelectorAll("[data-decision]")) {
    button.onclick = async () => {
      const reviewer = document.querySelector("#reviewer").value.trim();
      if (!reviewer) {
        msg.textContent = "Enter the reviewing adjuster's name first.";
        return;
      }
      button.disabled = true;
      const res = await fetch(`/claims/${id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision: button.dataset.decision, reviewer, notes: "" }),
      });
      if (!res.ok) {
        button.disabled = false;
        msg.textContent = "Review failed: " + (await res.text());
        return;
      }
      msg.textContent = `Claim ${c.claim_number} marked ${button.dataset.decision === "deny" ? "denied" : button.dataset.decision === "approve" ? "approved" : "escalated"}.`;
      open(id);
      refresh();
    };
  }
}

document.querySelector("#f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const fd = new FormData(form);
  msg.textContent = "Creating…";
  const res = await fetch("/claims", { method: "POST", body: fd });
  if (!res.ok) {
    msg.textContent = "Create failed: " + (await res.text());
    return;
  }
  const created = await res.json();
  msg.textContent = `Created ${created.claim_number}. Run its assessment from the list.`;
  form.reset();
  refresh();
  open(created.id);
});

refresh();
setInterval(refresh, 5000);