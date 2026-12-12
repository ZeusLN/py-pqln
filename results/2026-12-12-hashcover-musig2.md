# 2026-12-12: HashCover MuSig2 + SHRINCS (`0xc0`) and Live HTLCs on SHRINCSnet

- **Proposal:** HashCover MuSig2 + SHRINCS hybrid (`--proposal hashcover-musig2`, active from height 1850)
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521` at commit `52785a9`
- **Scripts:** [pqln/scripts_hashcover_musig2.py](../pqln/scripts_hashcover_musig2.py) and [pqln/musig2.py](../pqln/musig2.py) (BIP 327 MuSig2 over secp256k1 aggregating 2-of-2 spends to one 32 B x-only key and one 64 B Schnorr signature alongside two 660 B SHRINCS signatures, saving 25 vB per 2-of-2 spend vs. non-MuSig2 hybrid)
- **Runner:** [tools/live_advanced.py](../tools/live_advanced.py) (`--delay 2`, `--pq-wallet`)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

## 1. Cooperative Close (0.02 sBTC)

Single-leaf `0xc0` funding spend with one aggregated 64 B MuSig2 signature + two 660 B SHRINCS
signatures (`520 vB`, -25 vB vs. non-MuSig2 `545 vB`, -132 vB vs. Dual-Leaf `0x07` `652 vB`).

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2323 | 342 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 64 B]` | [`afd5e9be...59ddfd3`](https://mempool.shrincsnet.com/tx/afd5e9be1f7657044b265cea462e94a372360da7ce610d4c7e70f238159ddfd3) |
| Cooperative close | 2324 | 520 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B, 64 B]` | [`b7664752...efcb1054`](https://mempool.shrincsnet.com/tx/b76647527993a65192b069bd3409a49bfb07628b9d8030580cb6f633efcb1054) |

## 2. Breach and Same-Block Penalty (0.02 sBTC)

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2323 | 342 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 64 B]` | [`9953f11b...5eb70b711`](https://mempool.shrincsnet.com/tx/9953f11b2666be399ab60b7a7cf23acb0362ba651d79ad6925d990a5eb70b711) |
| Revoked commitment 2 (Bob) | 2324 | 520 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B, 64 B]` | [`576c7d1f...8a4c4d`](https://mempool.shrincsnet.com/tx/576c7d1ff3e04864c865e7a315729cfc218608040649d68a2332e5634a8a4c4d) |
| Penalty (Alice, 2 inputs) | 2324 | 569 vB | Revoke (`ctrl = 33 B`, `[660, 64, 32]`) + `to_remote` (`ctrl = 1 B`, `[660, 64]`) | [`0e41a351...e84d037`](https://mempool.shrincsnet.com/tx/0e41a351824c83ba10f7c47010c07c688f27bbc0d0b419d5312bc14c7e84d037) |

## 3. Live HTLC-Success and Sweep (0.02 sBTC)

Bob held a 500,000 sat HTLC, force-closed, claimed on chain via the 2-of-2 MuSig2 + SHRINCS
`HTLC-success` transaction (`503 vB`, -25 vB vs. non-MuSig2 `528 vB`), and swept the delayed
output after CSV-2.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2323 | 342 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 64 B]` | [`bcc86581...5623337`](https://mempool.shrincsnet.com/tx/bcc865817aa2684bc853b95ed23d463783216e17c53262591225fba1a5623337) |
| Force close: commitment 1 | 2324 | 520 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B, 64 B]` | [`a57a6b38...4dab52b`](https://mempool.shrincsnet.com/tx/a57a6b38859cfd0b9147aa590e91e44685ac8741209bd19c9c8c77bf54dab52b) |
| HTLC-success (Bob) | 2325 | 503 vB | `0xc0`, `ctrl = 33 B`, `[660 B, 660 B, 64 B, 32 B preimage]` | [`5c1c8cad...fe0588ea`](https://mempool.shrincsnet.com/tx/5c1c8cad21c60b59152ceedcb9f51964795767fb1c9707be73595200fe0588ea) |
| HTLC output CSV-2 sweep (Bob) | 2327 | 308 vB | `0xc0`, `ctrl = 33 B`, `[660 B, 64 B]` | [`5732634d...3fc5bb4`](https://mempool.shrincsnet.com/tx/5732634d8a755f3359a0fda05839d0d972ddd0e7f6d0f29c4ffeadfb63fc5bb4) |

## 4. Live HTLC-Timeout and Sweep (0.02 sBTC)

Alice offered a 500,000 sat HTLC (`cltv_expiry = 2326`) that Bob did not settle, force-closed,
reclaimed via the 2-of-2 MuSig2 + SHRINCS `HTLC-timeout` transaction (`493 vB`) once block 2326
passed, and swept the delayed output after CSV-2.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2323 | 342 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 64 B]` | [`7af2af15...3644a6a`](https://mempool.shrincsnet.com/tx/7af2af158e4df042a00a28eb471f84c3c4a91ee9a84c7452b125c46813644a6a) |
| Force close: commitment 1 | 2324 | 520 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B, 64 B]` | [`deed024f...4e5463`](https://mempool.shrincsnet.com/tx/deed024fa48ffd6c439897067d819538635e59f1f05f136872a461a30c4e5463) |
| HTLC-timeout (Alice, `cltv = 2326`) | 2327 | 493 vB | `0xc0`, `ctrl = 65 B`, `[660 B, 660 B, 64 B]` | [`df1a7b35...ec61ce68`](https://mempool.shrincsnet.com/tx/df1a7b350feddaad72b4ccc1c9e711182aafcefd7c40db06b4f85cebec61ce68) |
| HTLC output CSV-2 sweep (Alice) | 2329 | 308 vB | `0xc0`, `ctrl = 33 B`, `[660 B, 64 B]` | [`44d03926...bde696b`](https://mempool.shrincsnet.com/tx/44d03926df545d1cf8d8e66270ff265c8b32af305a2ca8a44d14eb075bde696b) |
