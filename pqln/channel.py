"""Transactions of a channel, built from its state, and their signatures.

A channel's state is a dict persisted as JSON. The balances and HTLCs that a
commitment pays are a snapshot:

    {"bal": {"opener": msat, "accepter": msat},
     "htlcs": [{"id", "offerer", "amount_msat", "payment_hash", "cltv_expiry"}]}

Parties are named "opener" and "accepter" in snapshots, so both sides build
byte-identical transactions. "local" and "remote" are relative to this node.

Fees are fixed in advance, so they are sized for the largest signature each
witness can hold: a stateful SHRINCS signature of a depth-8 balanced tree (660
bytes, plus the hash type), never a stateless one (5777)."""
import hashlib

from . import scripts, scripts_hashcover, scripts_hashcover_hybrid
from .fw import (
    KEY_TYPE_SHRINCS,
    LEAF_VERSION_PQC,
    LEAF_VERSION_TAPSCRIPT,
    COutPoint,
    CTransaction,
    CTxIn,
    CTxInWitness,
    CTxOut,
    SIGHASH_ALL,
    SIGHASH_DEFAULT,
    p2mr_control_block,
    p2mr_sighash,
)
from .keys import (
    ECC_SIG_SIZE,
    HASHCOVER_CTX,
    HASHCOVER_KEY_VERSION,
    HASHCOVER_SIG_SIZE,
    PQC_SIG_SIZE,
    SECP_SIG_SIZE,
    verify_ecc,
    verify_hashcover,
    verify_hashcover_hybrid,
    verify_pqc,
)

DUST_LIMIT = 546
SEQUENCE_RBF = 0xfffffffd


def other(party):
    return "accepter" if party == "opener" else "opener"


def key_version(leaf):
    if leaf.version == LEAF_VERSION_TAPSCRIPT:
        return HASHCOVER_KEY_VERSION
    return KEY_TYPE_SHRINCS if leaf.version == LEAF_VERSION_PQC else 0


def hash_type(leaf):
    return SIGHASH_DEFAULT if leaf.version == LEAF_VERSION_TAPSCRIPT else SIGHASH_ALL


def dummy_sig(leaf):
    if leaf.version == LEAF_VERSION_TAPSCRIPT:
        return bytes(HASHCOVER_SIG_SIZE)
    return bytes(PQC_SIG_SIZE if leaf.version == LEAF_VERSION_PQC else ECC_SIG_SIZE)


def dummy_sig_stack(leaf, count=1, hybrid=False):
    """Placeholder witness signature stack for fee estimation (1-of-1 or 2-of-2)."""
    if hybrid:
        return [bytes(HASHCOVER_SIG_SIZE)] * count + [bytes(SECP_SIG_SIZE)] * count
    return [dummy_sig(leaf)] * count


def set_witness(tx, i, stack, leaf):
    while len(tx.wit.vtxinwit) < len(tx.vin):
        tx.wit.vtxinwit.append(CTxInWitness())
    tx.wit.vtxinwit[i].scriptWitness.stack = list(stack) + [bytes(leaf.script), p2mr_control_block(leaf)]


def vsize_with(tx, witnesses):
    """vsize of tx with the given (stack, leaf) witness per input, without changing tx."""
    t = CTransaction(tx)
    for i, (stack, leaf) in enumerate(witnesses):
        set_witness(t, i, stack, leaf)
    return t.get_vsize()


def sighash(tx, spent, i, leaf):
    return p2mr_sighash(tx, spent, hash_type(leaf), i, leaf, key_version=key_version(leaf))


def sighash_secp(tx, spent, i, leaf):
    """BIP 342 sighash (key_version 0, SIGHASH_DEFAULT) for OP_CHECKSIG* in a 0xc0 leaf."""
    return p2mr_sighash(tx, spent, SIGHASH_DEFAULT, i, leaf, key_version=0)


def bip69_key(out):
    return (out["amount"], bytes(out["tree"].scriptPubKey) if out.get("tree") else out["spk"], out.get("cltv", 0))


class Channel:
    def __init__(self, d, keys):
        self.d = d
        self.keys = keys
        self.proposal = d.get("proposal", "delving")
        self.is_hybrid = self.proposal == "hashcover-hybrid"
        self.scripts = {
            "delving": scripts,
            "hashcover": scripts_hashcover,
            "hashcover-hybrid": scripts_hashcover_hybrid,
        }[self.proposal]
        self.me = "opener" if d["is_opener"] else "accepter"
        self.them = other(self.me)

    def sign_pqc(self, role, msg, msg_secp=None):
        """Return our signature for `role`:
        - delving: 661 B (SHRINCS + SIGHASH_ALL)
        - hashcover: 660 B (SHRINCS, SIGHASH_DEFAULT)
        - hashcover-hybrid: 724 B packed as secp_sig (64 B) || shrincs_sig (660 B)."""
        if self.is_hybrid:
            assert msg_secp is not None
            return self.keys.secp[role].sign(msg_secp) + self.keys.shrincs[role].sign(msg, ctx=HASHCOVER_CTX)
        if self.proposal == "hashcover":
            return self.keys.shrincs[role].sign(msg, ctx=HASHCOVER_CTX)
        return self.keys.shrincs[role].sign(msg) + bytes([SIGHASH_ALL])

    def verify_remote_pqc(self, role, msg, sig, msg_secp=None):
        if self.is_hybrid:
            assert msg_secp is not None
            return verify_hashcover_hybrid(self.pub("remote", role), self.pub("remote", f"{role}_secp"),
                                           msg, msg_secp, sig)
        if self.proposal == "hashcover":
            return verify_hashcover(self.pub("remote", role), msg, sig)
        return verify_pqc(self.pub("remote", role), msg, sig)

    def sig_stack_1(self, sig):
        """Witness stack items for a 1-of-1 spend (bottom to top)."""
        if self.is_hybrid:
            return [sig[SECP_SIG_SIZE:], sig[:SECP_SIG_SIZE]]
        return [sig]

    def sig_stack_2(self, sig1, sig2):
        """Witness stack items for a 2-of-2 spend where sig1 is key 1 and sig2 is key 2."""
        if self.is_hybrid:
            return [sig2[SECP_SIG_SIZE:], sig1[SECP_SIG_SIZE:], sig2[:SECP_SIG_SIZE], sig1[:SECP_SIG_SIZE]]
        return [sig2, sig1]

    # ---- keys ----
    def pub(self, side, role):
        return bytes.fromhex(self.d[side + "_keys"][role])

    def side_of(self, party):
        return "local" if party == self.me else "remote"

    def delay_of(self, side):
        """The blocks the holder `side` waits for its own outputs (set by the other side)."""
        return self.d[side + "_delay"]

    # ---- funding ----
    def funding_info(self):
        if self.is_hybrid:
            return self.scripts.funding_tree(self.pub("local", "funding"), self.pub("remote", "funding"),
                                             self.pub("local", "funding_secp"), self.pub("remote", "funding_secp"))
        if self.proposal == "hashcover":
            return self.scripts.funding_tree(self.pub("local", "funding"), self.pub("remote", "funding"))
        return self.scripts.funding_tree(self.pub("local", "funding"), self.pub("remote", "funding"),
                                         self.pub("local", "funding_ecc"), self.pub("remote", "funding_ecc"))

    def funding_txout(self):
        return CTxOut(self.d["funding_sat"], self.funding_info().scriptPubKey)

    def funding_outpoint(self):
        return COutPoint(int(self.d["funding_txid"], 16), self.d["funding_vout"])

    def local_first(self):
        return self.scripts.funding_order(self.pub("local", "funding"), self.pub("remote", "funding"))

    def funding_witness(self, local_sig, remote_sig):
        """The stack for the 2-of-2 funding script."""
        sig1, sig2 = (local_sig, remote_sig) if self.local_first() else (remote_sig, local_sig)
        return self.sig_stack_2(sig1, sig2)

    # ---- commitments ----
    def obscure(self):
        o = self.pub("local" if self.me == "opener" else "remote", "payment")
        a = self.pub("remote" if self.me == "opener" else "local", "payment")
        return int.from_bytes(hashlib.sha256(o + a).digest()[-6:], "big")

    def commitment_number_of(self, tx):
        if len(tx.vin) != 1 or tx.vin[0].nSequence >> 24 != 0x80 or tx.nLockTime >> 24 != 0x20:
            return None
        obscured = ((tx.vin[0].nSequence & 0xffffff) << 24) | (tx.nLockTime & 0xffffff)
        return obscured ^ self.obscure()

    def htlc_tree(self, holder, h, rev_hash):
        hp = self.me if holder == "local" else self.them
        cp_side = "remote" if holder == "local" else "local"
        ph = bytes.fromhex(h["payment_hash"])
        if self.is_hybrid:
            if h["offerer"] == hp:
                return self.scripts.offered_htlc_tree(
                    ph, self.pub(holder, "htlc"), self.pub(holder, "htlc_secp"),
                    self.pub(cp_side, "htlc"), self.pub(cp_side, "htlc_secp"),
                    rev_hash, self.pub(cp_side, "revocation"), self.pub(cp_side, "revocation_secp"))
            return self.scripts.received_htlc_tree(
                ph, h["cltv_expiry"], self.pub(holder, "htlc"), self.pub(holder, "htlc_secp"),
                self.pub(cp_side, "htlc"), self.pub(cp_side, "htlc_secp"),
                rev_hash, self.pub(cp_side, "revocation"), self.pub(cp_side, "revocation_secp"))
        if h["offerer"] == hp:
            return self.scripts.offered_htlc_tree(ph, self.pub(holder, "htlc"), self.pub(cp_side, "htlc"),
                                                  rev_hash, self.pub(cp_side, "revocation"))
        return self.scripts.received_htlc_tree(ph, h["cltv_expiry"], self.pub(holder, "htlc"), self.pub(cp_side, "htlc"),
                                               rev_hash, self.pub(cp_side, "revocation"))

    def delayed_tree(self, holder, rev_hash):
        cp_side = "remote" if holder == "local" else "local"
        if self.is_hybrid:
            return self.scripts.to_local_tree(
                self.pub(holder, "delayed"), self.pub(holder, "delayed_secp"),
                self.delay_of(holder), rev_hash,
                self.pub(cp_side, "revocation"), self.pub(cp_side, "revocation_secp"))
        return self.scripts.to_local_tree(self.pub(holder, "delayed"), self.delay_of(holder), rev_hash,
                                          self.pub(cp_side, "revocation"))

    def remote_tree(self, cp_side):
        if self.is_hybrid:
            return self.scripts.to_remote_tree(self.pub(cp_side, "payment"), self.pub(cp_side, "payment_secp"))
        if self.proposal == "hashcover":
            return self.scripts.to_remote_tree(self.pub(cp_side, "payment"))
        return self.scripts.to_remote_tree(self.pub(cp_side, "payment"), self.pub(cp_side, "payment_ecc"))

    def htlc_tx_fee(self, holder, h, rev_hash):
        hp = self.me if holder == "local" else self.them
        offered = h["offerer"] == hp
        htree = self.htlc_tree(holder, h, rev_hash)
        leaf = htree.leaves["timeout" if offered else "success"]
        tx = CTransaction()
        tx.vin = [CTxIn(COutPoint(0, 0), nSequence=0)]
        tx.vout = [CTxOut(0, self.delayed_tree(holder, rev_hash).scriptPubKey)]
        stack = dummy_sig_stack(leaf, 2, hybrid=self.is_hybrid) + ([] if offered else [bytes(32)])
        return self.d["feerate"] * vsize_with(tx, [(stack, leaf)])

    def commitment(self, holder, n, snap, rev_hash):
        """The commitment transaction of `holder` ("local" or "remote") number n, and
        what each of its outputs is, in output order."""
        hp = self.me if holder == "local" else self.them
        cp = other(hp)
        cp_side = "remote" if holder == "local" else "local"
        outs = []
        for h in snap["htlcs"]:
            amount = h["amount_msat"] // 1000
            if amount - self.htlc_tx_fee(holder, h, rev_hash) < self.d["dust_limit"]:
                continue  # trimmed: its amount goes to fees
            outs.append({"kind": "htlc", "htlc": h, "amount": amount, "cltv": h["cltv_expiry"],
                         "tree": self.htlc_tree(holder, h, rev_hash)})
        local_tree = self.delayed_tree(holder, rev_hash)
        remote_tree = self.remote_tree(cp_side)

        tx = CTransaction()
        tx.version = 2
        obscured = n ^ self.obscure()
        tx.vin = [CTxIn(self.funding_outpoint(), nSequence=(0x80 << 24) | ((obscured >> 24) & 0xffffff))]
        tx.nLockTime = (0x20 << 24) | (obscured & 0xffffff)
        # The fee is set by the weight with both balance outputs and every untrimmed HTLC.
        tx.vout = [CTxOut(0, o["tree"].scriptPubKey) for o in outs] + \
                  [CTxOut(0, local_tree.scriptPubKey), CTxOut(0, remote_tree.scriptPubKey)]
        leaf = self.funding_info().leaves["pqc"]
        fee = self.d["feerate"] * vsize_with(tx, [(dummy_sig_stack(leaf, 2, hybrid=self.is_hybrid), leaf)])

        bal = {p: snap["bal"][p] // 1000 for p in ("opener", "accepter")}
        if bal["opener"] < fee:
            raise ValueError(f"opener cannot pay the commitment fee of {fee} sat")
        bal["opener"] -= fee
        if bal[hp] >= self.d["dust_limit"]:
            outs.append({"kind": "to_local", "amount": bal[hp], "tree": local_tree})
        if bal[cp] >= self.d["dust_limit"]:
            outs.append({"kind": "to_remote", "amount": bal[cp], "tree": remote_tree})
        outs.sort(key=bip69_key)
        tx.vout = [CTxOut(o["amount"], o["tree"].scriptPubKey) for o in outs]
        return tx, outs

    def commitment_sighash(self, tx):
        return sighash(tx, [self.funding_txout()], 0, self.funding_info().leaves["pqc"])

    def commitment_sighash_secp(self, tx):
        return sighash_secp(tx, [self.funding_txout()], 0, self.funding_info().leaves["pqc"]) if self.is_hybrid else None

    def htlc_txs(self, holder, commit_tx, outs, rev_hash):
        """HTLC-timeout and HTLC-success transactions of a commitment, by HTLC id."""
        hp = self.me if holder == "local" else self.them
        res = {}
        for i, o in enumerate(outs):
            if o["kind"] != "htlc":
                continue
            h = o["htlc"]
            offered = h["offerer"] == hp
            tx = CTransaction()
            tx.version = 2
            tx.vin = [CTxIn(COutPoint(commit_tx.txid_int, i), nSequence=0)]
            fee = self.htlc_tx_fee(holder, h, rev_hash)
            tx.vout = [CTxOut(o["amount"] - fee, self.delayed_tree(holder, rev_hash).scriptPubKey)]
            tx.nLockTime = h["cltv_expiry"] if offered else 0
            leaf = o["tree"].leaves["timeout" if offered else "success"]
            res[h["id"]] = {"tx": tx, "vout": i, "leaf": leaf, "offered": offered,
                            "spent": commit_tx.vout[i], "htlc": h}
        return res

    def htlc_sighash(self, htx):
        return sighash(htx["tx"], [htx["spent"]], 0, htx["leaf"])

    def htlc_sighash_secp(self, htx):
        return sighash_secp(htx["tx"], [htx["spent"]], 0, htx["leaf"]) if self.is_hybrid else None

    def sign_remote_commitment(self, n, snap, rev_hash):
        """Our signatures for the counterparty's commitment n: one of the funding
        input, one of each HTLC transaction."""
        tx, outs = self.commitment("remote", n, snap, rev_hash)
        sig = self.sign_pqc("funding", self.commitment_sighash(tx), self.commitment_sighash_secp(tx))
        htlc_sigs = {}
        for hid, htx in sorted(self.htlc_txs("remote", tx, outs, rev_hash).items()):
            htlc_sigs[str(hid)] = self.sign_pqc("htlc", self.htlc_sighash(htx), self.htlc_sighash_secp(htx)).hex()
        return tx, sig, htlc_sigs

    def verify_local_commitment(self, n, snap, sig, htlc_sigs):
        rev_hash = self.keys.revocation_hash(n)
        tx, outs = self.commitment("local", n, snap, rev_hash)
        if not self.verify_remote_pqc("funding", self.commitment_sighash(tx), sig, self.commitment_sighash_secp(tx)):
            raise ValueError(f"bad signature for our commitment {n}")
        htxs = self.htlc_txs("local", tx, outs, rev_hash)
        if set(map(int, htlc_sigs)) != set(htxs):
            raise ValueError("HTLC signatures do not match the HTLC outputs")
        for hid, htx in htxs.items():
            if not self.verify_remote_pqc("htlc", self.htlc_sighash(htx), bytes.fromhex(htlc_sigs[str(hid)]),
                                          self.htlc_sighash_secp(htx)):
                raise ValueError(f"bad signature for the HTLC transaction of HTLC {hid}")
        return tx

    def signed_local_commitment(self, lc):
        """Our commitment from a stored local_commit, with both signatures. Signs it:
        a SHRINCS signature, so call only to broadcast."""
        rev_hash = self.keys.revocation_hash(lc["n"])
        tx, outs = self.commitment("local", lc["n"], lc["snap"], rev_hash)
        local_sig = self.sign_pqc("funding", self.commitment_sighash(tx), self.commitment_sighash_secp(tx))
        set_witness(tx, 0, self.funding_witness(local_sig, bytes.fromhex(lc["sig"])), self.funding_info().leaves["pqc"])
        return tx, outs

    def signed_htlc_tx(self, lc, htx, preimage=None):
        """Our HTLC transaction with the counterparty's stored signature and ours."""
        remote_sig = bytes.fromhex(lc["htlc_sigs"][str(htx["htlc"]["id"])])
        local_sig = self.sign_pqc("htlc", self.htlc_sighash(htx), self.htlc_sighash_secp(htx))
        # timeout/success: holder is key 1, remote is key 2; preimage on top for success.
        stack = self.sig_stack_2(local_sig, remote_sig) + ([] if htx["offered"] else [preimage])
        tx = CTransaction(htx["tx"])
        set_witness(tx, 0, stack, htx["leaf"])
        return tx

    # ---- cooperative close ----
    def closing_tx(self, fee):
        snap = self.d["snap"]
        assert not snap["htlcs"]
        outs = []
        for party in ("opener", "accepter"):
            amount = snap["bal"][party] // 1000 - (fee if party == "opener" else 0)
            if amount >= self.d["dust_limit"]:
                spk = bytes.fromhex(self.d["shutdown"][party])
                outs.append({"amount": amount, "spk": spk})
        outs.sort(key=bip69_key)
        tx = CTransaction()
        tx.version = 2
        tx.vin = [CTxIn(self.funding_outpoint(), nSequence=SEQUENCE_RBF)]
        tx.vout = [CTxOut(o["amount"], o["spk"]) for o in outs]
        return tx

    def closing_fee(self, leaf_name):
        leaf = self.funding_info().leaves[leaf_name]
        tx = self.closing_tx(0)
        return self.d["feerate"] * vsize_with(tx, [(dummy_sig_stack(leaf, 2, hybrid=self.is_hybrid and leaf_name == "pqc"), leaf)])

    def closing_sign(self, tx, leaf_name):
        leaf = self.funding_info().leaves[leaf_name]
        m = sighash(tx, [self.funding_txout()], 0, leaf)
        if leaf_name == "pqc":
            ms = sighash_secp(tx, [self.funding_txout()], 0, leaf) if self.is_hybrid else None
            return self.sign_pqc("funding", m, ms)
        return self.keys.p521["funding_ecc"].sign(m) + bytes([SIGHASH_ALL])

    def closing_verify(self, tx, leaf_name, sig):
        leaf = self.funding_info().leaves[leaf_name]
        m = sighash(tx, [self.funding_txout()], 0, leaf)
        if leaf_name == "pqc":
            ms = sighash_secp(tx, [self.funding_txout()], 0, leaf) if self.is_hybrid else None
            return self.verify_remote_pqc("funding", m, sig, ms)
        return verify_ecc(self.pub("remote", "funding_ecc"), m, sig)


def build_sweep(inputs, dest_spk, feerate):
    """A transaction spending P2MR outputs to dest_spk.

    Each input is a dict: txid (hex), vout, txout (CTxOut), leaf, sequence,
    signer (sighash[, sighash_secp] -> witness signature stack items or bytes),
    top (elements pushed above the signature(s), such as a preimage), and
    optionally cltv and hybrid (bool)."""
    tx = CTransaction()
    tx.version = 2
    tx.vin = [CTxIn(COutPoint(int(i["txid"], 16), i["vout"]), nSequence=i["sequence"]) for i in inputs]
    tx.nLockTime = max([i.get("cltv", 0) for i in inputs])
    total = sum(i["txout"].nValue for i in inputs)
    tx.vout = [CTxOut(0, dest_spk)]
    fee = feerate * vsize_with(tx, [(dummy_sig_stack(i["leaf"], 1, hybrid=i.get("hybrid", False)) + i["top"], i["leaf"]) for i in inputs])
    if total - fee < DUST_LIMIT:
        raise ValueError(f"sweep of {total} sat cannot pay its fee of {fee} sat")
    tx.vout[0].nValue = total - fee
    spent = [i["txout"] for i in inputs]
    for n, i in enumerate(inputs):
        m = sighash(tx, spent, n, i["leaf"])
        if i.get("hybrid"):
            sig_items = i["signer"](m, sighash_secp(tx, spent, n, i["leaf"]))
        else:
            s = i["signer"](m)
            sig_items = list(s) if isinstance(s, (list, tuple)) else [s]
        set_witness(tx, n, sig_items + i["top"], i["leaf"])
    return tx

