"""A one-address P2MR wallet, so a channel can be funded without a secp256k1 signature.

In Delving mode, the address is a P2MR tree of two leaves: `<SHRINCS key> CHECKSIG`
(0xc2 PQC leaf) and `<P-521 key> CHECKSIG` (0xc4 ECC leaf, never used here).
In HashCover mode, the address is a single-leaf 0xc0 P2MR tree:
`<SHRINCS key> OP_CHECKSHRINCS` (1-byte control block 0xc1).

Coins are found with bitcoind's `scantxoutset`, so only confirmed coins count.
Inputs are signed through the SHRINCS leaf with a counter-persisted key."""
import hashlib
import os

from . import scripts, scripts_hashcover
from .channel import DUST_LIMIT, dummy_sig, set_witness, sighash, vsize_with
from .fw import (
    LEAF_VERSION_ECC,
    LEAF_VERSION_PQC,
    LEAF_VERSION_TAPSCRIPT,
    COutPoint,
    CScript,
    CTransaction,
    CTxIn,
    CTxOut,
    OP_CHECKSHRINCS,
    OP_CHECKSIG,
    SIGHASH_ALL,
)
from .keys import HASHCOVER_CTX, P521Key, ShrincsSigner

SEQUENCE_RBF = 0xfffffffd


class PqWallet:
    def __init__(self, node_seed, keydir, rpc, proposal="delving"):
        os.makedirs(keydir, exist_ok=True)
        self.rpc = rpc
        self.proposal = proposal
        state_name = "wallet-shrincs.json" if proposal == "delving" else f"wallet-shrincs-{proposal}.json"
        seed_tag = b"pqln/wallet/shrincs" if proposal == "delving" else f"pqln/wallet/shrincs/{proposal}".encode()
        self.shrincs = ShrincsSigner(os.path.join(keydir, state_name),
                                     hashlib.sha384(node_seed + seed_tag).digest())
        if proposal == "hashcover":
            self.p521 = None
            self.tree = scripts_hashcover.tree([
                ("pqc", CScript([self.shrincs.pubkey, OP_CHECKSHRINCS]), LEAF_VERSION_TAPSCRIPT),
            ])
        else:
            self.p521 = P521Key(hashlib.sha256(node_seed + b"pqln/wallet/p521").digest())
            self.tree = scripts.tree([
                ("pqc", CScript([self.shrincs.pqc_pubkey, OP_CHECKSIG]), LEAF_VERSION_PQC),
                ("ecc", CScript([self.p521.pubkey, OP_CHECKSIG]), LEAF_VERSION_ECC),
            ])
        self.spk = bytes(self.tree.scriptPubKey)
        self.reserved = set()

    def address(self):
        return self.rpc.decodescript(self.spk.hex())["address"]

    def utxos(self):
        res = self.rpc.scantxoutset("start", [f"raw({self.spk.hex()})"])
        return [u for u in res["unspents"] if (u["txid"], u["vout"]) not in self.reserved]

    def balance(self):
        return sum(round(u["amount"] * 1e8) for u in self.utxos())

    def fund(self, outputs, feerate):
        """An unsigned transaction paying `outputs` (CTxOut) from this wallet, with
        change back to it, and the outputs it spends. Reserves the coins."""
        leaf = self.tree.leaves["pqc"]
        coins = sorted(self.utxos(), key=lambda u: -u["amount"])
        need = sum(o.nValue for o in outputs)
        tx = CTransaction()
        tx.version = 2
        tx.vout = list(outputs) + [CTxOut(0, self.spk)]
        chosen = []
        for u in coins:
            chosen.append(u)
            tx.vin = [CTxIn(COutPoint(int(c["txid"], 16), c["vout"]), nSequence=SEQUENCE_RBF) for c in chosen]
            have = sum(round(c["amount"] * 1e8) for c in chosen)
            fee = feerate * vsize_with(tx, [([dummy_sig(leaf)], leaf)] * len(chosen))
            if have >= need + fee:
                break
        else:
            raise ValueError(f"P2MR wallet has {sum(round(c['amount'] * 1e8) for c in coins)} sat, needs {need} plus fees")
        change = have - need - fee
        if change < DUST_LIMIT:
            tx.vout.pop()
        else:
            tx.vout[-1].nValue = change
        spent = [CTxOut(round(c["amount"] * 1e8), self.spk) for c in chosen]
        self.reserved.update((c["txid"], c["vout"]) for c in chosen)
        return tx, spent

    def sign(self, tx, spent):
        leaf = self.tree.leaves["pqc"]
        for i in range(len(tx.vin)):
            m = sighash(tx, spent, i, leaf)
            if self.proposal == "hashcover":
                sig = self.shrincs.sign(m, ctx=HASHCOVER_CTX)
            else:
                sig = self.shrincs.sign(m) + bytes([SIGHASH_ALL])
            set_witness(tx, i, [sig], leaf)
        return tx
