# Hybrid keys

pqln signs every channel spend with a SHRINCS key alone (key type `0x01` of the PQC leaf
version). The P2MR rules on SHRINCSnet also define two hybrid key types for the same leaf
version, where each signature is a chain: the weakest scheme signs the signature message, and
each stronger one signs the message followed by the signatures before it. All of them must
verify (`doc/p2mr-pqc.md` in shrincsnet/bitcoin-dev).

| Key type | Public key | Signature, with hash type, depth-8 trees |
|---|---|---|
| `0x01` SHRINCS (current) | 49 B | 661 B |
| `0x03` SHRINCS + P-521 | 115 B | 793 B |
| `0x07` SHRINCS + P-521 + secp256k1 | 147 B | 857 B |

The 793 and 857 bytes are 660 bytes of SHRINCS plus 132 bytes of P-521 Schnorr, plus 64 bytes
of BIP 340 for `0x07`, plus the hash type.

## What a hybrid key buys

SHRINCS is a draft without a finished security proof, and its implementations on SHRINCSnet are
unreviewed. With `0x03` or `0x07`, forging a channel signature takes breaking SHRINCS and P-521
(and secp256k1 for `0x07`), not only SHRINCS. Replacing the weaker signatures of a transaction
also takes the SHRINCS key, since the SHRINCS signature covers them.

## What it costs

- About 20 to 30% more weight for each spend.
- A lower HTLC limit. A BOLT message is at most 65535 bytes, and `commitment_signed` carries one
  funding signature and one signature per HTLC. That allows about 97 HTLCs per commitment
  (48 per direction) at 661 bytes, about 81 (40 per direction) at 793 bytes, and about 75
  (37 per direction) at 857 bytes.
- Two or three secret keys per role instead of one, and two or three signing operations per
  signature. Only the SHRINCS part is stateful.

## What switching would change in pqln

- The key type byte of the keys in PQC leaves (`keys.py`, `scripts.py`), and key validation in
  `node.py`'s `check_keys`.
- `key_version` in the signature message, which is the key type (`channel.key_version`).
- Signing: the chained signatures that `test_framework/p2mr.py` already implements
  (`sign_pqc_hybrid`, `sign_pqc_hybrid_secp256k1`), and verifying each part.
- The fee placeholders, sized for the larger signatures (`keys.PQC_SIG_SIZE`).

Channels already open keep their key types: the funding output commits to the keys.
