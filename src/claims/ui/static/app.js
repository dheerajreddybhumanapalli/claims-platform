"use strict";

const tbody = document.querySelector("#t tbody");
const detail = document.querySelector("#detail");
const msg = document.querySelector("#msg");

const STATUS_CLASS = {
  assessed: "s-assessed",
  failed: "s-failed",
  processing: "s-processing",
};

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
      <td>${c.risk_score === null || c.risk_score === undefined ? "-" : c.risk_score}</td>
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

  const rows = (c.detections || []).map((d) => `
    <tr><td>${esc(d.label)}</td><td>${esc(d.severity)}</td>
        <td>${Number(d.confidence).toFixed(2)}</td><td class="muted">${esc(d.model)}</td></tr>`).join("");

  const imgs = (c.images || []).map((i) => `
    <figure>
      <img src="/claims/${esc(id)}/images/${esc(i.id)}" alt="${esc(i.filename)}"
           loading="lazy" />
      <figcaption>${esc(i.filename)}</figcaption>
    </figure>`).join("");

  detail.innerHTML = `
    <h2>${esc(c.claim_number)}</h2>
    <p class="muted">${esc(c.loss_type)} &middot; ${esc(c.incident_date)} &middot;
      policy ${esc(c.policy_number)} &middot; risk ${c.risk_score ?? "-"}</p>
    <button type="button" id="proc">Run assessment</button>
    <h3 style="font-size:14px">Photos</h3>
    <div class="grid">${imgs || '<p class="muted">No photos.</p>'}</div>
    <h3 style="font-size:14px">Detections</h3>
    <table>
      <thead><tr><th>Label</th><th>Severity</th><th>Conf</th><th>Model</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="4" class="muted">Not assessed yet.</td></tr>'}</tbody>
    </table>
    <h3 style="font-size:14px">Summary</h3>
    <pre>${esc(c.summary ? c.summary.summary_text : "not generated yet")}</pre>
    ${c.summary ? `<h3 style="font-size:14px">Reviewer report</h3>
      <pre>${esc(c.summary.reviewer_report)}</pre>` : ""}`;

  const proc = document.querySelector("#proc");
  if (proc) {
    proc.onclick = async () => {
      proc.disabled = true;
      proc.textContent = "Processing…";
      await fetch(`/claims/${id}/process`, { method: "POST" });
      setTimeout(() => { open(id); refresh(); }, 1200);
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