# py-pqln

A prototype post-quantum Lightning channel using **SHRINCS** (stateful hash-based signatures) over
**Pay-to-Merkle-Root** (P2MR, witness v2) outputs. It supports both post-quantum soft-fork
proposals running side by side on [SHRINCSnet](https://shrincsnet.com) and on local regtest:

- **Delving Bitcoin design** (`--proposal delving`, default; active from height 1 on SHRINCSnet):
  P2MR leaf versions `0xc2` (PQC typed SHRINCS keys) and `0xc4` (ECC P-521, disabled by the
  Tripwire), scripts in [pqln/scripts.py](pqln/scripts.py).
- **HashCover** (`--proposal hashcover`; active from height 1850 on SHRINCSnet):
  P2MR leaf version `0xc0` (BIP 342 tapscript with `OP_CHECKSHRINCS` / `OP_CHECKSHRINCSVERIFY`,
  bare 48-byte keys, `SIGHASH_DEFAULT`, single-leaf control blocks `0xc1`), scripts in
  [pqln/scripts_hashcover.py](pqln/scripts_hashcover.py).
- **HashCover SHRINCS + secp256k1 hybrid** (`--proposal hashcover-hybrid`):
  Same `0xc0` P2MR single-leaf trees, requiring both a BIP 340 secp256k1 signature
  (`OP_CHECKSIGVERIFY`) and a SHRINCS signature (`OP_CHECKSHRINCS*`) on every spend, scripts in
  [pqln/scripts_hashcover_hybrid.py](pqln/scripts_hashcover_hybrid.py).

Poon-Dryja channels with BOLT 2 style messages and BOLT 3 style transactions, adapted for SHRINCS
and P2MR. Does not interoperate with BOLT implementations. Test coins only; do not use with real
funds.

## Requirements

- [shrincsnet/bitcoin-dev](https://github.com/shrincsnet/bitcoin-dev) branch
  `26-12-08-p2mr-shrincs-p521` (commit `52785a9` or later for HashCover), built with the wallet.
  Set `PQLN_BITCOIN_DEV` to the checkout (default `~/Repos/shrincsnet/bitcoin-dev`).
- Python 3.11+ (standard library only; imports P2MR/SHRINCS/P-521 from `bitcoin-dev`'s functional
  test framework).

## Test

Each proposal has its own regtest end-to-end test script (~90-110 s each, running cooperative
close, force close + sweeps, revoked commitment + penalty, and held HTLC + HTLC-success):

```sh
# Delving P2MR (0xc2 / 0xc4)
python3 tests/e2e_regtest.py
python3 tests/e2e_regtest.py --pq-wallet

# HashCover P2MR (0xc0 OP_CHECKSHRINCS*, single-leaf funding / to_remote / wallet)
python3 tests/e2e_hashcover_regtest.py
python3 tests/e2e_hashcover_regtest.py --pq-wallet

# HashCover P2MR SHRINCS + secp256k1 script hybrid (0xc0, both sigs on every spend)
python3 tests/e2e_hashcover_hybrid_regtest.py
python3 tests/e2e_hashcover_hybrid_regtest.py --pq-wallet

# Reproduce exact vsize comparison tables across proposals and curves
python3 tools/compare_proposals.py
```

With `--pq-wallet`, channels are funded from the node's P2MR wallet and all closes and sweeps pay
back to P2MR, with zero secp256k1 signatures anywhere.

## Run on SHRINCSnet

```sh
python3 -m pqln.node --datadir ln/alice --network signet --proposal hashcover --pq-wallet \
    --bitcoin-datadir <bitcoind datadir> --rpcport 38432 --wallet alice \
    --peer-port 39735 --control-port 39736 --feerate 3
python3 -m pqln.cli --control 39736 connect 127.0.0.1 39745
python3 -m pqln.cli --control 39736 open <peer node_id> 10000000
python3 -m pqln.cli --control 39746 invoice 100000000        # msat
python3 -m pqln.cli --control 39736 pay <invoice> [channel_id]
python3 -m pqln.cli --control 39736 close <channel_id> pqc   # or forceclose
```

Use `--proposal delving` (default), `--proposal hashcover`, or `--proposal hashcover-hybrid`.

## Measured Sizes (`--pq-wallet`, Depth-8 SHRINCS)

| Transaction | Delving `0xc2` SHRINCS | HashCover `0xc0` SHRINCS | HashCover `0xc0` SHRINCS + secp256k1 |
|---|---:|---:|---:|
| Funding (1 P2MR input, 2 outputs) | 326 vB | 317 vB | 342 vB |
| Commitment (2 balance outputs) | 504 vB | 495 vB | 545 vB |
| Cooperative close | 504 vB | 495 vB | 545 vB |
| HTLC-success | 479 vB | 478 vB | 528 vB |
| `to_local` CSV sweep | 283 vB | 283 vB | 308 vB |
| `to_remote` sweep | 283 vB | 274 vB | 299 vB |
| Penalty (2 inputs) | 528 vB | 519 vB | 569 vB |

## Live SHRINCSnet Results

Full transaction logs, heights, sizes, and explorer links live in [results/](results/README.md):

| Run | Proposal | Highlights | Full Log |
|---|---|---|---|
| 2026-12-09 | Delving (`0xc2`/`0xc4`) | Open PQ channel (`34ac3169...`), force close + CSV-6 sweep (`283 vB`), PQ breach penalty (`528 vB`) | [results/2026-12-09-delving-p2mr.md](results/2026-12-09-delving-p2mr.md) |
| 2026-12-12 | HashCover (`0xc0`) | Open PQ channel (`cf70a68b...`), single-leaf coop close (`495 vB`), force close + both sweeps (`274 vB` / `283 vB`), same-block breach penalty (`519 vB`) | [results/2026-12-12-hashcover.md](results/2026-12-12-hashcover.md) |
| 2026-12-12 | HashCover Hybrid (`0xc0` SHRINCS + secp256k1) | Open hybrid channel (`87c3d55f...`), coop close (`545 vB`), force close + both sweeps (`299 vB` / `308 vB`), same-block breach penalty (`569 vB`) | [results/2026-12-12-hashcover-hybrid.md](results/2026-12-12-hashcover-hybrid.md) |

## Documentation

- [docs/design.md](docs/design.md): channel outputs, scripts, funding, revocation, SHRINCS state, and fees
- [docs/proposals-and-curves.md](docs/proposals-and-curves.md): side-by-side proposal and curve comparison matrices (Delving, HashCover P2MR, HashCover Taproot, hybrids, MuSig2, BOLT 3)
- [docs/signature-sizes.md](docs/signature-sizes.md): raw signature sizes, SHRINCS length formula and tree shapes, witness discount, BOLT HTLC limits, and consensus/relay bounds
- [docs/hybrid-keys.md](docs/hybrid-keys.md): Delving chained hybrids (`0x03`, `0x07`) and HashCover script hybrids
- [results/README.md](results/README.md): index of live SHRINCSnet experiment runs

## Not Done

- Single-address P2MR wallet (`--pq-wallet`), confirmed coins only, no standalone send command.
- No `channel_reestablish`; serialized updates only (crossing proposals fail the round).
- Plain TCP JSON transport (needs a PQ KEM such as ML-KEM to replace BOLT 8 ECDH).
- No gossip, routing, BOLT 11 invoices, `update_fee`, dust exposure limits, or reserve.
- Unreviewed reference cryptography from `bitcoin-dev`'s test framework.

## License

MIT. See [LICENSE](LICENSE).
