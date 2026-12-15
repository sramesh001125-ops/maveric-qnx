"""MAVERIC-QNX tournament: run every candidate fix N times under identical seeded conditions,
record raw evidence in the ledger. Target: QNX 8.0 guest (default) or local Linux dev build
(MAVERIC_TARGET=linux). Acceptance is decided later by the independent reviewer."""
import os, sys, json, subprocess
from ledger import Ledger
SEEDS, REPEATS, CYCLES, VARIANTS = [42, 7], 2, 200, [0, 1, 2, 3, 4]
def get_runner():
    if os.environ.get("MAVERIC_TARGET") == "linux":
        def run(v, s, c):
            out = subprocess.run(["./deadline_demo", str(s), str(c), str(v)], capture_output=True, text=True, timeout=300).stdout
            rows = [json.loads(l) for l in out.splitlines() if l.startswith("{")]
            return {"variant": v, "seed": s, "latencies_us": [r["latency_us"] for r in rows]}
        return run, "linux-dev", "Linux (dev)"
    import qnx_adapter
    ip, osname = qnx_adapter.boot()
    return (lambda v, s, c: qnx_adapter.run_target(v, s, c, ip)), "qnx-8.0-qemu", osname
if __name__ == "__main__":
    dbp = "evidence.db"
    if os.path.exists(dbp): os.remove(dbp)
    L = Ledger(dbp)
    run, mode, osname = get_runner()
    L.add("tournament_start", {"seeds": SEEDS, "repeats": REPEATS, "cycles": CYCLES, "variants": VARIANTS,
                               "mode": mode, "target_os": osname, "deadline_us": 16000})
    for v in VARIANTS:
        for s in SEEDS:
            for r in range(REPEATS):
                m = run(v, s, CYCLES); m["repeat"] = r; L.add("run", m)
                lat = m["latencies_us"]
                print(f"variant {v} seed {s} rep {r}: {sum(x > 16000 for x in lat)} misses of {len(lat)}", flush=True)
    L.add("tournament_end", {"runs": len(VARIANTS) * len(SEEDS) * REPEATS})
    print("tournament recorded; ledger intact:", L.verify()[0], "| next: python3 reviewer.py")
