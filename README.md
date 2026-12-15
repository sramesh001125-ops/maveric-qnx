# MAVERIC-QNX: Failure Foresight and Verified Correction

A host tool that tests competing fixes for a real-time deadline bug **on QNX 8.0** and accepts a fix only on evidence.
Each candidate fix runs N times under identical recorded conditions (seed). Acceptance is distribution-based
(deadline misses, p99 latency), not a single pass. An independent reviewer recomputes every verdict from the raw
per-cycle latencies. Everything is written to a hash-chained SQLite ledger. Two human approval gates guard release;
nothing is deployed automatically.

## QNX details
- QNX version: **QNX SDP 8.0** (QNX Everywhere non-commercial licence); guest image reports `QNX 8.0.0 x86_64`
- Target: **QEMU virtual machine, x86_64**, built with `mkqnximage --type=qemu --arch=x86_64`
- Toolchain: **qcc, variant `gcc_ntox86_64`** (`qcc -Vgcc_ntox86_64 -O2 -o deadline_demo deadline_demo.c`)
- QNX features used: SCHED_FIFO real-time scheduling, priority-inheritance mutexes (`PTHREAD_PRIO_INHERIT`), QNX pulses (`MsgSendPulse`/`MsgReceive`) for a lock-free logger hand-off (candidate 4),
  `clock_nanosleep` on `CLOCK_MONOTONIC`, QNX ssh for host-to-target control

## What is in the repo
| File | Role |
|---|---|
| `deadline_demo.c` | Target: 50 Hz control loop with a seeded 20 ms deadline bug and 4 candidate fixes |
| `tournament.py` | Runs every candidate N times on the QNX guest; records raw evidence |
| `qnx_adapter.py` | Drives the QNX QEMU guest over ssh |
| `ledger.py` | Hash-chained SQLite evidence ledger, tamper-evident |
| `reviewer.py` | Independent reviewer; recomputes from raw latencies |
| `gates.py` | Two human approval gates; no auto-deploy |
| `report.py` | Evidence report (Markdown) |

## Build and run
```
source ~/qnx800/qnxsdp-env.sh
qcc -Vgcc_ntox86_64 -O2 -o deadline_demo deadline_demo.c      # builds a QNX 8.0 binary
mkqnximage --type=qemu --arch=x86_64 --hostname=maveric --build
mkqnximage --run                                              # boots the QNX 8.0 guest
scp deadline_demo root@<guest-ip>:/data/deadline_demo
python3 tournament.py        # runs all candidates on QNX
python3 reviewer.py          # independent verdict
python3 gates.py 1 2 "Your Name"   # human gate 1 (type APPROVE)
python3 gates.py 2 2 "Your Name"   # human gate 2
python3 report.py
```
Set `MAVERIC_GUEST_IP` and `MAVERIC_SSH_KEY` if your guest address or key differ. `MAVERIC_TARGET=linux` runs a local dev build for quick checks only.

## Result on QNX 8.0 (QEMU)
The original code misses its 20 ms deadline repeatedly; the textbook priority-inheritance fix **also fails**
because the logger holds the lock for up to 28 ms; a short critical section and a lock-free snapshot pass with zero misses.

## Licence
MIT, see `LICENSE`.
