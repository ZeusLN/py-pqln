#!/usr/bin/env python3
"""On SHRINCSnet: open two more channels, pay over both, then force close one
(alice) and broadcast a revoked commitment on the other (bob). Prints each txid."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pqln.cli import call  # noqa: E402

A, B = 39736, 39746


def chan(port, cid):
    return [c for c in call(port, "listchannels") if c["channel_id"] == cid][0]


def wait(pred, what, timeout=3600):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return
        time.sleep(10)
    raise SystemExit(f"timeout: {what}")


def pay(payer, payee, msat, cid):
    inv = call(payee, "invoice", msat)["invoice"]
    call(payer, "pay", inv, cid)


bob = call(B, "getinfo")["node_id"]
fc = call(A, "open", bob, 2_000_000)
br = call(A, "open", bob, 2_000_000)
print(f"force-close channel funding {fc['funding_txid']}:{fc['funding_vout']}", flush=True)
print(f"breach channel funding {br['funding_txid']}:{br['funding_vout']}", flush=True)
for c in (fc, br):
    wait(lambda: chan(A, c["channel_id"])["state"] == "NORMAL" and chan(B, c["channel_id"])["state"] == "NORMAL", "NORMAL")
print("both NORMAL", flush=True)

pay(A, B, 500_000_000, fc["channel_id"])
r = call(A, "forceclose", fc["channel_id"])
print(f"alice force close: commitment {r['n']} {r['txid']}", flush=True)

pay(A, B, 800_000_000, br["channel_id"])   # bob's commitment 2: bob has 800k
pay(B, A, 300_000_000, br["channel_id"])   # bob's commitment 4: bob has 500k; 2 is revoked
r = call(B, "cheat", br["channel_id"], 2)
print(f"bob broadcast REVOKED commitment 2: {r['txid']}", flush=True)
wait(lambda: chan(A, br["channel_id"])["penalty_txid"], "penalty")
print(f"alice penalty: {chan(A, br['channel_id'])['penalty_txid']}", flush=True)

for kind, port in (("remote_to_us", B), ("local_delayed", A)):
    wait(lambda: any(j["done"] and j["kind"] == kind for j in chan(port, fc["channel_id"])["jobs"]), kind)
    j = [j for j in chan(port, fc["channel_id"])["jobs"] if j["kind"] == kind][0]
    print(f"{kind} sweep: {j['txid']}", flush=True)
print("DONE", flush=True)
