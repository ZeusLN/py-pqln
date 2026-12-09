#!/usr/bin/env python3
"""On SHRINCSnet: pay both ways over one channel, have bob broadcast his revoked
commitment 2, wait for alice's penalty; then, if given, wait for a force-closed
channel's to_local sweep.
Usage: tools/live_breach.py <breach channel id> [<force-closed channel id>]"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pqln.cli import call  # noqa: E402

A, B = 39736, 39746
br = sys.argv[1]
fc = sys.argv[2] if len(sys.argv) > 2 else None


def chan(port, cid):
    return [c for c in call(port, "listchannels") if c["channel_id"].startswith(cid)][0]


def wait(pred, what, timeout=3600):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return
        time.sleep(10)
    raise SystemExit(f"timeout: {what}")


def pay(payer, payee, msat):
    call(payer, "pay", call(payee, "invoice", msat)["invoice"], br)


for _ in range(30):
    if call(A, "getinfo")["peers"]:
        break
    try:
        call(A, "connect", "127.0.0.1", 39745)
    except Exception:
        time.sleep(1)
pay(A, B, 800_000_000)   # bob's commitment 2 pays bob 800k
pay(B, A, 300_000_000)   # bob's commitment 4 pays bob 500k; 2 is revoked
assert chan(B, br)["local_n"] == 4
r = call(B, "cheat", br, 2)
print(f"bob broadcast REVOKED commitment 2: {r['txid']}", flush=True)
wait(lambda: chan(A, br)["penalty_txid"], "penalty")
print(f"alice penalty: {chan(A, br)['penalty_txid']}", flush=True)
if fc:
    wait(lambda: any(j["done"] and j["kind"] == "local_delayed" for j in chan(A, fc)["jobs"]), "to_local sweep")
    j = [j for j in chan(A, fc)["jobs"] if j["kind"] == "local_delayed"][0]
    print(f"alice to_local sweep after CSV: {j['txid']}", flush=True)
print("DONE", flush=True)
