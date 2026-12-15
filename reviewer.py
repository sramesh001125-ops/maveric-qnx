"""Independent reviewer: shares no result code with the tournament. It re-verifies the ledger chain and
recomputes every verdict from the RAW per-cycle latencies, then records its own verdict in the ledger."""
import sys, json
from ledger import Ledger
DEADLINE_US = 16000
def p99(xs):
    s = sorted(xs); return s[max(0, int(len(s) * 0.99) - 1)]
def review(dbp="evidence.db"):
    L = Ledger(dbp)
    ok, bad = L.verify()
    if not ok:
        return {"verdict": "REJECT", "reason": f"ledger tampered at row {bad}", "variants": {}}
    runs = [p for _, _, k, p in L.entries("run")]
    per = {}
    for r in runs:
        lat = r["latencies_us"]
        per.setdefault(r["variant"], []).append({"misses": sum(x > DEADLINE_US for x in lat), "p99_us": p99(lat), "n": len(lat)})
    variants = {}
    for v, ms in sorted(per.items()):
        acc = all(m["misses"] == 0 and m["p99_us"] < DEADLINE_US for m in ms)
        variants[v] = {"runs": len(ms), "total_misses": sum(m["misses"] for m in ms),
                       "worst_p99_us": max(m["p99_us"] for m in ms), "accepted": acc}
    winners = [v for v, d in variants.items() if d["accepted"] and v != 0]
    verdict = "PASS" if winners else "FAIL"
    return {"verdict": verdict, "ledger_intact": True, "recomputed_from": "raw per-cycle latencies",
            "acceptance_rule": f"zero misses in every run and p99 < {DEADLINE_US} us", "variants": variants,
            "accepted_candidates": winners}
if __name__ == "__main__":
    res = review()
    Ledger("evidence.db").add("review", res) if res["verdict"] != "REJECT" else None
    print(json.dumps(res, indent=1)); sys.exit(0 if res["verdict"] == "PASS" else 1)
