# 2026-12-12: HashCover `SHRINCS + secp256k1` Hybrid (`0xc0`) on SHRINCSnet

- **Proposal:** HashCover script hybrid (`--proposal hashcover-hybrid`, active from height 1850)
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521` at commit `52785a9`
- **Scripts:** [pqln/scripts_hashcover_hybrid.py](../pqln/scripts_hashcover_hybrid.py) (P2MR `0xc0` BIP 342 tapscript combining `OP_CHECKSIGVERIFY` with 32 B secp256k1 x-only keys, `key_version = 0x00`, 64 B BIP 340 sigs AND `OP_CHECKSHRINCS*` with 48 B SHRINCS keys, `key_version = 0x03`, context `"bitcoin/tapscript"`, 660 B `SIGHASH_DEFAULT` sigs; single-leaf `0xc0` trees with 1-byte control block `0xc1`)
- **Runner:** [tools/live_hashcover_hybrid.py](../tools/live_hashcover_hybrid.py)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

All four channels below were funded from `alice-hch`'s single-leaf `0xc0` hybrid P2MR wallet
(`tb1zpskzg6y63wsc7q0s05l6u8c4g4lynqtzm4vacuy5sjlj9md7uasqtfmnr7`). Every single spend across
every transaction requires **both** a valid BIP 340 secp256k1 signature and a valid SHRINCS
signature (forging requires breaking both schemes; quantum-resistant with zero P-521 overhead).

## 1. Open Channel (0.10 sBTC)

Paid both ways off-chain (`n = 4` commitment updates) and left open on SHRINCSnet.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.10 sBTC) | 2300 | 342 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 64 B]` | [`87c3d55f...3e1eb6`](https://mempool.shrincsnet.com/tx/87c3d55f036e3ba9847018b2491b0668735d2409666fff9a435119cebe3e1eb6) |

## 2. Cooperative Close (0.02 sBTC)

Paid both ways off-chain, then closed cooperatively through the single-leaf `0xc0` 2-of-2
hybrid funding output (`545 vB`, +50 vB over HashCover SHRINCS alone and 107 vB smaller than
Dual-Leaf `0x07`).

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2300 | 342 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 64 B]` | [`2685e94b...a60200`](https://mempool.shrincsnet.com/tx/2685e94bc2b678c8b41d54158e218ae07979caedbfea87fced65029070a60200) |
| Cooperative close | 2301 | 545 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B, 64 B, 64 B]` | [`3ab66c9a...870add`](https://mempool.shrincsnet.com/tx/3ab66c9aa59c3067ecbbdfe897a189123dd23c343aec2a04b7442b5134870add) |

## 3. Force Close and Sweeps (0.02 sBTC)

Alice paid Bob 500,000 sat and force-closed with commitment 2. Bob swept `to_remote` through
its single-leaf `0xc0` hybrid output (`299 vB`, height 2302). Once commitment 2 reached 6
confirmations, Alice automatically swept `to_local` through its CSV-6 `0xc0` hybrid leaf
(`308 vB`, height 2307) back to her P2MR wallet.

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2300 | 342 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 64 B]` | [`5fc38f6c...5495d1`](https://mempool.shrincsnet.com/tx/5fc38f6c46ba04860ede51ead15a8dbb06afbf04409c78af505115a2665495d1) |
| Force close: commitment 2 | 2301 | 545 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B, 64 B, 64 B]` | [`2a9acb75...f1dfc9`](https://mempool.shrincsnet.com/tx/2a9acb75bc586168f1218fb7ccd5221c24638b1cffc34e07feab9ab218f1dfc9) |
| Bob `to_remote` sweep (499,103 sat) | 2302 | 299 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 64 B]` | [`dff82ecb...fe47d9b`](https://mempool.shrincsnet.com/tx/dff82ecbde3c061c5ab5ec36dc7d2e2622355ad4a5d402c5ecd0981c5fe47d9b) |
| Alice `to_local` CSV-6 sweep (1,497,441 sat) | 2307 | 308 vB | `0xc0`, `ctrl = 33 B`, `[660 B, 64 B]`, `nSequence = 6` | [`9b586063...0a3b36e`](https://mempool.shrincsnet.com/tx/9b5860637a3fccaafd0721a24cca9b084120cea75f112d88397cdb5290a3b36e) |

## 4. Breach and Penalty (0.02 sBTC)

Bob broadcast revoked commitment 2; Alice detected the breach and swept both outputs in the
**same block (height 2301)** to her `0xc0` hybrid P2MR wallet, taking 1,996,658 of 2,000,000
sat in `569 vB` (107 vB smaller than Dual-Leaf `0x07`'s `676 vB`).

| Step | Height | Size | Witness | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 2300 | 342 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 64 B]` | [`3abd469c...09d8a8`](https://mempool.shrincsnet.com/tx/3abd469c3dc397829b5e76cb6253c6ff2e6b08acfb93d7bbd9a36785d809d8a8) |
| Revoked commitment 2 (Bob) | 2301 | 545 vB | `0xc0`, `ctrl = 1 B` (`0xc1`), `[660 B, 660 B, 64 B, 64 B]` | [`386e3c29...347ade`](https://mempool.shrincsnet.com/tx/386e3c29bfe3e0f549f15a5015ad613b087bf4d2b0028387b7b77f0e88347ade) |
| Penalty (Alice, 2 inputs) | 2301 | 569 vB | In 0: `0xc0`, `ctrl = 33 B`, `[660 B, 64 B, 32 B secret]`; In 1: `0xc0`, `ctrl = 1 B`, `[660 B, 64 B]` | [`cf849d2e...efcdc1`](https://mempool.shrincsnet.com/tx/cf849d2e8293f6a1186e5bc5ad7cf382a7d090a4d489ca6631e180f572efcdc1) |

## Observed Size Comparison on Live Chain

| Transaction | Dual-Leaf `0xc2` SHRINCS | HashCover `0xc0` SHRINCS | HashCover `0xc0` SHRINCS + secp256k1 |
|---|---:|---:|---:|
| P2MR-funded channel open (1 in, 2 out) | 326 vB | 317 vB | 342 vB |
| Commitment (2 balance outputs) | 504 vB | 495 vB | 545 vB |
| Cooperative close | 504 vB | 495 vB | 545 vB |
| `to_remote` sweep | 283 vB | 274 vB | 299 vB |
| `to_local` CSV-6 sweep | 283 vB | 283 vB | 308 vB |
| Penalty (2 inputs) | 528 vB | 519 vB | 569 vB |
