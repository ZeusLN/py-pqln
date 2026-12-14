# Proposals and Curves Comparison

SHRINCSnet runs two post-quantum soft-fork proposals side by side on one signet chain:

1. **Dual-Leaf P2MR** (active from height 1, implementing the "Design for a Bitcoin cryptography upgrade" post): P2MR (witness v2) leaf version `0xc2` (PQC typed keys with `OP_CHECKSIG*`) and leaf version `0xc4` (ECC P-521 / P-521+secp256k1, disabled by the Tripwire). Single-leaf `0xc2`/`0xc4` trees are anyone-can-spend (BIP 360 0.12).
2. **Hashcover** (active from height 1850): BIP 342 tapscript opcodes `OP_CHECKSHRINCS`, `OP_CHECKSHRINCSVERIFY`, and `OP_CHECKSHRINCSADD` (`0xd2`-`0xd4`) with bare 48-byte SHRINCS keys, usable in Taproot (witness v1) script paths and in P2MR (witness v2) leaf version `0xc0` at every depth, including single-leaf trees (BIP 360 0.13.0). No Tripwire and no P-521.

`py-pqln` keeps separate script modules and regtest suites for the two proposals:

- Dual-Leaf P2MR: `pqln/scripts.py`, `tests/e2e_regtest.py` (`--proposal dual-leaf`, default)
- Hashcover: `pqln/scripts_hashcover.py`, `tests/e2e_hashcover_regtest.py` (`--proposal hashcover`)

All transaction sizes below are measured by constructing real Bitcoin `CTransaction` objects with exact scripts, control blocks, and witness stacks. For a dedicated reference on raw signature sizes, the SHRINCS length formula, balanced vs. unbalanced trees, witness discounts, validation weight, and BOLT message limits, see [signature-sizes.md](signature-sizes.md). Reproduce the tables with:

    python3 tools/compare_proposals.py

## 1. Proposal Mechanics

| Feature | Dual-Leaf P2MR (`0xc2` / `0xc4`) | Hashcover P2MR (`0xc0`) | Hashcover Taproot (`v1` NUMS) |
|---|---|---|---|
| Output type | P2MR v2 (`tb1z...`), 34 B spk | P2MR v2 (`tb1z...`), 34 B spk | P2TR v1 (`tb1p...`), 34 B spk |
| Leaf version(s) | `0xc2` (PQC), `0xc4` (ECC) | `0xc0` (BIP 342 tapscript) | `0xc0` (BIP 342 tapscript) |
| Single-leaf tree (`m = 0`) | Anyone-can-spend (must use >= 2 leaves) | Executes (1-byte control block `0xc1`) | Executes (33-byte control block: `0xc0`/`0xc1` + 32 B NUMS key) |
| Control block (1 / 2 / 3 leaves) | - / 33 B / 33-65 B | 1 B / 33 B / 33-65 B | 33 B / 65 B / 65-97 B |
| Signature opcodes | `OP_CHECKSIG*` with typed keys | `OP_CHECKSHRINCS*` (`0xd2`-`0xd4`) + `OP_CHECKSIG*` | `OP_CHECKSHRINCS*` (`0xd2`-`0xd4`) + `OP_CHECKSIG*` |
| SHRINCS key in script | 49 B (`0x01` + 48 B key) | 48 B bare key | 48 B bare key |
| Sighash `key_version` | Key type (`0x01`, `0x03`, `0x07`) | `0x03` (`OP_CHECKSHRINCS*`), `0x00` (`OP_CHECKSIG*`) | `0x03` (`OP_CHECKSHRINCS*`), `0x00` (`OP_CHECKSIG*`) |
| SHRINCS context | Empty (`""`) | `"bitcoin/tapscript"` | `"bitcoin/tapscript"` |
| Hash type byte | Mandatory in `0xc2` (+1 B) | Optional (`SIGHASH_DEFAULT` omits it) | Optional (`SIGHASH_DEFAULT` omits it) |
| Large stack elements | Up to 6,000 B in `0xc2` (copy allowed) | > 520 B allowed only with `OP_CHECKSHRINCS*`; no copy/produce; final element <= 520 B | Same as Hashcover P2MR |
| Validation weight / sig | 50 (same as BIP 342) | 75 (stateful) / 750 (stateless); 50 (secp256k1) | 75 (stateful) / 750 (stateless); 50 (secp256k1) |
| Hybrid construction | Chained typed keys (`0x03`, `0x07` in `0xc2`; 98 B in `0xc4`) | Script composition (`<secp> CHECKSIGVERIFY <shrincs> CHECKSHRINCS`) | Script composition |
| Tripwire | Yes: disables `0xc4` once P-521 breaks | No | No |
| Relay policy | Standard up to 6,000 B in `0xc2` | Standard up to 5,778 B with `OP_CHECKSHRINCS*` (SHRINCSnet and `bitcoin-hashcover/bitcoin#2`; 80 B in other `0xc0` scripts) | Same as Hashcover P2MR |

## 2. Channel Transaction Sizes Across Proposals and Curves

All SHRINCS rows below use balanced depth-8 trees (256 stateful signatures of 660 bytes each, `py-pqln` default). Output scripts match each proposal (two outputs for commitments and cooperative closes, one output for HTLC-success and sweeps, two inputs for penalty transactions). `Max HTLCs` is the maximum number of HTLC signatures fitting inside a 65,535-byte BOLT `commitment_signed` message (36-byte header + 1 funding signature + N HTLC signatures; parenthesized value is per direction).

| Proposal / Output | Curve / Scheme | Key / party | Sig / party | Commit | Coop / Splice-out | Splice-in (2 in) | HTLC-succ | `to_local` | `to_remote` | Penalty (2 in) | Max HTLCs (per dir) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BOLT 3 P2WSH (v0) | secp256k1 ECDSA (baseline) | 33 B | 72 B | 181 vB | 169 / 181 vB | 249 vB | 177 vB | 121 vB | 110 vB | 189 vB | 908 (454) |
| Simple Taproot (v1) | secp256k1 Schnorr + MuSig2 (baseline) | 32 B | 64 B | 154 vB | 154 vB | 212 vB | 155 vB | 129 vB | 111 vB | 169 vB | 1,022 (511) |
| Dual-Leaf P2MR (`0xc4` ECC) | P-521 alone (coop / fallback only) | 66 B | 132 B | - | 247 vB | 348 vB | - | - | 154 vB | - | - |
| Dual-Leaf P2MR (`0xc4` ECC) | P-521 + secp256k1 (coop / fallback only) | 98 B | 196 B | - | 296 vB | 420 vB | - | - | 178 vB | - | - |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS alone (`0x01`) | 49 B | 661 B | 504 vB | 504 vB | 733 vB | 479 vB | 283 vB | 283 vB | 528 vB | 98 (49) |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS + P-521 (`0x03`) | 115 B | 793 B | 604 vB | 604 vB | 882 vB | 579 vB | 333 vB | 332 vB | 628 vB | 81 (40) |
| Dual-Leaf P2MR (`0xc2`) | SHRINCS + P-521 + secp256k1 (`0x07`) | 147 B | 857 B | 652 vB | 652 vB | 955 vB | 627 vB | 357 vB | 356 vB | 676 vB | 75 (37) |
| Hashcover P2MR (`0xc0`) | SHRINCS alone (single-leaf) | 48 B | 660 B | 495 vB | 495 vB | 716 vB | 478 vB | 283 vB | 274 vB | 519 vB | 98 (49) |
| Hashcover P2MR (`0xc0`) | SHRINCS + secp256k1 (script hybrid) | 80 B | 724 B | 545 vB | 545 vB | 790 vB | 528 vB | 308 vB | 299 vB | 569 vB | 89 (44) |
| Hashcover P2MR (`0xc0`) | SHRINCS + secp256k1 MuSig2 (2-of-2) | 80 B | 692 B* | 520 vB | 520 vB | 765 vB | 503 vB | 308 vB | 299 vB | 569 vB | 93 (46) |
| Hashcover Taproot (`v1` NUMS) | SHRINCS alone | 48 B | 660 B | 503 vB | 503 vB | 732 vB | 486 vB | 291 vB | 282 vB | 535 vB | 98 (49) |
| Hashcover Taproot (`v1` NUMS) | SHRINCS + secp256k1 (script hybrid) | 80 B | 724 B | 553 vB | 553 vB | 806 vB | 536 vB | 316 vB | 307 vB | 585 vB | 89 (44) |

\* For MuSig2 + SHRINCS on 2-of-2 spends (`commit`, `coop close`, `HTLC-succ`), each party transmits a 660-byte SHRINCS signature plus a 32-byte MuSig2 partial signature (692 B/party on the wire, plus nonce exchange) and puts one aggregated 64-byte Schnorr signature on chain instead of two. Single-signer spends (`to_local`, `to_remote`, `penalty`) still carry one 64-byte Schnorr signature plus one 660-byte SHRINCS signature per input.

### Key takeaways from the size numbers

- **Hashcover P2MR vs. Dual-Leaf P2MR (SHRINCS alone):** Hashcover saves **9 vB** on commitments and cooperative closes (`495` vs. `504 vB`), **9 vB** on `to_remote` (`274` vs. `283 vB`), **9 vB** on 2-input penalties (`519` vs. `528 vB`), and **1 vB** on HTLC-success (`478` vs. `479 vB`). The savings come from single-leaf `0xc0` trees dropping the 32-byte Merkle sibling (`8 vB`), bare 48-byte keys dropping the 1-byte type prefix, and `SIGHASH_DEFAULT` omitting the 1-byte sighash suffix.
- **P2MR vs. Taproot with NUMS (`v1`):** Using Hashcover inside P2MR saves **8 vB per input** (32 witness bytes, the NUMS internal key) on every single channel transaction (`16 vB` on a 2-input penalty) while eliminating the Taproot key-path altogether.
- **Hybrids:**
  - Hashcover's `SHRINCS + secp256k1` script hybrid (`545 vB` commit, or `520 vB` with MuSig2) is **59 to 84 vB smaller** than Dual-Leaf's `0x03` `SHRINCS + P-521` (`604 vB`) and **107 to 132 vB smaller** than Dual-Leaf's `0x07` `SHRINCS + P-521 + secp256k1` (`652 vB`), because secp256k1 keys (32 B) and signatures (64 B) are roughly half the size of P-521 (66 B / 132 B) and MuSig2 aggregates the 2-of-2 secp256k1 side.
  - Conversely, Dual-Leaf's `0x03`/`0x07` hybrids add P-521 (a 521-bit curve with higher classical and larger-qubit-count quantum cost than secp256k1) and use a chained combiner (SHRINCS signs over the ECC signatures so weaker signatures cannot be swapped out).
- **Optional secp256k1 fallback leaf in Hashcover P2MR (`0xc0`):** Adding a second 2-of-2 secp256k1 leaf to `funding` and `to_remote` enables a `196 vB` cooperative close and `129 vB` `to_remote` sweep, while adding `8 vB` to every PQC funding spend (`503 vB`). However, **Hashcover has no Tripwire**, so any secp256k1-only leaf permanently weakens that output to secp256k1 security against a quantum adversary. `py-pqln`'s Hashcover scripts intentionally omit any ECC-only spend leaf.

## 3. Security and Operational Trade-offs

| Configuration | Attacker must break (to forge / steal) | Quantum-safe funding & `to_remote`? | Survives Tripwire? | Notes |
|---|---|---|---|---|
| BOLT 3 / Simple Taproot | secp256k1 | No | N/A | Classical baseline |
| Dual-Leaf `0xc2` `0x01` + `0xc4` P-521 leaf | SHRINCS (PQC leaf) **or** P-521 (ECC leaf, until Tripwire trips) | Only after Tripwire trips (or if `0xc4` leaf is replaced by a 2nd `0xc2` leaf) | Yes (`0xc2` stays valid; `0xc4` disabled) | Current `py-pqln` Dual-Leaf default |
| Dual-Leaf `0xc2` `0x03` (SHRINCS + P-521) | **Both** SHRINCS and P-521 (assuming no `0xc4` leaf) | Yes (if no `0xc4` leaf) | Yes | Guards against an unreviewed SHRINCS break |
| Dual-Leaf `0xc2` `0x07` (SHRINCS + P-521 + secp256k1) | **All three**: SHRINCS, P-521, and secp256k1 | Yes (if no `0xc4` leaf) | Yes | Largest witness; adds battle-tested secp256k1 |
| Hashcover `0xc0` SHRINCS alone (single-leaf) | SHRINCS only | **Yes** (no ECC spend path) | Yes (Tripwire ignores `0xc0`) | Current `py-pqln` Hashcover default; smallest pure-PQ channel |
| Hashcover `0xc0` SHRINCS + secp256k1 hybrid | **Both** SHRINCS and secp256k1 | **Yes** | Yes | Smallest hybrid guarding against a SHRINCS break; compatible with MuSig2 |
| Hashcover `0xc0` with secp256k1 fallback leaf | SHRINCS **or** secp256k1 | **No** (no Tripwire to disable the secp256k1 leaf) | Yes (still vulnerable) | Only safe if secp256k1 is never broken |

## 4. SHRINCS Tree Shape and Signature-Size Sensitivity

SHRINCS signature size varies from 548 bytes to 5,777 bytes depending on tree shape and counter depth. Every Lightning commitment and HTLC transaction scales linearly with the signature size:

| SHRINCS tree / counter | Sig size | Dual-Leaf Commit | Hashcover Commit | Dual-Leaf HTLC-succ | Hashcover HTLC-succ | Dual-Leaf Penalty | Hashcover Penalty | Max HTLCs (Hashcover) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Unbalanced, counter 0 (min stateful) | 548 B | 448 vB | 439 vB | 423 vB | 422 vB | 472 vB | 463 vB | 118 (59) |
| Balanced depth-8 (256 sigs, `py-pqln`) | 660 B | 504 vB | 495 vB | 479 vB | 478 vB | 528 vB | 519 vB | 98 (49) |
| Unbalanced, counter 64 (BDK max stateful) | 1,563 B | 956 vB | 947 vB | 931 vB | 930 vB | 980 vB | 971 vB | 40 (20) |
| Unbalanced, counter 254 (max stateful) | 4,619 B | 2,484 vB | 2,475 vB | 2,459 vB | 2,458 vB | 2,508 vB | 2,499 vB | 13 (6) |
| Stateless fallback (SLH-DSA) | 5,777 B | 3,063 vB | 3,054 vB | 3,038 vB | 3,037 vB | 3,087 vB | 3,078 vB | 10 (5) |

Balanced depth-8 trees (`bytes([1, 8])`) are well suited to Lightning channels because every stateful signature has the exact same 660-byte size, making upfront commitment fee calculation deterministic without oversizing fees for deep unbalanced leaves or stateless fallbacks.
