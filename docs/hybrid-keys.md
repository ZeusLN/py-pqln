# Hybrid keys

pqln implements both SHRINCS-only channels (`--proposal dual-leaf`, `--proposal hashcover`) and all
four live hybrid modes:

- **Dual-Leaf `0x03` (`--proposal dual-leaf-0x03`):** chained `SHRINCS + P-521` in `0xc2` (`793 B` sig)
- **Dual-Leaf `0x07` (`--proposal dual-leaf-0x07`):** chained `SHRINCS + P-521 + secp256k1` in `0xc2` (`857 B` sig)
- **Hashcover hybrid (`--proposal hashcover-hybrid`):** `<secp> CHECKSIGVERIFY <shrincs> CHECKSHRINCS` in `0xc0`
- **Hashcover MuSig2 (`--proposal hashcover-musig2`):** BIP 327 MuSig2 aggregated secp256k1 on 2-of-2 spends + SHRINCS in `0xc0`

All four have been tested on regtest and confirmed live on SHRINCSnet (see [../results/README.md](../results/README.md)).

For full transaction size and security comparisons across all proposals and curve combinations,
see [proposals-and-curves.md](proposals-and-curves.md) and [signature-sizes.md](signature-sizes.md).

## Dual-Leaf P2MR (`0xc2`) chained key types

The Dual-Leaf P2MR rules define two hybrid key types for leaf version `0xc2`, where each signature
is a chain: the weakest scheme signs the signature message, and each stronger one signs the
message followed by the signatures before it. All of them must verify (`doc/p2mr-pqc.md` in
shrincsnet/bitcoin-dev).

| Key type | Public key | Signature, with hash type, depth-8 trees |
|---|---|---|
| `0x01` SHRINCS (Dual-Leaf default) | 49 B | 661 B |
| `0x03` SHRINCS + P-521 | 115 B | 793 B |
| `0x07` SHRINCS + P-521 + secp256k1 | 147 B | 857 B |

The 793 and 857 bytes are 660 bytes of SHRINCS plus 132 bytes of P-521 Schnorr, plus 64 bytes
of BIP 340 for `0x07`, plus the hash type.

## Hashcover P2MR (`0xc0`) script hybrids

Hashcover has no typed hybrid keys or P-521; hybrids are composed directly in BIP 342 tapscript
by pairing `OP_CHECKSIGVERIFY` (secp256k1) with `OP_CHECKSHRINCS*`:

- 1-of-1 leaf: `<secp_32> OP_CHECKSIGVERIFY <shrincs_48> OP_CHECKSHRINCS` (80 B keys, 724 B sigs).
- 2-of-2 leaf: `<A_secp> OP_CHECKSIGVERIFY <B_secp> OP_CHECKSIGVERIFY <A_shrincs> OP_CHECKSHRINCSVERIFY <B_shrincs> OP_CHECKSHRINCS` (545 vB commitment), or `<AB_musig2> OP_CHECKSIGVERIFY <A_shrincs> OP_CHECKSHRINCSVERIFY <B_shrincs> OP_CHECKSHRINCS` (520 vB commitment, saving one 32 B key and one 64 B signature on 2-of-2 spends).

Unlike Dual-Leaf P2MR's chained combiner, the secp256k1 and SHRINCS signatures in a Hashcover script
each sign the BIP 342 sighash independently (with `key_version` `0x00` vs. `0x03`), though both
must verify for the spend to be valid.

## What a hybrid key buys

SHRINCS is a draft without a finished security proof, and its implementations on SHRINCSnet are
unreviewed. With a hybrid (`0x03`/`0x07` in Dual-Leaf P2MR, or `<secp> CHECKSIGVERIFY <shrincs>
CHECKSHRINCS` in Hashcover), forging a channel signature takes breaking SHRINCS and the paired
elliptic curve(s), not only SHRINCS. In Dual-Leaf P2MR, replacing the weaker signatures of a transaction
also takes the SHRINCS key, since the SHRINCS signature covers them.

## What it costs

- Weight overhead on a 2-output commitment (vs. SHRINCS alone): +50 vB (+10%) for Hashcover
  SHRINCS + secp256k1 (`545 vB`), +25 vB (+5%) with MuSig2 (`520 vB`), +100 vB (+20%) for
  Dual-Leaf `0x03` (`604 vB`), and +148 vB (+29%) for Dual-Leaf `0x07` (`652 vB`).
- A lower HTLC limit. A BOLT message is at most 65535 bytes, and `commitment_signed` carries one
  funding signature and one signature per HTLC. That allows 98 HTLCs per commitment (49 per
  direction) with SHRINCS alone, 93 (46 per direction) with Hashcover MuSig2 + SHRINCS, 89 (44)
  with Hashcover SHRINCS + secp256k1, 81 (40) with Dual-Leaf `0x03`, and 75 (37) with Dual-Leaf `0x07`.
- Two or three secret keys per role instead of one, and two or three signing operations per
  signature. Only the SHRINCS part is stateful.

## What switching would change in pqln

- **Dual-Leaf P2MR (`scripts.py`):** change the key type byte in `keys.py`/`scripts.py`, key validation
  in `node.py`'s `check_keys`, `key_version` in `channel.py`, use `sign_pqc_hybrid` /
  `sign_pqc_hybrid_secp256k1` from `test_framework/p2mr.py`, and resize `keys.PQC_SIG_SIZE`.
- **Hashcover (`scripts_hashcover.py`):** prepend `<secp> OP_CHECKSIGVERIFY` (one key per signer
  or an aggregated MuSig2 key for 2-of-2 leaves), exchange 32-byte x-only secp256k1 keys in
  `open_channel`/`accept_channel`, push BIP 340 signatures alongside SHRINCS signatures, and
  account for the extra 64-byte signature(s) in fee estimation.

Channels already open keep their script trees and key types: the funding output commits to them.
