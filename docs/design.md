# Channel Design

`py-pqln` is a Poon-Dryja Lightning channel with BOLT 2 style messages and BOLT 3 style
transactions, adapted for SHRINCS and Pay-to-Merkle-Root (P2MR, witness v2) outputs. It does
not interoperate with any BOLT implementation.

## Outputs

Scripts for each mode live in separate modules:
[pqln/scripts.py](../pqln/scripts.py) (Delving `0xc2`/`0xc4`),
[pqln/scripts_hashcover.py](../pqln/scripts_hashcover.py) (HashCover `0xc0` SHRINCS alone), and
[pqln/scripts_hashcover_hybrid.py](../pqln/scripts_hashcover_hybrid.py) (HashCover `0xc0`
SHRINCS + secp256k1 script hybrid: `<secp_32> OP_CHECKSIGVERIFY <shrincs_48> OP_CHECKSHRINCS`
for 1-of-1 leaves and `<s1> OP_CHECKSIGVERIFY <s2> OP_CHECKSIGVERIFY <k1> OP_CHECKSHRINCSVERIFY
<k2> OP_CHECKSHRINCS` for 2-of-2 leaves).

### Delving (`pqln/scripts.py`)

A P2MR tree of one leaf of version `0xc2` or `0xc4` can be spent without running its script, so
every Delving output has two leaves or more (`scripts.tree()` asserts it). Keys in PQC leaves
(`0xc2`) are 49-byte typed SHRINCS keys (`0x01 || pubkey`); keys in ECC leaves (`0xc4`) are
66-byte P-521 keys.

| Output | Leaves |
|---|---|
| funding | PQC (`0xc2`): `<A> CHECKSIGVERIFY <B> CHECKSIG`; ECC (`0xc4`): the same with P-521 keys |
| `to_local` | `<delay> CSV DROP <delayed> CHECKSIG`; `SHA256 <revocation hash> EQUALVERIFY <their revocation key> CHECKSIG` |
| `to_remote` | PQC (`0xc2`): `<payment> CHECKSIG`; ECC (`0xc4`): `<payment P-521> CHECKSIG` |
| offered HTLC | success: `SIZE 32 EQUALVERIFY SHA256 <hash> EQUALVERIFY <their htlc> CHECKSIG`; timeout: 2-of-2 htlc keys (HTLC-timeout tx); revocation leaf |
| received HTLC | success: preimage and 2-of-2 htlc keys (HTLC-success tx); timeout: `<cltv> CLTV DROP <their htlc> CHECKSIG`; revocation leaf |
| HTLC tx output | as `to_local` |

Commitments and HTLC transactions are signed only through PQC leaves, so a unilateral exit stays
valid after the Tripwire disables the ECC leaf version. The ECC leaves give a cheaper cooperative
close and `to_remote` sweep while P-521 is allowed, making those paths as strong as P-521.

### HashCover (`pqln/scripts_hashcover.py`)

Under HashCover (BIP 360 0.13.0 + `bip-checkshrincs`), P2MR leaves of version `0xc0` execute BIP
342 tapscript at every depth, including single-leaf trees (1-byte control block `0xc1`). Keys are
bare 48-byte SHRINCS public keys checked by `OP_CHECKSHRINCS` / `OP_CHECKSHRINCSVERIFY`. Because
HashCover has no Tripwire, `funding`, `to_remote`, and the P2MR wallet omit any ECC-only spend
leaf and use single-leaf `0xc0` trees instead.

| Output | Leaves (all version `0xc0`) |
|---|---|
| funding | single leaf: `<A> CHECKSHRINCSVERIFY <B> CHECKSHRINCS` |
| `to_local` | `<delay> CSV DROP <delayed> CHECKSHRINCS`; `SHA256 <revocation hash> EQUALVERIFY <their revocation key> CHECKSHRINCS` |
| `to_remote` | single leaf: `<payment> CHECKSHRINCS` |
| offered HTLC | success: `SIZE 32 EQUALVERIFY SHA256 <hash> EQUALVERIFY <their htlc> CHECKSHRINCS`; timeout: 2-of-2 htlc keys; revocation leaf |
| received HTLC | success: preimage and 2-of-2 htlc keys; timeout: `<cltv> CLTV DROP <their htlc> CHECKSHRINCS`; revocation leaf |
| HTLC tx output | as `to_local` |

## Signature Schemes

| Where | Delving (`--proposal delving`) | HashCover (`--proposal hashcover`) |
|---|---|---|
| Funding 2-of-2, commitments, HTLCs, `to_local`, revocations, PQC sweeps | SHRINCS alone, `0xc2` key type `0x01` (49 B key), empty context, `key_version` `0x01`, mandatory hash type byte: **661 B** | SHRINCS alone, `0xc0` bare key (48 B key), context `"bitcoin/tapscript"`, `key_version` `0x03`, `SIGHASH_DEFAULT` (no hash type byte): **660 B** |
| Optional ECC cooperative / `to_remote` leaf | P-521 alone (`0xc4`), 66 B key, 132-133 B sig (disabled by Tripwire) | Not included (no Tripwire; an ECC-only leaf would weaken quantum security) |
| Funding transaction inputs | With `--pq-wallet`: 2-leaf `0xc2`/`0xc4` P2MR wallet, signed via `0xc2`. Without it: Core P2TR wallet (64 B secp256k1) | With `--pq-wallet`: single-leaf `0xc0` P2MR wallet (control block `0xc1`). Without it: Core P2TR wallet |

Hybrid keys (`0x03`/`0x07` in Delving; `<secp> CHECKSIGVERIFY <shrincs> CHECKSHRINCS` in
HashCover) are analyzed in [hybrid-keys.md](hybrid-keys.md),
[proposals-and-curves.md](proposals-and-curves.md), and [signature-sizes.md](signature-sizes.md).

## Funding

Bitcoin Core's wallet can pay to a P2MR address but cannot sign for one. Without `--pq-wallet`,
the funding transaction spends Core wallet coins, so the open carries a secp256k1 signature. With
`--pq-wallet`, the node funds channels from its own P2MR address (`pqln.cli pqaddress` shows it)
and signs the funding inputs with SHRINCS. Cooperative closes and sweeps then pay back to that
address, so a channel's whole life has no secp256k1 signature. In both modes the SHRINCS part of
opening is off chain first: each side signs the other's commitment 0 before the funding
transaction is broadcast.

## Revocation

BOLT 3 derives a revocation key per commitment by tweaking EC keys. SHRINCS keys cannot be
tweaked. Each revocable output instead has a leaf that needs the preimage of the holder's
revocation hash for that commitment (SHA-256 of its per-commitment secret) and a signature of the
counterparty's static revocation key. `open_channel`, `accept_channel`, and `channel_ready` carry
revocation hashes where BOLT 2 carries per-commitment points; `revoke_and_ack` reveals the secret
and the next hash. Per-commitment secrets are HMAC-SHA256 of a channel seed and the commitment
number. BOLT 3's shachain would let the receiver store O(log n) of them; `py-pqln` keeps all of
them.

## SHRINCS State

Each side has five SHRINCS keys per channel (`funding`, `htlc`, `delayed`, `payment`,
`revocation`), each a balanced depth-8 tree: 256 stateful signatures of 660 bytes.
`ShrincsSigner.sign` writes the next counter to disk (fsync, rename) before signing, and logs the
SHA-256 of every message by counter. It refuses to sign once the 256 are used; the stateless
fallback (5,777 bytes) is not used because fees are sized for 660-byte signatures. One channel
update uses one funding signature per side, plus one HTLC signature per HTLC.

Lightning already needs the property SHRINCS asks for: a signer must persist channel state
monotonically and never sign two versions of one state. The counter fits that persistence.

## Fees

Commitment and HTLC transaction fees are fixed when they are signed, so their weight is computed
with fixed-size placeholders (661 B in Delving, 660 B in HashCover). There are no anchors. With
variable-size signatures, zero-fee commitments with a P2A anchor and TRUC (v3) would let the fee
follow the actual broadcast weight.

See [signature-sizes.md](signature-sizes.md) for the exact BOLT `commitment_signed` HTLC limits
across signature sizes and curves.
