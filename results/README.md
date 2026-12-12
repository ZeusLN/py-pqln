# SHRINCSnet Live Results

On-chain experiment logs from running `py-pqln` on [SHRINCSnet](https://shrincsnet.com)
(explorer: https://mempool.shrincsnet.com). Each run has its own dated log with confirmed block
heights, transaction sizes, witness details, and explorer links.

| Date | Proposal | Summary | Log |
|---|---|---|---|
| 2026-12-09 | Delving P2MR (`0xc2` / `0xc4`) | First P2MR channel, fully post-quantum channel (still open), force close + CSV-6 sweep, and P2MR-funded breach + penalty (`528 vB`) | [2026-12-09-delving-p2mr.md](2026-12-09-delving-p2mr.md) |
| 2026-12-12 | HashCover P2MR (`0xc0` `OP_CHECKSHRINCS*`) | 4 fully post-quantum single-leaf `0xc0` channels: open channel, cooperative close (`495 vB`), force close + both sweeps (`274 vB` / `283 vB`), and breach + 2-input penalty (`519 vB`) | [2026-12-12-hashcover.md](2026-12-12-hashcover.md) |
| 2026-12-12 | HashCover P2MR Hybrid (`0xc0` SHRINCS + secp256k1) | 4 single-leaf `0xc0` script-hybrid channels (both BIP 340 + SHRINCS on every spend): open channel, coop close (`545 vB`), force close + both sweeps (`299 vB` / `308 vB`), and same-block penalty (`569 vB`) | [2026-12-12-hashcover-hybrid.md](2026-12-12-hashcover-hybrid.md) |

## Reproducing Locally

Run the regtest suites or size comparison tool against `shrincsnet/bitcoin-dev` (`52785a9` or later):

    python3 tests/e2e_regtest.py --pq-wallet
    python3 tests/e2e_hashcover_regtest.py --pq-wallet
    python3 tests/e2e_hashcover_hybrid_regtest.py --pq-wallet
    python3 tools/compare_proposals.py

See [../docs/proposals-and-curves.md](../docs/proposals-and-curves.md) and
[../docs/signature-sizes.md](../docs/signature-sizes.md) for the full comparison tables.
