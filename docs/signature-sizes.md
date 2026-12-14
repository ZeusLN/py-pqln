# Signature Sizes

This document is the reference for signature sizes, public key sizes, witness weight, BOLT wire
limits, and consensus/relay bounds across the signature schemes and soft-fork proposals tested
by `py-pqln` on SHRINCSnet.

All on-chain transaction sizes below are measured from real `CTransaction` objects using
[tools/compare_proposals.py](../tools/compare_proposals.py).

## 1. Raw Signature and Key Sizes by Scheme and Proposal

| Proposal / Output | Scheme / Curve | Script Pubkey | Raw Sig | On-Stack Sig (as pushed) | Sighash Byte Rule |
|---|---|---:|---:|---:|---|
| BOLT 3 P2WSH (v0) | secp256k1 ECDSA (DER) | 33 B | 70-71 B | 71-72 B | Mandatory (+1 B) |
| Simple Taproot (v1) | secp256k1 BIP 340 Schnorr | 32 B | 64 B | 64 B (65 B explicit) | Optional (`SIGHASH_DEFAULT` = 64 B) |
| Simple Taproot (v1) | secp256k1 MuSig2 (2-of-2) | 32 B agg | 32 B partial / 64 B agg | 64 B total on chain | Optional (`SIGHASH_DEFAULT` = 64 B) |
| Dual-Leaf P2MR (`0xc4`) | P-521 Schnorr | 66 B | 132 B | 132 B (133 B explicit) | Optional (`pqln` pushes 133 B) |
| Dual-Leaf P2MR (`0xc4`) | P-521 + secp256k1 hybrid | 98 B | 196 B (64 + 132) | 196 B (197 B explicit) | Optional |
| Dual-Leaf P2MR (`0xc2`) | `0x01` SHRINCS alone (depth-8) | 49 B (1 + 48) | 660 B | **661 B** | **Mandatory (+1 B)** |
| Dual-Leaf P2MR (`0xc2`) | `0x03` SHRINCS + P-521 (depth-8) | 115 B (1 + 48 + 66) | 792 B (132 + 660) | **793 B** | **Mandatory (+1 B)** |
| Dual-Leaf P2MR (`0xc2`) | `0x07` SHRINCS + P-521 + secp256k1 (depth-8) | 147 B (1 + 48 + 66 + 32) | 856 B (64 + 132 + 660) | **857 B** | **Mandatory (+1 B)** |
| Hashcover P2MR (`0xc0`) / P2TR (`v1`) | SHRINCS alone (depth-8) | 48 B (bare) | 660 B | **660 B** (661 B explicit) | Optional (`SIGHASH_DEFAULT` = 660 B) |
| Hashcover P2MR (`0xc0`) / P2TR (`v1`) | SHRINCS + secp256k1 (script hybrid) | 80 B (32 + 48) | 724 B (64 + 660) | **724 B** (2 stack items) | Optional on both |
| Hashcover P2MR (`0xc0`) | SHRINCS + secp256k1 MuSig2 (2-of-2) | 32 B agg + 2 x 48 B | 660 B + 32 B partial / party | **1,384 B total** (64 + 2 x 660) | Optional on both |

Notes on hybrid concatenation:
- **Dual-Leaf `0xc2` (`0x03`, `0x07`) and `0xc4` (98 B):** Chained single witness item, weakest first (`secp256k1 || P-521 || SHRINCS || hash_type`). Each stronger scheme signs the sighash concatenated with all prior signature parts.
- **Hashcover `0xc0`:** Composed in tapscript as separate stack items (`<secp> OP_CHECKSIGVERIFY <shrincs> OP_CHECKSHRINCS`). Each opcode verifies independently against its own BIP 342 sighash (`key_version = 0x00` for secp256k1, `0x03` with context `"bitcoin/tapscript"` for SHRINCS).

## 2. SHRINCS Signature Size Formula and Tree Shapes

SHRINCS (BIP draft 0.2.0, `bitcoin/bips#2407`) combines a compact stateful FXMSS tree over
WOTS+C with a stateless SLH-DSA fallback under one 48-byte public key.

The first byte of every SHRINCS signature is the **indicator byte** (`0..255`), which uniquely
fixes the signature length:

- **Stateless (`indicator == 255`):** always **5,777 bytes** (`5,778` bytes with an explicit hash type byte).
- **Stateful (`indicator < 255`):** let `D = 255 - indicator` be the leaf depth (`1 <= D <= 255`). Then:

```text
size(D) = 1                   # indicator byte (leaf height = 255 - D)
        + 16                  # message randomizer R
        + ceil(min(D, 64)/8)  # leaf index bytes (1 to 8 bytes)
        + 2                   # WOTS+C grinding counter
        + 512                 # WOTS+C signature (32 chains x 16 bytes)
        + 16 * D              # FXMSS authentication path (D sibling hashes x 16 bytes)
```

Minimum stateful size is **548 bytes** (`D = 1`). Maximum stateful size is **4,619 bytes** (`D = 255`).

### Tree Shape Trade-offs

SHRINCS supports two FXMSS shapes in `shrincs_keygen(seed, bytes([shape, depth]))`:

1. **Balanced (`shape = 1`, `1 <= depth <= 64`):** `2^depth` leaves, **all at the exact same depth `D = depth`**. Every stateful signature has the exact same byte length, which keeps Lightning commitment fees deterministic. Key generation hashes all `2^depth` leaves up front (`O(2^depth)`).
2. **Unbalanced (`shape = 0`, `1 <= depth <= 255`):** `depth + 1` leaves (`counters 0..depth`). Counter `c < depth` sits at `D = c + 1` (growing by 16 bytes per counter, plus 1 index byte every 8 levels up to `D = 64`), and the final counter `c = depth` shares `D = depth` with `c = depth - 1`. Key generation is `O(depth)`, so early signatures are minimal while later ones grow steeply.

| Tree / Counter | Capacity (stateful) | Leaf depth `D` | Raw SHRINCS Sig | Dual-Leaf `0xc2` (`+1 B`) | Hashcover `0xc0` (default) |
|---|---:|---:|---:|---:|---:|
| Unbalanced `d=64`, ctr 0 | 65 (BDK default) | 1 | 548 B | 549 B | 548 B |
| Balanced `d=4` | 16 | 4 | 596 B | 597 B | 596 B |
| Balanced `d=6` | 64 | 6 | 628 B | 629 B | 628 B |
| **Balanced `d=8` (`py-pqln`)** | **256** | **8** | **660 B** | **661 B** | **660 B** |
| Balanced `d=10` | 1,024 | 10 | 693 B | 694 B | 693 B |
| Balanced `d=12` | 4,096 | 12 | 725 B | 726 B | 725 B |
| Balanced `d=16` | 65,536 | 16 | 789 B | 790 B | 789 B |
| Unbalanced `d=64`, ctr 63 or 64 | 65 (BDK max) | 64 | 1,563 B | 1,564 B | 1,563 B |
| Unbalanced `d=255`, ctr 64 | 256 | 65 | 1,579 B | 1,580 B | 1,579 B |
| Unbalanced `d=255`, ctr 128 | 256 | 129 | 2,603 B | 2,604 B | 2,603 B |
| Unbalanced `d=255`, ctr 254 or 255 | 256 (max stateful) | 255 | 4,619 B | 4,620 B | 4,619 B |
| Stateless fallback (`indicator = 255`) | Unlimited | - | 5,777 B | 5,778 B | 5,777 B |

`py-pqln` uses **balanced depth-8** (`bytes([1, 8])`, 256 signatures of 660 B) per key role so every commitment, HTLC, and sweep signature is constant-size without slow keygen.

## 3. On-Chain Witness Weight and Transaction Vsize Impact

Because signatures, leaf scripts, and control blocks live in the SegWit witness, every 4 witness bytes add **1 vB** (`ceil(weight / 4)`).

### Per-Signature Vsize Cost (Witness Discount = 1/4)

| Signature Type | Witness Bytes (incl. varint) | Vsize per Sig | Vsize per 2-of-2 Spend (2 sigs) |
|---|---:|---:|---:|
| secp256k1 BIP 340 (64 B) | 65 B | 16.25 vB | 32.5 vB (16.25 vB with MuSig2) |
| P-521 Schnorr (132 B) | 133 B | 33.25 vB | 66.5 vB |
| P-521 + secp256k1 (`0xc4`, 196 B) | 197 B | 49.25 vB | 98.5 vB |
| SHRINCS min stateful (548 B) | 551 B | 137.75 vB | 275.5 vB |
| SHRINCS depth-8 (660 B / 661 B) | 663 B / 664 B | 165.75 / 166.0 vB | 331.5 / 332.0 vB |
| Hashcover SHRINCS + secp256k1 (724 B) | 728 B | 182.0 vB | 364.0 vB (347.75 vB w/ MuSig2) |
| Dual-Leaf `0x03` SHRINCS + P-521 (793 B) | 796 B | 199.0 vB | 398.0 vB |
| Dual-Leaf `0x07` SHRINCS + P-521 + secp256k1 (857 B) | 860 B | 215.0 vB | 430.0 vB |
| SHRINCS unbalanced ctr 64 (1,563 B) | 1,566 B | 391.5 vB | 783.0 vB |
| SHRINCS max stateful (4,619 B) | 4,622 B | 1,155.5 vB | 2,311.0 vB |
| SHRINCS stateless (5,777 B) | 5,780 B | 1,445.0 vB | 2,890.0 vB |

*(Witness items >= 253 bytes use a 3-byte `CompactSize` length prefix instead of 1 byte.)*

### Full Channel Transaction Vsizes (Balanced Depth-8, 660 B SHRINCS)

| Proposal / Output | Curve / Scheme | Commit | Coop close | HTLC-succ | `to_local` | `to_remote` | Penalty (2 in) |
|---|---|---:|---:|---:|---:|---:|---:|
| BOLT 3 P2WSH (v0) | secp256k1 ECDSA | 181 vB | 169 vB | 177 vB | 121 vB | 110 vB | 189 vB |
| Simple Taproot (v1) | secp256k1 MuSig2 | 154 vB | 154 vB | 155 vB | 129 vB | 111 vB | 169 vB |
| Dual-Leaf P2MR (`0xc4`) | P-521 alone (coop/fallback) | - | 247 vB | - | - | 154 vB | - |
| Dual-Leaf P2MR (`0xc4`) | P-521 + secp256k1 (coop/fallback) | - | 296 vB | - | - | 178 vB | - |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS alone (`0x01`) | 504 vB | 504 vB | 479 vB | 283 vB | 283 vB | 528 vB |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS + P-521 (`0x03`) | 604 vB | 604 vB | 579 vB | 333 vB | 332 vB | 628 vB |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS + P-521 + secp256k1 (`0x07`) | 652 vB | 652 vB | 627 vB | 357 vB | 356 vB | 676 vB |
| Hashcover P2MR (`0xc0`) | SHRINCS alone (single-leaf) | 495 vB | 495 vB | 478 vB | 283 vB | 274 vB | 519 vB |
| Hashcover P2MR (`0xc0`) | SHRINCS + secp256k1 (script hybrid) | 545 vB | 545 vB | 528 vB | 308 vB | 299 vB | 569 vB |
| Hashcover P2MR (`0xc0`) | SHRINCS + secp256k1 MuSig2 (2-of-2) | 520 vB | 520 vB | 503 vB | 308 vB | 299 vB | 569 vB |
| Hashcover Taproot (`v1` NUMS) | SHRINCS alone | 503 vB | 503 vB | 486 vB | 291 vB | 282 vB | 535 vB |
| Hashcover Taproot (`v1` NUMS) | SHRINCS + secp256k1 (script hybrid) | 553 vB | 553 vB | 536 vB | 316 vB | 307 vB | 585 vB |

### Full Channel Transaction Vsizes Across SHRINCS Depths (SHRINCS Alone)

| SHRINCS Tree / Counter | Sig Size | Dual-Leaf Commit | Hashcover Commit | Dual-Leaf HTLC-succ | Hashcover HTLC-succ | Dual-Leaf Penalty | Hashcover Penalty |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unbalanced `d=64`, ctr 0 | 548 B | 448 vB | 439 vB | 423 vB | 422 vB | 472 vB | 463 vB |
| Balanced `d=4` (16 sigs) | 596 B | 472 vB | 463 vB | 447 vB | 446 vB | 496 vB | 487 vB |
| Balanced `d=6` (64 sigs) | 628 B | 488 vB | 479 vB | 463 vB | 462 vB | 512 vB | 503 vB |
| Balanced `d=8` (256 sigs, `py-pqln`) | 660 B | 504 vB | 495 vB | 479 vB | 478 vB | 528 vB | 519 vB |
| Balanced `d=10` (1,024 sigs) | 693 B | 521 vB | 512 vB | 496 vB | 495 vB | 545 vB | 536 vB |
| Balanced `d=12` (4,096 sigs) | 725 B | 537 vB | 528 vB | 512 vB | 511 vB | 561 vB | 552 vB |
| Balanced `d=16` (65,536 sigs) | 789 B | 569 vB | 560 vB | 544 vB | 543 vB | 593 vB | 584 vB |
| Unbalanced `d=64`, ctr 64 (BDK) | 1,563 B | 956 vB | 947 vB | 931 vB | 930 vB | 980 vB | 971 vB |
| Unbalanced `d=255`, ctr 254 | 4,619 B | 2,484 vB | 2,475 vB | 2,459 vB | 2,458 vB | 2,508 vB | 2,499 vB |
| Stateless fallback (SLH-DSA) | 5,777 B | 3,063 vB | 3,054 vB | 3,038 vB | 3,037 vB | 3,087 vB | 3,078 vB |

## 4. BOLT Wire Limits and Variable-Size Fee Implications

A BOLT 1/2 message is capped at **65,535 bytes**. One `commitment_signed` message carries a
36-byte header (`type` 2 B + `channel_id` 32 B + `num_htlcs` 2 B), one funding signature, and
one signature per in-flight HTLC (`N = floor((65535 - 36 - sig) / sig)`):

| Signature Payload per Party | Max HTLCs in `commitment_signed` | Max Accepted per Direction (symmetric) |
|---|---:|---:|
| 64 B (Taproot MuSig2) | 1,022 | 511 |
| 72 B (BOLT 3 ECDSA) | 908 | 454 |
| 548 B (SHRINCS ctr 0) | 118 | 59 |
| 660-661 B (SHRINCS depth-8) | 98 | 49 |
| 692 B (Hashcover SHRINCS + MuSig2 partial) | 93 | 46 |
| 724 B (Hashcover SHRINCS + secp256k1) | 89 | 44 |
| 789 B (SHRINCS balanced depth-16) | 82 | 41 |
| 793 B (Dual-Leaf `0x03` SHRINCS + P-521) | 81 | 40 |
| 857 B (Dual-Leaf `0x07` SHRINCS + P-521 + secp256k1) | 75 | 37 |
| 1,563 B (SHRINCS unbalanced ctr 64) | 40 | 20 |
| 4,619 B (SHRINCS unbalanced ctr 254) | 13 | 6 |
| 5,777 B (SHRINCS stateless fallback) | 10 | 5 |

*(Compare with BOLT 2's classical `483` max accepted HTLCs per direction.)*

**Variable-size signatures and commitment fees:**
With an unbalanced SHRINCS tree or stateless fallback, a commitment's final weight depends on
which counter each party uses when it signs (the holder signs its own commitment only at
force-close time). Fixed-fee commitments must either use constant-size balanced trees (as
`py-pqln` does) or over-budget fees for the worst-case stateless size (`3,054-3,063 vB`).
Zero-fee commitments with a Pay-to-Anchor (P2A) output and TRUC (v3) transactions would avoid
that trade-off by paying fees in a child transaction sized to the actual broadcast witness.

## 5. Consensus, Validation-Weight, and Relay Size Limits

| Rule | Dual-Leaf `0xc2` (PQC) | Dual-Leaf `0xc4` (ECC) | Hashcover `0xc0` (Tapscript / P2MR) |
|---|---|---|---|
| Consensus stack item limit | 6,000 B (copy allowed) | 520 B | 520 B normally; **no 520 B cap on initial witness items** if script contains `OP_CHECKSHRINCS*`, but items > 520 B may never be copied, produced, or left on stack |
| Standardness / relay stack item limit | 6,000 B | 197 B (largest `0xc4` sig + hash type) | **5,778 B** (`MAX_STANDARD_CHECKSHRINCS_STACK_ITEM_SIZE` on SHRINCSnet and in `bitcoin-hashcover/bitcoin#2`) when script contains `OP_CHECKSHRINCS*`; 80 B in other `0xc0` scripts |
| Validation weight per check | 50 (all key types) | 50 | **75** (stateful SHRINCS), **750** (stateless SHRINCS), **50** (secp256k1 `OP_CHECKSIG*`); budget = `50 + serialized_witness_bytes` |

Validation weight sanity check for Hashcover `0xc0` 2-of-2 spends:
- **Stateful depth-8 (2 x 660 B):** witness is ~1,425 B -> budget ~1,475, cost `2 x 75 = 150` (~10% of budget).
- **Stateless fallback (2 x 5,777 B):** witness is ~11,660 B -> budget ~11,710, cost `2 x 750 = 1,500` (~13% of budget).
- Even a 1-of-1 minimum stateful spend (`548 B`) has budget ~`650` vs. cost `75`, so validation weight is never the binding constraint for Lightning spends.
