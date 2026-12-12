"""Channel keys: SHRINCS keys with a durable signing counter, and P-521 keys.

SHRINCS is stateful. Signing two different messages with the same key and counter
lets anyone who sees both signatures forge. Every signature here first writes the
next counter to disk (fsync, then rename), then signs with the old one. A crash
between the two burns a counter and never reuses one. The state file also logs
the SHA-256 of every message signed, by counter, so reuse can be audited."""
import hashlib
import json
import os
import threading

from . import musig2
from .fw import (
    KEY_TYPE_HYBRID,
    KEY_TYPE_HYBRID_SECP256K1,
    KEY_TYPE_SHRINCS,
    generate_secp256k1_key,
    p521,
    shrincs,
    sign_secp256k1,
    verify_schnorr,
)

# Balanced FXMSS tree of depth 8: 256 stateful signatures, each 660 bytes.
STRUCTURE = bytes([1, 8])
CAPACITY = 256
SHRINCS_SIG_SIZE = 660
SHRINCS_STATELESS_SIG_SIZE = 5777
# Signatures as pushed in Dual-Leaf P2MR PQC (0xc2) leaves (mandatory hash type byte).
PQC_SIG_SIZE = SHRINCS_SIG_SIZE + 1
PQC_HYBRID_03_SIG_SIZE = 132 + SHRINCS_SIG_SIZE + 1
PQC_HYBRID_07_SIG_SIZE = 64 + 132 + SHRINCS_SIG_SIZE + 1
# A signature as pushed in a Hashcover (0xc0) leaf: bare SHRINCS signature (SIGHASH_DEFAULT).
HASHCOVER_SIG_SIZE = SHRINCS_SIG_SIZE
HASHCOVER_CTX = b"bitcoin/tapscript"
HASHCOVER_KEY_VERSION = 0x03
# BIP 340 Schnorr signature (SIGHASH_DEFAULT) for Hashcover secp256k1 script hybrids.
SECP_SIG_SIZE = 64
# A P-521 signature with an explicit hash type, in the Dual-Leaf P2MR ECC (0xc4) leaf version.
ECC_SIG_SIZE = 133

SHRINCS_ROLES = ("funding", "htlc", "delayed", "payment", "revocation")
P521_ROLES = ("funding_ecc", "payment_ecc")


class StateExhausted(Exception):
    pass


def _atomic_write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    dirfd = os.open(os.path.dirname(path) or ".", os.O_RDONLY)
    try:
        os.fsync(dirfd)
    finally:
        os.close(dirfd)


class ShrincsSigner:
    """A SHRINCS key whose counter is persisted before each signature."""

    def __init__(self, path, seed48):
        self.path = path
        self.lock = threading.Lock()
        if os.path.exists(path):
            with open(path) as f:
                st = json.load(f)
            self.seckey = bytes.fromhex(st["seckey"])
            self.pubkey = bytes.fromhex(st["pubkey"])
            self.next = st["next"]
            self.log = st["log"]
        else:
            result = shrincs.shrincs_keygen(seed48, STRUCTURE)
            assert isinstance(result, tuple), result
            self.seckey, self.pubkey = result
            self.next = 0
            self.log = []
            self._persist()

    def _persist(self):
        _atomic_write(self.path, json.dumps({
            "seckey": self.seckey.hex(),
            "pubkey": self.pubkey.hex(),
            "structure": STRUCTURE.hex(),
            "next": self.next,
            "log": self.log,
        }, indent=1))

    @property
    def pqc_pubkey(self):
        """The key as it appears in a script of the PQC leaf version (type 0x01, 49 bytes)."""
        return bytes([KEY_TYPE_SHRINCS]) + self.pubkey

    def sign(self, msg, ctx=b"", *, stateless=False):
        """A SHRINCS signature of msg under ctx (no hash type byte).

        When stateless=False (default), persists the next counter before signing.
        When stateless=True, uses the SLH-DSA stateless fallback (5,777 B)."""
        if stateless:
            sig = shrincs.shrincs_sign(msg, ctx, self.seckey, None, None)
            assert isinstance(sig, bytes) and len(sig) == SHRINCS_STATELESS_SIG_SIZE, len(sig)
            return sig
        with self.lock:
            ctr = self.next
            if ctr >= CAPACITY:
                raise StateExhausted(f"{self.path}: all {CAPACITY} stateful signatures used")
            self.next = ctr + 1
            self.log.append([ctr, hashlib.sha256(ctx + msg).hexdigest()])
            self._persist()
        sig = shrincs.shrincs_sign(msg, ctx, self.seckey, ctr, None)
        assert isinstance(sig, bytes), sig
        assert len(sig) == SHRINCS_SIG_SIZE, len(sig)
        return sig


def verify_pqc(pqc_pubkey, msg, sig_with_ht):
    """Check a signature, as pushed, for a 49-byte SHRINCS key of the PQC leaf version."""
    if len(pqc_pubkey) != 49 or pqc_pubkey[0] != KEY_TYPE_SHRINCS or len(sig_with_ht) < 2:
        return False
    return shrincs.shrincs_verify(msg, sig_with_ht[:-1], b"", pqc_pubkey[1:])


def verify_dual_leaf_0x03(pqc_pubkey, msg, sig_with_ht):
    """Check a chained 0x03 (SHRINCS + P-521) signature: p521_132 || shrincs || ht."""
    if len(pqc_pubkey) != 115 or pqc_pubkey[0] != KEY_TYPE_HYBRID or len(sig_with_ht) < 134:
        return False
    shrincs_pk, p521_pk = pqc_pubkey[1:49], pqc_pubkey[49:115]
    p521_sig, shrincs_sig = sig_with_ht[:132], sig_with_ht[132:-1]
    return (p521.verify_schnorr(p521_pk, p521_sig, msg)
            and shrincs.shrincs_verify(msg + p521_sig, shrincs_sig, b"", shrincs_pk))


def verify_dual_leaf_0x07(pqc_pubkey, msg, sig_with_ht):
    """Check a chained 0x07 (SHRINCS + P-521 + secp256k1) signature: secp_64 || p521_132 || shrincs || ht."""
    if len(pqc_pubkey) != 147 or pqc_pubkey[0] != KEY_TYPE_HYBRID_SECP256K1 or len(sig_with_ht) < 198:
        return False
    shrincs_pk, p521_pk, secp_pk = pqc_pubkey[1:49], pqc_pubkey[49:115], pqc_pubkey[115:147]
    secp_sig, p521_sig, shrincs_sig = sig_with_ht[:64], sig_with_ht[64:196], sig_with_ht[196:-1]
    return (verify_schnorr(secp_pk, secp_sig, msg)
            and p521.verify_schnorr(p521_pk, p521_sig, msg + secp_sig)
            and shrincs.shrincs_verify(msg + secp_sig + p521_sig, shrincs_sig, b"", shrincs_pk))


def verify_hashcover(pubkey, msg, sig):
    """Check a SIGHASH_DEFAULT signature, as pushed, for a bare 48-byte Hashcover SHRINCS key."""
    if len(pubkey) != 48 or len(sig) not in (HASHCOVER_SIG_SIZE, SHRINCS_STATELESS_SIG_SIZE):
        return False
    return shrincs.shrincs_verify(msg, sig, HASHCOVER_CTX, pubkey)


class Secp256k1Key:
    def __init__(self, seed):
        self.seckey, self.pubkey = generate_secp256k1_key(seed)
        self.compressed = musig2.compressed_pubkey(self.seckey)

    def sign(self, msg):
        return sign_secp256k1(self.seckey, msg)


def verify_secp(pubkey, msg, sig):
    if len(pubkey) == 33:
        pubkey = pubkey[1:]
    if len(pubkey) != 32 or len(sig) != SECP_SIG_SIZE:
        return False
    return verify_schnorr(pubkey, sig, msg)


def verify_hashcover_hybrid(shrincs_pub, secp_pub, msg_shrincs, msg_secp, packed_sig):
    """Check a packed Hashcover hybrid signature: secp_sig (64 B) || shrincs_sig."""
    if len(packed_sig) < SECP_SIG_SIZE + 2:
        return False
    return (verify_secp(secp_pub, msg_secp, packed_sig[:SECP_SIG_SIZE])
            and verify_hashcover(shrincs_pub, msg_shrincs, packed_sig[SECP_SIG_SIZE:]))


class P521Key:
    def __init__(self, seed):
        self.seckey, self.pubkey = p521.generate_key(seed)

    def sign(self, msg):
        return p521.sign_schnorr(self.seckey, msg)


def verify_ecc(pubkey, msg, sig_with_ht):
    if len(sig_with_ht) != ECC_SIG_SIZE:
        return False
    return p521.verify_schnorr(pubkey, sig_with_ht[:-1], msg)


class ChannelKeys:
    """The keys of one side of one channel, derived from the node seed and a channel index."""

    def __init__(self, node_seed, keydir, index):
        os.makedirs(keydir, exist_ok=True)
        self.index = index
        self.shrincs = {}
        for role in SHRINCS_ROLES:
            seed = hashlib.sha384(node_seed + b"pqln/shrincs/" + role.encode() + index.to_bytes(4, "big")).digest()
            self.shrincs[role] = ShrincsSigner(os.path.join(keydir, f"{index}-{role}.json"), seed)
        self.p521 = {}
        for role in P521_ROLES:
            seed = hashlib.sha256(node_seed + b"pqln/p521/" + role.encode() + index.to_bytes(4, "big")).digest()
            self.p521[role] = P521Key(seed)
        self.p521_pqc = {}
        for role in SHRINCS_ROLES:
            seed = hashlib.sha256(node_seed + b"pqln/p521_pqc/" + role.encode() + index.to_bytes(4, "big")).digest()
            self.p521_pqc[role] = P521Key(seed)
        self.secp = {}
        for role in SHRINCS_ROLES:
            seed = hashlib.sha256(node_seed + b"pqln/secp256k1/" + role.encode() + index.to_bytes(4, "big")).digest()
            self.secp[role] = Secp256k1Key(seed)
        self.percommit_seed = hashlib.sha256(node_seed + b"pqln/percommit/" + index.to_bytes(4, "big")).digest()

    def per_commitment_secret(self, n):
        import hmac
        return hmac.new(self.percommit_seed, n.to_bytes(8, "big"), hashlib.sha256).digest()

    def revocation_hash(self, n):
        return hashlib.sha256(self.per_commitment_secret(n)).digest()

    def public(self, proposal="dual-leaf"):
        if proposal == "hashcover":
            return {role: s.pubkey.hex() for role, s in self.shrincs.items()}
        if proposal == "hashcover-hybrid":
            pub = {role: s.pubkey.hex() for role, s in self.shrincs.items()}
            pub.update({f"{role}_secp": k.pubkey.hex() for role, k in self.secp.items()})
            return pub
        if proposal == "hashcover-musig2":
            pub = {role: s.pubkey.hex() for role, s in self.shrincs.items()}
            pub.update({f"{role}_secp": k.compressed.hex() for role, k in self.secp.items()})
            return pub
        if proposal == "dual-leaf-0x03":
            pub = {role: (bytes([KEY_TYPE_HYBRID]) + s.pubkey + self.p521_pqc[role].pubkey).hex()
                   for role, s in self.shrincs.items()}
            pub.update({role: k.pubkey.hex() for role, k in self.p521.items()})
            return pub
        if proposal == "dual-leaf-0x07":
            pub = {role: (bytes([KEY_TYPE_HYBRID_SECP256K1]) + s.pubkey + self.p521_pqc[role].pubkey
                          + self.secp[role].pubkey).hex()
                   for role, s in self.shrincs.items()}
            pub.update({role: k.pubkey.hex() for role, k in self.p521.items()})
            return pub
        pub = {role: s.pqc_pubkey.hex() for role, s in self.shrincs.items()}
        pub.update({role: k.pubkey.hex() for role, k in self.p521.items()})
        return pub
