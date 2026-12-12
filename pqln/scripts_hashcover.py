"""P2MR script trees of a HashCover channel (leaf version 0xc0, OP_CHECKSHRINCS*).

Under HashCover (BIP 360 0.13.0 + bip-checkshrincs), P2MR leaves of version 0xc0
run BIP 342 tapscript at every tree depth, including single-leaf trees (m = 0,
1-byte control block 0xc1). Keys are bare 48-byte SHRINCS public keys checked by
OP_CHECKSHRINCS / OP_CHECKSHRINCSVERIFY.

Unlike the Delving proposal, HashCover has no Tripwire and no P-521 leaf version.
Single-leaf outputs (funding, to_remote, and the node's P2MR wallet) therefore
have no elliptic-curve spend path and save a 32-byte Merkle sibling on every spend.

Revocation still uses a hashlock plus a static counterparty revocation key, because
SHRINCS keys cannot be tweaked."""
from .fw import (
    LEAF_VERSION_TAPSCRIPT,
    CScript,
    OP_CHECKLOCKTIMEVERIFY,
    OP_CHECKSEQUENCEVERIFY,
    OP_CHECKSHRINCS,
    OP_CHECKSHRINCSVERIFY,
    OP_DROP,
    OP_EQUALVERIFY,
    OP_SHA256,
    OP_SIZE,
    p2mr_construct,
)


def tree(leaves):
    """A HashCover P2MR tree of 0xc0 tapscript leaves (single-leaf trees allowed)."""
    info = p2mr_construct(leaves)
    assert len(info.leaves) >= 1
    for leaf in info.leaves.values():
        assert leaf.version == LEAF_VERSION_TAPSCRIPT
    return info


def multisig2(k1, k2):
    return CScript([k1, OP_CHECKSHRINCSVERIFY, k2, OP_CHECKSHRINCS])


def funding_tree(pqc_a, pqc_b):
    """Single-leaf 2-of-2 SHRINCS funding output. Parties are ordered by key."""
    if pqc_b < pqc_a:
        pqc_a, pqc_b = pqc_b, pqc_a
    return tree([
        ("pqc", multisig2(pqc_a, pqc_b), LEAF_VERSION_TAPSCRIPT),
    ])


def funding_order(pqc_local, pqc_remote):
    """True if the local key is the first key of the funding script."""
    return pqc_local < pqc_remote


def revoke_leaf(revocation_hash, revocation_key):
    return ("revoke", CScript([OP_SHA256, revocation_hash, OP_EQUALVERIFY, revocation_key, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT)


def to_local_tree(delayed_key, delay, revocation_hash, revocation_key):
    """The holder's balance after `delay` blocks, or the counterparty's at once
    with the holder's per-commitment secret. Also the output of HTLC transactions."""
    return tree([
        ("delayed", CScript([delay, OP_CHECKSEQUENCEVERIFY, OP_DROP, delayed_key, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
        revoke_leaf(revocation_hash, revocation_key),
    ])


def to_remote_tree(payment_key):
    """Single-leaf SHRINCS output paying the counterparty."""
    return tree([
        ("pqc", CScript([payment_key, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
    ])


def offered_htlc_tree(payment_hash, holder_htlc, remote_htlc, revocation_hash, revocation_key):
    """An HTLC the holder offered: the counterparty takes it with the preimage, or
    the holder takes it back through an HTLC-timeout transaction both signed."""
    return tree([
        ("success", CScript([OP_SIZE, 32, OP_EQUALVERIFY, OP_SHA256, payment_hash, OP_EQUALVERIFY, remote_htlc, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
        [("timeout", multisig2(holder_htlc, remote_htlc), LEAF_VERSION_TAPSCRIPT),
         revoke_leaf(revocation_hash, revocation_key)],
    ])


def received_htlc_tree(payment_hash, cltv_expiry, holder_htlc, remote_htlc, revocation_hash, revocation_key):
    """An HTLC offered to the holder: the holder takes it with the preimage through
    an HTLC-success transaction both signed, or the counterparty takes it back
    after cltv_expiry."""
    return tree([
        ("success", CScript([OP_SIZE, 32, OP_EQUALVERIFY, OP_SHA256, payment_hash, OP_EQUALVERIFY,
                             holder_htlc, OP_CHECKSHRINCSVERIFY, remote_htlc, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
        [("timeout", CScript([cltv_expiry, OP_CHECKLOCKTIMEVERIFY, OP_DROP, remote_htlc, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
         revoke_leaf(revocation_hash, revocation_key)],
    ])
