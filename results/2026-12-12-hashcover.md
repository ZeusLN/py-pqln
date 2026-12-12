# 2026-12-12: HashCover (`0xc0` `OP_CHECKSHRINCS*`) on SHRINCSnet

- **Proposal:** HashCover (`--proposal hashcover`, active from height 1850)
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521` at commit `52785a9`
- **Scripts:** [pqln/scripts_hashcover.py](../pqln/scripts_hashcover.py) (P2MR `0xc0` BIP 342 tapscript with `OP_CHECKSHRINCS` / `OP_CHECKSHRINCSVERIFY`, bare 48 B SHRINCS keys, `key_version = 0x03`, context `"bitcoin/tapscript"`, 660 B `SIGHASH_DEFAULT` signatures, single-leaf `0xc0` trees with 1-byte control block `0xc1`)
- **Runner:** [tools/live_hashcover.py](../tools/live_hashcover.py)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

All four channels below were funded from `alice-hc`'s single-leaf `0xc0` P2MR wallet
(`tb1z0ux43jpscajjr6pcwlsrgvgn2z2xaxzzfnnaenywx7th6y6dzths37uan9`). Every input and output
across every transaction is `witness_v2_p2mr` with `0xc0` `OP_CHECKSHRINCS*` spends and **zero
secp256k1 signatures anywhere**.

## 1. Open Channel (0.10 sBTC)

Paid both ways off-chain (`n = 4` commitment updates) and left open on SHRINCSnet.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.10 sBTC) | 2285 | 317 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B]` | [`cf70a68b...1041f6`](https://mempool.shrincsnet.com/tx/cf70a68bf57b6ed9711de6c9c3775ec62a9bbecf641f571f07fc7335461041f6) |

## 2. Cooperative Close (0.02 sBTC)

Paid both ways off-chain, then closed cooperatively through the single-leaf `0xc0` 2-of-2
funding output (saving 9 vB vs. Dual-Leaf `0xc2`'s 504 vB).

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2285 | 317 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B]` | [`469f0a7e...3903edd`](https://mempool.shrincsnet.com/tx/469f0a7e4d61693a326303fdd73895fb9680f27115bfd97e1aef51e5e3903edd) |
| Cooperative close | 2286 | 495 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B]` | [`62259932...7fb287b2`](https://mempool.shrincsnet.com/tx/62259932f130ace6df94ba9909499779c4791fa6b3c90da1f8a7960d7fb287b2) |

## 3. Force Close and Sweeps (0.02 sBTC)

Alice paid Bob 500,000 sat and force-closed with commitment 2. Bob swept `to_remote` through
its single-leaf `0xc0` output (`274 vB`, saving 9 vB vs. Dual-Leaf `0xc2`'s `283 vB`). Once
commitment 2 hit 6 confirmations at height 2291, Alice automatically swept `to_local` through
its CSV-6 `0xc0` leaf (`283 vB`) back to her P2MR wallet.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2285 | 317 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B]` | [`75645bd4...d71bb5`](https://mempool.shrincsnet.com/tx/75645bd4dee365a21f6f30ab6915bdc07e1e5b1784c91f7f5de63b1345d71bb5) |
| Force close: commitment 2 | 2286 | 495 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B]` | [`e5595043...2dc8b9`](https://mempool.shrincsnet.com/tx/e5595043be784d3d565cedf5ab38458cdee1b316d1c7a88d7b2aab30222dc8b9) |
| Bob `to_remote` sweep (499,178 sat) | 2287 | 274 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B]` | [`5d3d374c...696a6de2`](https://mempool.shrincsnet.com/tx/5d3d374cb33c4b510a5b3719e0ae25138a8b525afb7758e01f7f7672696a6de2) |
| Alice `to_local` CSV-6 sweep (1,497,666 sat) | 2292 | 283 vB | `0xc0`, `ctrl = 33 B`, `[660 B]`, `nSequence = 6` | [`4d27a88a...bf7e1f3`](https://mempool.shrincsnet.com/tx/4d27a88a37f2ad9cbd2141695cde14985fad2be63df14c108e0f34dbabf7e1f3) |

## 4. Breach and Penalty (0.02 sBTC)

Bob broadcast revoked commitment 2; Alice detected the breach and swept both outputs in the
**same block (height 2286)** to her `0xc0` P2MR wallet, taking 1,996,958 of 2,000,000 sat in
`519 vB` (saving 9 vB vs. Dual-Leaf `0xc2`'s `528 vB`).

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2285 | 317 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B]` | [`78e3f19f...7d503b6`](https://mempool.shrincsnet.com/tx/78e3f19f44d5f8c35933f360eef303e841ba38ce294f9aa822b88b5cb7d503b6) |
| Revoked commitment 2 (Bob) | 2286 | 495 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B]` | [`0dca983d...97988b`](https://mempool.shrincsnet.com/tx/0dca983dd1c110a386f833138969d0f0ffd9488ee0c9660d25c399046e97988b) |
| Penalty (Alice, 2 inputs) | 2286 | 519 vB | In 0: `0xc0`, `ctrl = 33 B`, `[660 B, 32 B secret]`; In 1: `0xc0`, `ctrl = 1 B`, `[660 B]` | [`d8128049...7194a6`](https://mempool.shrincsnet.com/tx/d812804937afead744d65603b2d0e168d299d4988e5375c29479859cd07194a6) |

## Observed Size Comparison on Live Chain

| Transaction | Dual-Leaf `0xc2` (2026-12-09) | HashCover `0xc0` (2026-12-12) | Delta |
|---|---:|---:|---:|
| P2MR-funded channel open (1 in, 2 out) | 326 vB | 317 vB | -9 vB |
| Commitment (2 balance outputs) | 504 vB | 495 vB | -9 vB |
| Cooperative close (SHRINCS leaf) | 504 vB | 495 vB | -9 vB |
| `to_local` CSV-6 sweep | 283 vB | 283 vB | 0 vB |
| `to_remote` sweep | 283 vB | 274 vB | -9 vB |
| Penalty (2 inputs) | 528 vB | 519 vB | -9 vB |
