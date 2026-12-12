# 2026-12-12: Zero-Fee TRUC (v3) + P2A Anchor + Stateless 5,777 B SHRINCS on SHRINCSnet

- **Mode:** `--proposal hashcover --truc --pq-wallet` (zero-fee BIP 431 TRUC v3 commitments carrying a 0-sat Pay-to-Anchor output `51024e73`, CPFP-bumped atomically via `submitpackage` using a v3 child funded by a single-leaf `0xc0` P2MR UTXO)
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521` at commit `52785a9`
- **Runner:** [tools/live_advanced.py](../tools/live_advanced.py) (`truc`, `--delay 2`)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

Zero-fee TRUC commitments decouple on-chain fee payment from the commitment's witness size,
allowing variable-size SHRINCS signatures (including the **5,777-byte stateless SLH-DSA
fallback**) without over-budgeting upfront fees.

## 1. Stateless 5,777 B SHRINCS Force Close + P2A CPFP (0.02 sBTC)

Alice signed commitment 2 with her **5,777-byte stateless SHRINCS fallback** (`indicator = 0xff`),
producing a **1,788 vB** zero-fee v3 commitment (`[5777 B, 660 B]`), and paired it with a
**315 vB** v3 CPFP child spending the 0-sat P2A anchor plus one single-leaf `0xc0` P2MR coin.
Both confirmed together in **block 2331**, followed by both balance sweeps.

| Step | Ver | Height | Size | Witness | Txid |
|---|---:|---:|---:|---|---|
| Funding (0.02 sBTC) | v2 | 2329 | 317 vB | `0xc0`, `ctrl = 1 B`, `[660 B]` | [`102bd260...f149e8`](https://mempool.shrincsnet.com/tx/102bd26067bd1eb4bd1dab590067b9ae0147c9a8ed13b7f37ce6b5e532f149e8) |
| Zero-fee stateless commitment 2 (Alice) | v3 | 2331 | **1,788 vB** | `0xc0`, `ctrl = 1 B`, **`[5777 B, 660 B]`** | [`1f9a83b1...54a950`](https://mempool.shrincsnet.com/tx/1f9a83b1fd45543f93f94500b395b68e8832e93ff70a287c45671b91ed54a950) |
| P2A CPFP child (Alice, `submitpackage`) | v3 | 2331 | 315 vB | In 0: P2A (empty); In 1: `0xc0`, `ctrl = 1 B`, `[660 B]` | [`d5fed7fe...c92f2`](https://mempool.shrincsnet.com/tx/d5fed7fec83fee03b82fb0b7ccdf1ad87361a8cf84e3231fc7f24eedc09c92f2) |
| Bob `to_remote` sweep | v2 | 2332 | 274 vB | `0xc0`, `ctrl = 1 B`, `[660 B]` | [`181a23d1...791e3f`](https://mempool.shrincsnet.com/tx/181a23d179cedf4e745333c2f8b24fb55bc05a6ed83ba99aaf9587914c791e3f) |
| Alice `to_local` CSV-2 sweep | v2 | 2333 | 283 vB | `0xc0`, `ctrl = 33 B`, `[660 B]` | [`355c1811...c25b31c`](https://mempool.shrincsnet.com/tx/355c18118a67f68cd6f065a54b97e679212e41635383827e7fe141e31c25b31c) |

## 2. TRUC HTLC-Success and Sweep (0.02 sBTC)

| Step | Ver | Height | Size | Witness | Txid |
|---|---:|---:|---:|---|---|
| Funding (0.02 sBTC) | v2 | 2329 | 317 vB | `0xc0`, `ctrl = 1 B`, `[660 B]` | [`59bfae32...e8959c`](https://mempool.shrincsnet.com/tx/59bfae326c6772d1e3366cbf93a2c2a8c4e86f41670fce87885a74fec0e8959c) |
| Zero-fee commitment 1 (Bob) | v3 | 2331 | 508 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B]` | [`5b7e322b...39aa72`](https://mempool.shrincsnet.com/tx/5b7e322b63e1433607be9658bada808c6dffbe9152f73843c7ff5095f639aa72) |
| P2A CPFP child (Bob) | v3 | 2331 | 315 vB | In 0: P2A (empty); In 1: `0xc0`, `ctrl = 1 B`, `[660 B]` | [`f2d4707a...757f47`](https://mempool.shrincsnet.com/tx/f2d4707a6eb9e6e79612effbddf15e4dae1fc135554fb75f363436982d757f47) |
| HTLC-success (Bob) | v2 | 2332 | 478 vB | `0xc0`, `ctrl = 33 B`, `[660 B, 660 B, 32 B preimage]` | [`eb42e33e...273bab`](https://mempool.shrincsnet.com/tx/eb42e33ed8c88a3f7072bc4e6fdfc25d559d169fceaebb476249edb772273bab) |
| HTLC output CSV-2 sweep (Bob) | v2 | 2334 | 283 vB | `0xc0`, `ctrl = 33 B`, `[660 B]` | [`83af9fe8...adcc11`](https://mempool.shrincsnet.com/tx/83af9fe84dbf6976491652a1302cd7e7cc2e53d355d7af6acbf33664b1adcc11) |

## 3. TRUC HTLC-Timeout and Sweep (0.02 sBTC)

| Step | Ver | Height | Size | Witness | Txid |
|---|---:|---:|---:|---|---|
| Funding (0.02 sBTC) | v2 | 2330 | 317 vB | `0xc0`, `ctrl = 1 B`, `[660 B]` | [`ab6c7a2a...bb88f7`](https://mempool.shrincsnet.com/tx/ab6c7a2a7e0c8dcd210336443d2c71b461a3153d37ebc0e634c7adb563bb88f7) |
| Zero-fee commitment 1 (Alice) | v3 | 2331 | 508 vB | `0xc0`, `ctrl = 1 B`, `[660 B, 660 B]` | [`17bef3c0...34f9ed`](https://mempool.shrincsnet.com/tx/17bef3c00d9d75b9fd2bf1e5a1e0e63b0e688cac687946703c4b850dfc34f9ed) |
| P2A CPFP child (Alice) | v3 | 2331 | 315 vB | In 0: P2A (empty); In 1: `0xc0`, `ctrl = 1 B`, `[660 B]` | [`c5f02a22...9a5f53`](https://mempool.shrincsnet.com/tx/c5f02a22b88e4df99919503e36e6f023a334424e04bc05d41d7b4dbd6c9a5f53) |
| HTLC-timeout (Alice, `cltv = 2333`) | v2 | 2334 | 468 vB | `0xc0`, `ctrl = 65 B`, `[660 B, 660 B]` | [`7632ac7c...8ade14`](https://mempool.shrincsnet.com/tx/7632ac7c2d3ddeb913f0dc64b233ff0bdef4f556fedf9e9994ec1b24598ade14) |
| HTLC output CSV-2 sweep (Alice) | v2 | 2336 | 283 vB | `0xc0`, `ctrl = 33 B`, `[660 B]` | [`f450275b...44f76b`](https://mempool.shrincsnet.com/tx/f450275b624afe8026d004c44b6cddaf9b544ef2c9fbe4297d6f80c75544f76b) |
