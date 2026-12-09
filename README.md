# py-pqln

A prototype Lightning channel whose funding output, commitments, HTLCs and revocations are
signed with SHRINCS, the stateful hash-based signature scheme, over Pay-to-Merkle-Root (P2MR,
witness v2) outputs. It runs on SHRINCSnet (https://shrincsnet.com), the signet of the
P2MR + SHRINCS + P-521 soft fork proposal of 2026-12-08, and on a local regtest with P2MR active.

This is a Poon-Dryja channel with BOLT 2 style messages and BOLT 3 style transactions, changed
where SHRINCS and P2MR require it. It does not interoperate with any BOLT implementation.

## Requirements

- The `26-12-08-p2mr-shrincs-p521` branch of https://github.com/shrincsnet/bitcoin-dev, built
  with the wallet. pqln imports the SHRINCS, P-521 and P2MR code of its functional test
  framework. Set `PQLN_BITCOIN_DEV` to the checkout (default `~/Repos/shrincsnet/bitcoin-dev`).
- Python 3.11 or later. No other dependencies.

## Test

    python3 tests/e2e_regtest.py

Starts a P2MR regtest bitcoind and two nodes, and runs four channels: a cooperative close through
the SHRINCS leaf; a force close with both sweeps; a revoked commitment and its penalty; and a held
HTLC that goes on chain through an HTLC-success transaction. About 90 seconds.

    python3 tests/e2e_regtest.py --pq-wallet

The same four channels funded from the opener's P2MR address, with closes and sweeps paying to
P2MR. It checks that every transaction it makes spends only P2MR outputs through PQC leaves with
SHRINCS signatures.

## Run

    python3 -m pqln.node --datadir ln/alice --network signet --bitcoin-datadir <bitcoind datadir> \
        --rpcport 38432 --wallet alice --peer-port 39735 --control-port 39736 --feerate 3
    python3 -m pqln.cli --control 39736 connect 127.0.0.1 39745
    python3 -m pqln.cli --control 39736 open <peer node_id> 10000000
    python3 -m pqln.cli --control 39746 invoice 100000000        # msat
    python3 -m pqln.cli --control 39736 pay <invoice> [channel_id]
    python3 -m pqln.cli --control 39736 close <channel_id> pqc  # or forceclose

## On SHRINCSnet

Transactions from 2026-12-09, viewable at https://mempool.shrincsnet.com/tx/<txid>.

| What | txid |
|---|---|
| First channel, 0.1 sBTC, funding (height 575, still open; its input is P2TR, signed with secp256k1) | `fb325064f3e83110c00b2f59cd1e3d93effab359c0ae68ad37d0fef448b89998` |
| Fully post-quantum channel, 0.1 sBTC, funded from a P2MR coin with a SHRINCS signature (height 604, still open) | `34ac316985f2bac4bf160e0b2d741fdf0641e85b5b238d39ae637aa855ef40a3` |
| Force close: commitment 0 (height 592) | `68a9ec6ba7b7319fbdb321fa85b254e8cfd8b7093d9e9c802d93def58cbe24eb` |
| Force close: to_local swept through the CSV leaf, nSequence 6 (283 vB) | `b6c0e4c97cca16b90c979d38e60fbee76a06e176dc22c5441b2180eef74fe43e` |
| Breach channel: funding | `107126bc467e60fcef7aaf9c54d7ae890152a8bf9c533eea3b37de5da729b083` |
| Breach: revoked commitment 2 broadcast by the counterparty (height 592) | `c2ec60f4edcf7811a73789131f974397cc3dab3b6bccdbb4876fe44646202c9c` |
| Breach: penalty through the revocation leaf, 1,996,904 of 2,000,000 sat (height 592, 528 vB) | `44496e695b0c0c5cd9a78a4df8ac4866fd2896a966fb087230ea8a963470bb95` |
| P2MR-funded breach channel: funding from a P2MR coin with a SHRINCS signature (height 607) | `22b372b425bc079e64ff1767bfa802b80d21af13ab1dc55c6ba2d38ceb6c2ad5` |
| P2MR-funded breach: revoked commitment 2 broadcast by the counterparty (height 608) | `b757233739310733b2030d824a6feed70085d352080755e4bbfc8a24f835042c` |
| P2MR-funded breach: penalty to the P2MR wallet, 1,996,904 of 2,000,000 sat (height 608, 528 vB) | `196a9ad418507bd0e5c6cfa427e017787682e06a14ba266301a85430bd3ac163` |

## Design

### Outputs

A P2MR tree of one leaf can be spent without running its script, so every output here has two
leaves or more (`scripts.tree()` asserts it). Keys in PQC leaves (version `0xc2`) are 49-byte
SHRINCS keys; keys in ECC leaves (`0xc4`) are 66-byte P-521 keys.

| Output | Leaves |
|---|---|
| funding | PQC: `<A> CHECKSIGVERIFY <B> CHECKSIG`; ECC: the same with P-521 keys |
| to_local | `<delay> CSV DROP <delayed> CHECKSIG`; `SHA256 <revocation hash> EQUALVERIFY <their revocation key> CHECKSIG` |
| to_remote | PQC: `<payment> CHECKSIG`; ECC: `<payment P-521> CHECKSIG` |
| offered HTLC | success: `SIZE 32 EQUALVERIFY SHA256 <hash> EQUALVERIFY <their htlc> CHECKSIG`; timeout: 2-of-2 htlc keys (HTLC-timeout tx); revocation leaf |
| received HTLC | success: preimage and 2-of-2 htlc keys (HTLC-success tx); timeout: `<cltv> CLTV DROP <their htlc> CHECKSIG`; revocation leaf |
| HTLC tx output | as to_local |

Commitments and HTLC transactions are signed only through PQC leaves, so a unilateral exit stays
valid after the Tripwire disables the ECC leaf version. The ECC leaves give a cheaper cooperative
close and to_remote sweep while P-521 is allowed. They make those paths as strong as P-521, which
is the trade the proposal makes for every output.

### Signature schemes

| Where | Scheme |
|---|---|
| Funding 2-of-2 spent by commitments and HTLC transactions; to_local delay and revocation leaves; HTLC leaves; PQC sweep leaves | SHRINCS alone, key type `0x01`: 661 bytes per signature with the hash type |
| Funding ECC leaf (cooperative close), to_remote ECC leaf | P-521 alone, 66-byte keys, 133 bytes per signature with the hash type. None of the SHRINCSnet transactions below used these leaves. |
| Funding transaction inputs | With `--pq-wallet`: the node's P2MR address, SHRINCS through its PQC leaf. Without it: Bitcoin Core's wallet (P2TR, a 64-byte secp256k1 Schnorr signature) |

The hybrid key types (`0x03` SHRINCS + P-521, `0x07` SHRINCS + P-521 + secp256k1) are not used.
[docs/hybrid-keys.md](docs/hybrid-keys.md) compares them with SHRINCS alone: signature sizes,
what they protect against, what they cost, and what switching would change.

**Funding.** Bitcoin Core's wallet can pay to a P2MR address but cannot sign for one. Without
`--pq-wallet`, the funding transaction spends Core wallet coins, so the open carries a secp256k1
signature; the first SHRINCSnet channel below was funded that way, from a P2TR faucet coin. With
`--pq-wallet`, the node funds channels from its own P2MR address (`pqln.cli pqaddress` shows it),
a tree of a SHRINCS leaf and a P-521 leaf, and signs the funding inputs through the SHRINCS leaf.
Cooperative closes and sweeps then pay back to that address, so a channel's whole life has no
secp256k1 signature. In both modes the SHRINCS part of opening is off chain first: each side signs
the other's commitment 0 before the funding transaction is broadcast.

### Revocation

BOLT 3 derives a revocation key per commitment by tweaking EC keys. SHRINCS keys cannot be
tweaked. Each revocable output instead has a leaf that needs the preimage of the holder's
revocation hash for that commitment, SHA-256 of its per-commitment secret, and a signature of
the counterparty's static revocation key. `open_channel`, `accept_channel` and `channel_ready`
carry revocation hashes where BOLT 2 carries per-commitment points; `revoke_and_ack` reveals the
secret and the next hash. Per-commitment secrets are HMAC-SHA256 of a channel seed and the
commitment number. BOLT 3's shachain would let the receiver store O(log n) of them; this keeps
all of them.

### SHRINCS state

Each side has five SHRINCS keys per channel (funding, htlc, delayed, payment, revocation), each a
balanced depth-8 tree: 256 stateful signatures of 660 bytes. `ShrincsSigner.sign` writes the next
counter to disk (fsync, rename) before signing, and logs the SHA-256 of every message by counter.
It refuses to sign once the 256 are used; the stateless fallback (5777 bytes) is not used,
because fees are sized for 660-byte signatures. One channel update uses one funding signature
per side, plus one htlc signature per HTLC.

Lightning already needs the property SHRINCS asks for: a signer must persist channel state
monotonically and never sign two versions of one state. The counter fits that persistence.

### Fees

Commitment and HTLC transaction fees are fixed when they are signed, so their weight is computed
with 661-byte placeholders for every signature. There are no anchors. With variable-size
signatures, zero-fee commitments with a P2A anchor and TRUC would let the fee follow the actual
weight; that is the next step for fees.

A BOLT message is at most 65535 bytes. One `commitment_signed` carries a funding signature and
one signature per HTLC, so 661-byte signatures allow about 97 HTLCs per commitment, which means
at most 48 accepted HTLCs per direction. pqln does not enforce this limit yet; its messages are
JSON lines without the BOLT limit.

### Sizes on chain (2 sat/vB regtest run)

| Transaction | vsize |
|---|---|
| commitment, two balance outputs | 504 vB |
| cooperative close, SHRINCS leaf | 504 vB |
| HTLC-success | 479 vB |
| penalty, two inputs | 528 vB |

## Not done

- The P2MR wallet (`--pq-wallet`) has one address and sees only confirmed coins; it has no
  send command of its own.
- No `channel_reestablish`: a node that restarts during an update round loses the channel.
- Updates are serialized; proposals that cross fail the round.
- The transport is JSON over plain TCP. BOLT 8 uses secp256k1 ECDH; a post-quantum transport
  would need a KEM such as ML-KEM.
- No gossip, routing, BOLT 11 invoices or multi-hop payments. Invoices are
  `pqln:<node_id>:<msat>:<payment_hash>`.
- No `update_fee`, no HTLC-timeout on chain in the tests (the code path exists), no dust
  exposure limits, no reserve.
- The SHRINCS and P-521 code is the unreviewed reference code of the test framework. Do not use
  any of this with real funds.

## License

MIT. See LICENSE.
