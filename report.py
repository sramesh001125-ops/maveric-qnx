"""Evidence report from the ledger (Markdown)."""
import json, datetime
from ledger import Ledger
L = Ledger("evidence.db"); ok, bad = L.verify()
start = (L.entries("tournament_start") or [(0, 0, 0, {})])[0][3]
rev = (L.entries("review") or [(0, 0, 0, None)])[-1][3]
o = [f"# MAVERIC-QNX evidence report", "",
     f"- Target: {start.get('target_os')} ({start.get('mode')})",
     f"- Seeds: {start.get('seeds')}, repeats {start.get('repeats')}, cycles {start.get('cycles')}",
     f"- Ledger intact: {ok}" + ("" if ok else f" (first bad row {bad})"), f"- Ledger head: {L.head()}", ""]
if rev:
    o += [f"## Independent reviewer: {rev['verdict']}", f"Rule: {rev['acceptance_rule']}. Recomputed from raw per-cycle latencies.", "",
          "| Candidate | Runs | Total misses | Worst p99 (us) | Accepted |", "|---|---|---|---|---|"]
    for v, d in rev["variants"].items():
        o.append(f"| {v} | {d['runs']} | {d['total_misses']} | {d['worst_p99_us']} | {'yes' if d['accepted'] else 'no'} |")
o += ["", "## Human approvals"]
g = [(k, p) for _, _, k, p in L.entries() if k in ("gate1", "gate2")]
o += [f"- {k}: candidate {p['candidate']} approved by {p['approver']}" for k, p in g] or ["- none recorded"]
open("evidence_report.md", "w").write("\n".join(o) + "\n"); print("\n".join(o))
