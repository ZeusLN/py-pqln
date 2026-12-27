# py-pqln on Hashstone

On 2026-12-23 SHRINCSnet relaunched from genesis to run [Hashstone](https://hashstone.org/) (BIP 360 P2MR
plus bip-tapscript-c2, node [shrincsnet/bitcoin-dev `hashstone-pr7-signet`](https://github.com/shrincsnet/bitcoin-dev/tree/hashstone-pr7-signet)
at `8067cc7`). The proposals py-pqln was written for (Dual-Leaf P2MR and Hashcover) do not exist on the new
chain, so py-pqln could no longer open channels there. This page says what changed on the network and
what changed here.

Test coins only. The consensus code and this channel code are unreviewed.

---

## 1. What changed on SHRINCSnet

| | Previous chain (retired) | Hashstone chain (since 2026-12-23) |
|---|---|---|
| Signet challenge | `512103e3156319…51ae` | `512103ccf12d97810579693a7dc0b44666bd89cb6b04a7f08a01cf10bceb2388d94c9a51ae` |
| Network magic / chain dir | `2dae4e98` / `signet/` | `792cf696` / `signet_792cf696/` |
| Node | `52785a9` and older | [`hashstone-pr7-signet`](https://github.com/shrincsnet/bitcoin-dev/tree/hashstone-pr7-signet) `8067cc7` (bitcoin-hashstone/bitcoin#7) |
| SHRINCS keys | typed `0x01 ‖ key` (49 B) in `0xc2` "PQC" leaves; `OP_CHECKSHRINCS*` in `0xc0` (Hashcover) | bare 48 B keys checked by `OP_CHECKSIG*` in `0xc2` leaves (bip-tapscript-c2) |
| Signature message | key_version = key type byte | BIP 342's, leaf version `0xc2`, key_version `0x03`, context `bitcoin/tapscript` |
| `0xc4` leaves | P-521 ECC leaf | undefined leaf version: **anyone who knows the leaf can spend it** |

In a `0xc2` leaf, `OP_CHECKSIG`, `OP_CHECKSIGVERIFY` and `OP_CHECKSIGADD` choose the scheme by the length
of the key:

- 32 B: secp256k1;
- 48 B: SHRINCS;
- 66 B: P-521.

Any other length is an unknown key type, which **any** non-empty signature satisfies. Stack elements may
be up to 6,000 B (5,778 B standard), so a stateless SHRINCS signature (5,777 B plus hash type) fits.

Nothing carries over between the chains: coins, channels and txids of the old chain are gone.

---

## 2. What changed in py-pqln

**Proposals.** Three proposals remain, all in `0xc2` leaves:

| `--proposal` | Scripts | 2-of-2 witness | Notes |
|---|---|---|---|
| `hashstone` (default) | `pqln/scripts_hashstone.py` | two 660 B SHRINCS signatures | SHRINCS only; single-leaf funding and to_remote outputs (control block `0xc3`) |
| `hashstone-hybrid` | `pqln/scripts_hashstone_hybrid.py` | 2 × SHRINCS + 2 × BIP 340 | every spend also needs secp256k1 signatures (32 B keys) |
| `hashstone-musig2` | `pqln/scripts_hashstone_musig2.py` | 2 × SHRINCS + 1 MuSig2 | the secp256k1 side aggregated with BIP 327 |

These are the Hashcover scripts moved to Hashstone:

- leaf version `0xc0` → `0xc2`;
- `OP_CHECKSHRINCS` → `OP_CHECKSIG`, `OP_CHECKSHRINCSVERIFY` → `OP_CHECKSIGVERIFY`;
- SHRINCS signatures keep SIGHASH_DEFAULT (660 B with the balanced depth-8 tree) and the context
  `bitcoin/tapscript`, with key_version `0x03`;
- secp256k1 signatures use key_version `0x00`.

Transaction sizes equal Hashcover's (495 vB cooperative close, 519 vB penalty, 478 vB HTLC-success).

**Retired proposals are refused.**

- `dual-leaf*` and `hashcover*`: Dual-Leaf outputs would be unsafe under Hashstone, because its typed keys
  become unknown key types and its `0xc4` leaf becomes anyone-can-spend.
- The node refuses these names on the command line (`--proposal`) and in `open_channel` messages.
- Channel files of retired proposals are skipped at start, with a warning.
- A channel file without a `proposal` field is treated as the old default (Dual-Leaf) and skipped.
- The Dual-Leaf code is still there, but no path reaches it (`channel.check_proposal`).

**P2MR helpers moved into py-pqln.** The node's new test framework no longer has
`test_framework/p2mr.py`, so `pqln/p2mr.py` builds P2MR outputs itself:

- `OP_2 <root>`, with BIP 341 TapLeaf/TapBranch hashes and no internal key;
- control blocks (`leaf version | 1`, then the path);
- the signature message, `TaprootSignatureHash` with `leaf_ver` and `key_version`.

`pqln/fw.py` imports the signers from the new framework. `p521` moved to `test_framework/p521.py`
with a new API. `P521Key` uses it and computes its public key only on first use, since only the retired
proposals need P-521.

**RPC cookie of a custom signet.** Bitcoin Core 30+ keeps a signet with a custom challenge in
`<datadir>/signet_<magic>/`. `chain.BitcoinRPC` finds the newest `signet_*/.cookie` when
`signet/.cookie` is missing.

**Keys and state.**

- Channel keys derive from the node seed and the channel index, as before. A new channel gets a new index,
  so counters of keys used on the old chain are never reused.
- The node's P2MR wallet key is per proposal (`keys/wallet-shrincs-hashstone.json`), so `hashstone` gets a
  fresh key.

**Tests.**

- Regtest uses `testactivationheight=hashstone@1`.
- `e2e_hashcover*` became `e2e_hashstone*`.
- The Dual-Leaf modes were dropped from the advanced and splice suites.
- Every suite passes against the `8067cc7` bitcoind: `e2e_regtest.py --pq-wallet`,
  `e2e_hashstone_regtest.py --pq-wallet`, `e2e_hashstone_hybrid_regtest.py`,
  `e2e_advanced_regtest.py` (musig2, truc) and `e2e_splice_regtest.py`.

### What did not change

- The channel protocol: messages and the open/commit/revoke/close flows.
- The durable SHRINCS counters, written and fsynced before each signature.
- The revocation design: a hashlock plus a static revocation key, because SHRINCS keys cannot be tweaked.

**Compatibility.** Two nodes can open a channel only if both run Hashstone-capable code with the same
`--proposal` and the same `--truc` setting. An older node offers `dual-leaf` or `hashcover`, which is
refused.

## 3. Running on SHRINCSnet

1. Download the node binaries from <https://shrincsnet.com/#downloads> (`8067cc7`; check
   `SHA256SUMS`) and start `bitcoind -conf=<the bundled bitcoin.conf>`. The chain lives in
   `<datadir>/signet_792cf696/`.
2. Point `PQLN_BITCOIN_DEV` at a `hashstone-pr7-signet` checkout. Only `test/functional/test_framework` is
   imported; the regtest tests also run `build/bin/bitcoind`.
3. Start a node with `--network signet --proposal hashstone` (see the README) and fund its P2MR address
   (`pqaddress`) from <https://faucet.shrincsnet.com>.
