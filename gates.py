"""Two human approval gates. Nothing is deployed automatically: a gate records a named human decision in the ledger.
  gate 1: approve a reviewer-accepted candidate for release preparation
  gate 2: approve the release package (writes release/ notes only; applying the fix stays a human action)"""
import sys, os, json
from ledger import Ledger
def last(L, kind):
    e = L.entries(kind); return e[-1][3] if e else None
def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("1", "2"):
        sys.exit("usage: python3 gates.py <1|2> <candidate-variant> [approver name]")
    gate, cand = sys.argv[1], int(sys.argv[2]); who = " ".join(sys.argv[3:]) or "unnamed approver"
    L = Ledger("evidence.db")
    if not L.verify()[0]: sys.exit("REFUSED: ledger fails verification")
    rev = last(L, "review")
    if not rev or rev["verdict"] != "PASS" or cand not in rev["accepted_candidates"]:
        sys.exit(f"REFUSED: reviewer has not accepted candidate {cand}")
    if gate == "2" and not any(p["candidate"] == cand for _, _, _, p in L.entries("gate1")):
        sys.exit("REFUSED: gate 1 approval missing for this candidate")
    print(f"Gate {gate}: approve candidate {cand} as '{who}'? Type APPROVE to confirm: ", end="")
    if input().strip() != "APPROVE": sys.exit("not approved")
    L.add(f"gate{gate}", {"candidate": cand, "approver": who, "decision": "approved"})
    if gate == "2":
        os.makedirs("release", exist_ok=True)
        open(f"release/RELEASE_CANDIDATE_{cand}.md", "w").write(
            f"# Release candidate {cand}\nApproved at gate 1 and gate 2 by {who}.\n"
            f"Reviewer verdict: {rev['verdict']}. Evidence ledger head: {L.head()}\n"
            "No automatic deployment was performed. Applying the change is a human action.\n")
        print("release notes written to release/ (nothing deployed)")
    print("recorded in ledger")
main()
