# 2026-12-12: Dual-Leaf P2MR Chained Hybrids (`0x03` and `0x07`) on SHRINCSnet

- **Proposals:** `--proposal dual-leaf-0x03` (`SHRINCS + P-521`, 115 B key, 793 B chained sig) and `--proposal dual-leaf-0x07` (`SHRINCS + P-521 + secp256k1`, 147 B key, 857 B chained sig), both in P2MR leaf version `0xc2`
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521` at commit `52785a9`
- **Scripts:** [pqln/scripts.py](../pqln/scripts.py)
- **Runner:** [tools/live_advanced.py](../tools/live_advanced.py) (`--pq-wallet`)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

## 1. Dual-Leaf `0x03` (`SHRINCS + P-521`)

Every spend verifies a chained 793-byte signature (`P-521 132 B || SHRINCS 660 B || 0x01`)
with `key_version = 0x03`.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Coop-close channel: funding (0.02 sBTC) | 2323 | 375 vB | `0xc2`, `ctrl = 33 B`, `[793 B]` | [`bd1ed7a5...a6ac6e`](https://mempool.shrincsnet.com/tx/bd1ed7a52af6ca45543d1d6ec9d86d9704c172696d5441dfa411a0d250a6ac6e) |
| Cooperative close | 2324 | 604 vB | `0xc2`, `ctrl = 33 B`, `[793 B, 793 B]` | [`01ef84fe...246336`](https://mempool.shrincsnet.com/tx/01ef84feee9d0981f48f95a844a319bd39e686ceee88f989b926481972246336) |
| Breach channel: funding (0.02 sBTC) | 2323 | 375 vB | `0xc2`, `ctrl = 33 B`, `[793 B]` | [`c393d861...015286`](https://mempool.shrincsnet.com/tx/c393d861c071ddeb3d0afbfabfd658f41b32c5af270585848790f6bcb2015286) |
| Revoked commitment 2 (Bob) | 2324 | 604 vB | `0xc2`, `ctrl = 33 B`, `[793 B, 793 B]` | [`ec6d4d85...fd7ced`](https://mempool.shrincsnet.com/tx/ec6d4d85377c680e75e3ab43ec803f7a49317e990081297be8a86781acfd7ced) |
| Same-block penalty (Alice, 2 inputs) | 2324 | 628 vB | Revoke (`[793 B, 32 B]`) + `to_remote` (`[793 B]`) | [`6290b864...cd1051`](https://mempool.shrincsnet.com/tx/6290b864a78288fff96465003bc5c1bb447953b130c1307ba116fd9595cd1051) |

## 2. Dual-Leaf `0x07` (`SHRINCS + P-521 + secp256k1`)

Every spend verifies a chained 857-byte 3-way signature
(`secp256k1 64 B || P-521 132 B || SHRINCS 660 B || 0x01`) with `key_version = 0x07`.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Coop-close channel: funding (0.02 sBTC) | 2323 | 399 vB | `0xc2`, `ctrl = 33 B`, `[857 B]` | [`e5e1cdbc...7edc93`](https://mempool.shrincsnet.com/tx/e5e1cdbc9555549a84fd77e3a3d31460bb2cd2564a0ac17076ed6a3bb57edc93) |
| Cooperative close | 2324 | 652 vB | `0xc2`, `ctrl = 33 B`, `[857 B, 857 B]` | [`e4af4408...82694f`](https://mempool.shrincsnet.com/tx/e4af44083ce54a229cfd9e06214127ecfb50f575dce22499302079d23582694f) |
| Breach channel: funding (0.02 sBTC) | 2323 | 399 vB | `0xc2`, `ctrl = 33 B`, `[857 B]` | [`211272ec...f4418`](https://mempool.shrincsnet.com/tx/211272ec988198c6cef4ab17f5789a974462070dd6a5f73b94d93f44ab1f4418) |
| Revoked commitment 2 (Bob) | 2324 | 652 vB | `0xc2`, `ctrl = 33 B`, `[857 B, 857 B]` | [`20124669...508c5b`](https://mempool.shrincsnet.com/tx/20124669cd28ceaecf5c00d32f7824fcb2d4445399c9d723a3ede44f3b508c5b) |
| Same-block penalty (Alice, 2 inputs) | 2324 | 676 vB | Revoke (`[857 B, 32 B]`) + `to_remote` (`[857 B]`) | [`8122e509...eda2e9`](https://mempool.shrincsnet.com/tx/8122e50966ce050f864c742f4cd03460fc8d79a1ff6759fcfb628363e4eda2e9) |
