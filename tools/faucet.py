#!/usr/bin/env python3
"""Claim SHRINCSnet faucet coins: solve the sha256 proof of work, then POST the claim.

Usage: tools/faucet.py <address> [sats]
"""
import hashlib
import json
import sys
import urllib.request

FAUCET = "https://faucet.shrincsnet.com"


def leading_zero_bits(digest):
    n = int.from_bytes(digest, "big")
    return 256 - n.bit_length()


def main():
    address = sys.argv[1]
    sats = int(sys.argv[2]) if len(sys.argv) > 2 else None
    with urllib.request.urlopen(f"{FAUCET}/api/challenge") as r:
        ch = json.load(r)
    challenge, bits = ch["challenge"], ch["bits"]
    nonce = 0
    while leading_zero_bits(hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()) < bits:
        nonce += 1
    body = {"address": address, "challenge": challenge, "nonce": str(nonce)}
    if sats is not None:
        body["sats"] = sats
    req = urllib.request.Request(f"{FAUCET}/api/claim", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            print(r.read().decode())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()}")


if __name__ == "__main__":
    main()
