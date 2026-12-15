"""QNX adapter: runs the target inside a QNX 8.0 QEMU guest over ssh, returns raw per-cycle latencies."""
import subprocess, json, os
IP = os.environ.get("MAVERIC_GUEST_IP", "172.31.1.94")
KEY = os.path.expanduser(os.environ.get("MAVERIC_SSH_KEY", "~/.ssh/qnx_key"))
SSH = ["ssh", "-i", KEY, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "ConnectTimeout=5", "-o", "LogLevel=ERROR"]
def boot():
    out = subprocess.run(SSH + [f"root@{IP}", "uname -sr"], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError("QNX guest not reachable: start it with mkqnximage --run")
    print("target:", out.stdout.strip(), "at", IP)
    return IP, out.stdout.strip()
def run_target(variant, seed, cycles, ip):
    out = subprocess.run(SSH + [f"root@{ip}", f"/data/deadline_demo {seed} {cycles} {variant}"],
                         capture_output=True, text=True, timeout=300).stdout
    rows = [json.loads(l) for l in out.splitlines() if l.startswith("{")]
    return {"variant": variant, "seed": seed, "latencies_us": [r["latency_us"] for r in rows]}
