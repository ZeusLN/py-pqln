# SHRINCSnet Live Results

On-chain experiment logs from running `py-pqln` on [SHRINCSnet](https://shrincsnet.com)
(explorer: https://mempool.shrincsnet.com). Each run has its own dated log with confirmed block
heights, transaction sizes, witness details, and explorer links.

| Date | Proposal | Summary | Log |
|---|---|---|---|
| 2026-12-09 | Dual-Leaf P2MR (`0xc2` / `0xc4`) | First P2MR channel, fully post-quantum channel (still open), force close + CSV-6 sweep, and P2MR-funded breach + penalty (`528 vB`) | [2026-12-09-dual-leaf-p2mr.md](2026-12-09-dual-leaf-p2mr.md) |
| 2026-12-12 | Hashcover P2MR (`0xc0` `OP_CHECKSHRINCS*`) | 4 fully post-quantum single-leaf `0xc0` channels: open channel, cooperative close (`495 vB`), force close + both sweeps (`274 vB` / `283 vB`), and breach + 2-input penalty (`519 vB`) | [2026-12-12-hashcover.md](2026-12-12-hashcover.md) |
| 2026-12-12 | Hashcover P2MR Hybrid (`0xc0` SHRINCS + secp256k1) | 4 single-leaf `0xc0` script-hybrid channels (both BIP 340 + SHRINCS on every spend): open channel, coop close (`545 vB`), force close + both sweeps (`299 vB` / `308 vB`), and same-block penalty (`569 vB`) | [2026-12-12-hashcover-hybrid.md](2026-12-12-hashcover-hybrid.md) |
| 2026-12-12 | Hashcover MuSig2 + SHRINCS (`0xc0`) + Live HTLCs | BIP 327 MuSig2 coop close (`520 vB`), same-block penalty (`569 vB`), live **HTLC-success** (`503 vB`) + sweep, and live **HTLC-timeout** (`493 vB`) + sweep | [2026-12-12-hashcover-musig2.md](2026-12-12-hashcover-musig2.md) |
| 2026-12-12 | Dual-Leaf Chained Hybrids (`0xc2` `0x03` & `0x07`) | Live `0x03` SHRINCS+P-521 (`604 vB` coop, `628 vB` penalty) and `0x07` 3-way hybrid (`652 vB` coop, `676 vB` penalty) | [2026-12-12-dual-leaf-hybrids.md](2026-12-12-dual-leaf-hybrids.md) |
| 2026-12-12 | Zero-Fee TRUC (v3) + P2A + Stateless 5,777 B SHRINCS | Zero-fee v3 commitment signed with 5,777 B stateless SHRINCS (`1,788 vB`) + v3 P2A CPFP (`315 vB`) via `submitpackage` + sweeps, plus TRUC HTLC-success (`478 vB`) and HTLC-timeout (`468 vB`) | [2026-12-12-truc-p2a-stateless.md](2026-12-12-truc-p2a-stateless.md) |
| 2026-12-14 | Channel Splicing (All 6 Proposals + ECC `0xc4` + TRUC v3) | Live splice-in & splice-out with per-splice funding key rotation across all 6 proposals (`716`-`955 vB` splice-in, `495`-`652 vB` splice-out, `248 vB` Dual-Leaf `0xc4` ECC splice-out), plus post-splice stateless TRUC v3 force close + CPFP + sweeps | [2026-12-14-splicing.md](2026-12-14-splicing.md) |

## Reproducing Locally

Run the regtest suites or size comparison tool against `shrincsnet/bitcoin-dev` (`52785a9` or later):

    python3 tests/e2e_regtest.py --pq-wallet
    python3 tests/e2e_hashcover_regtest.py --pq-wallet
    python3 tests/e2e_hashcover_hybrid_regtest.py --pq-wallet
    python3 tests/e2e_advanced_regtest.py
    python3 tests/e2e_splice_regtest.py
    python3 tools/compare_proposals.py

See [../docs/proposals-and-curves.md](../docs/proposals-and-curves.md) and
[../docs/signature-sizes.md](../docs/signature-sizes.md) for the full comparison tables.
