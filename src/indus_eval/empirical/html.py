"""Deterministic, zero-CDN, single-file Kaphtor-grade audit_card.html explorer."""

from __future__ import annotations

import html
import json
from typing import Any


def render_audit_html(
    card: dict[str, Any],
    license_manifest: dict[str, Any],
    sign_evidence: list[dict[str, Any]],
) -> str:
    """Render a self-contained (<500 KB), zero-CDN interactive HTML referee explorer."""
    payload = json.dumps(
        {
            "corpora": license_manifest.get("corpora", []),
            "empirical": card.get("empirical", {}),
            "horizon": card.get("horizon", []),
            "synthetic_controls": card.get("synthetic_controls", {}),
            "attacks": card.get("attacks", {}),
            "signs": sign_evidence[:250],
        },
        ensure_ascii=False,
        sort_keys=True,
    ).replace("</", "<\\/")

    title = html.escape("Indus Evaluation Harness — Ratchet 3B Empirical Referee Explorer")
    bundle_scope = html.escape(str(card.get("scope", "")))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  :root {{
    --bg:#0f172a; --card:#1e293b; --ink:#e2e8f0;
    --muted:#94a3b8; --line:#334155;
  }}
  body {{
    font-family: system-ui, -apple-system, sans-serif;
    background:var(--bg); color:var(--ink);
    margin:0; padding:24px; line-height:1.45;
  }}
  h1,h2 {{ margin:0 0 12px; font-weight:600; }}
  .note {{
    background:#172554; border:1px solid #1d4ed8;
    padding:12px 16px; border-radius:8px; margin-bottom:20px; font-size:14px;
  }}
  .panel {{
    background:var(--card); border:1px solid var(--line);
    border-radius:10px; padding:18px; margin-bottom:20px;
  }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th,td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--muted); font-weight:600; }}
  .badge {{
    display:inline-block; padding:2px 8px; border-radius:999px;
    font-size:11px; font-weight:600;
  }}
  .supported,.ingested {{ background:#14532d; color:#86efac; }}
  .unsupported {{ background:#7f1d1d; color:#fca5a5; }}
  .inconclusive,.preflight_blocked {{ background:#78350f; color:#fde68a; }}
  input {{
    background:#0f172a; color:var(--ink); border:1px solid var(--line);
    padding:7px 10px; border-radius:6px; width:260px; margin-bottom:10px;
  }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="note">
  <strong>Referee Scope:</strong> {bundle_scope} |
  Zero-CDN, offline deterministic bundle.
  Pre-registered neutral referee vs. self-graded proponent pipelines.
</div>

<div class="panel">
  <h2>1. Per-Dataset License &amp; Provenance Datasheet</h2>
  <table id="lic-tbl">
    <thead>
      <tr>
        <th>Corpus</th><th>Typology</th><th>SPDX</th>
        <th>Pinned SHA</th><th>Files</th><th>Status</th>
      </tr>
    </thead>
    <tbody></tbody>
  </table>
</div>

<div class="panel">
  <h2>2. Multi-Script Empirical &amp; Negative-Control Margin View</h2>
  <table id="res-tbl">
    <thead>
      <tr>
        <th>Case / Corpus</th><th>Role</th><th>Verdict</th>
        <th>Effect (bits/tok)</th><th>95% BCa</th><th>Order Adv</th>
        <th>E-value</th><th>Vocab / OOV</th>
      </tr>
    </thead>
    <tbody></tbody>
  </table>
</div>

<div class="panel">
  <h2>3. Filterable Per-Sign Evidence Inspector</h2>
  <input id="sign-filter" type="search" placeholder="Filter by corpus or sign...">
  <table id="sign-tbl">
    <thead>
      <tr>
        <th>Case</th><th>Sign / Token</th><th>Groups</th>
        <th>Mean Advantage</th><th>Abstention</th>
      </tr>
    </thead>
    <tbody></tbody>
  </table>
</div>

<script>
const DATA = {payload};
const esc = s => String(s ?? "").replace(
  /[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c])
);
const fmt = v => v == null ? "—" : (typeof v === "number" ? v.toFixed(4) : esc(v));

const licBody = document.querySelector("#lic-tbl tbody");
for (const c of DATA.corpora) {{
  const sha = esc((c.pinned_sha || "").slice(0, 12));
  const st = esc(c.status);
  licBody.innerHTML +=
    `<tr><td>${{esc(c.corpus_id)}}</td><td>${{esc(c.typology)}}</td>` +
    `<td>${{esc(c.spdx)}}</td><td><code>${{sha}}</code></td>` +
    `<td>${{c.file_count ?? 0}}</td>` +
    `<td><span class="badge ${{st}}">${{st}}</span></td></tr>`;
}}

const resBody = document.querySelector("#res-tbl tbody");
const rows = [];
for (const [k, v] of Object.entries(DATA.empirical)) rows.push([k, v]);
for (const [k, v] of Object.entries(DATA.synthetic_controls)) rows.push(["synthetic:" + k, v]);
for (const [name, v] of rows) {{
  const bca = v.bca
    ? `[${{v.bca[0].toFixed(3)}}, ${{v.bca[1].toFixed(3)}}]`
    : (v.bca_reason || "null");
  const voc = v.vocab_size != null
    ? `${{v.vocab_size}} (${{(v.oov_rate * 100).toFixed(1)}}% OOV)`
    : "32 (synthetic)";
  const eVal = v.e != null ? (v.e > 1e6 ? v.e.toExponential(2) : v.e.toFixed(2)) : "—";
  const st = esc(v.status);
  resBody.innerHTML +=
    `<tr><td>${{esc(name)}}</td>` +
    `<td>${{esc(v.calibration_role || "synthetic_control")}}</td>` +
    `<td><span class="badge ${{st}}">${{st}}</span></td>` +
    `<td>${{fmt(v.effect)}}</td><td>${{esc(bca)}}</td>` +
    `<td>${{fmt(v.order_advantage)}}</td><td>${{esc(eVal)}}</td>` +
    `<td>${{esc(voc)}}</td></tr>`;
}}

const signBody = document.querySelector("#sign-tbl tbody");
function renderSigns(q) {{
  const f = q.toLowerCase();
  signBody.innerHTML = DATA.signs.filter(
    s => !f || s.case.toLowerCase().includes(f) || String(s.sign).toLowerCase().includes(f)
  ).slice(0, 100).map(
    s => `<tr><td>${{esc(s.case)}}</td><td><code>${{esc(s.sign)}}</code></td>` +
         `<td>${{s.groups}}</td><td>${{fmt(s.mean_group_advantage)}}</td>` +
         `<td>${{esc(s.abstention_reason || "none")}}</td></tr>`
  ).join("");
}}
document.getElementById("sign-filter").addEventListener("input", e => renderSigns(e.target.value));
renderSigns("");
</script>
</body>
</html>
"""
