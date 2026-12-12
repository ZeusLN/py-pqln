# 2026-12-09: Delving P2MR (`0xc2` / `0xc4`) on SHRINCSnet

- **Proposal:** Delving Bitcoin design (`--proposal delving`, active from height 1)
- **Node:** `shrincsnet/bitcoin-dev` branch `26-12-08-p2mr-shrincs-p521`
- **Scripts:** [pqln/scripts.py](../pqln/scripts.py) (P2MR `0xc2` PQC typed SHRINCS keys `0x01`, 49 B key, 661 B signatures with mandatory `SIGHASH_ALL`, >= 2 leaves per tree)
- **Explorer:** https://mempool.shrincsnet.com/tx/\<txid\>

## Live Channels

| Channel / Step | Height | Size | Notes | Txid |
|---|---:|---:|---|---|
| First channel, funding (0.1 sBTC) | 575 | 154 vB | Still open; funded from Core P2TR wallet (secp256k1 input) | [`fb325064...8b89998`](https://mempool.shrincsnet.com/tx/fb325064f3e83110c00b2f59cd1e3d93effab359c0ae68ad37d0fef448b89998) |
| Fully post-quantum channel, funding (0.1 sBTC) | 604 | 326 vB | Still open; funded from `--pq-wallet` P2MR coin (`0xc2` SHRINCS sig) | [`34ac3169...ef40a3`](https://mempool.shrincsnet.com/tx/34ac316985f2bac4bf160e0b2d741fdf0641e85b5b238d39ae637aa855ef40a3) |

## Force Close and CSV Sweep

| Step | Height | Size | Notes | Txid |
|---|---:|---:|---|---|
| Commitment 0 | 592 | 461 vB | 1 balance output (`to_local` only; commitment 0 had 0 remote balance) | [`68a9ec6b...e24eb`](https://mempool.shrincsnet.com/tx/68a9ec6ba7b7319fbdb321fa85b254e8cfd8b7093d9e9c802d93def58cbe24eb) |
| `to_local` CSV sweep | 598 | 283 vB | Swept through CSV leaf (`nSequence = 6`) | [`b6c0e4c9...e43e`](https://mempool.shrincsnet.com/tx/b6c0e4c97cca16b90c979d38e60fbee76a06e176dc22c5441b2180eef74fe43e) |

## Breach and Penalty (P2TR-Funded)

| Step | Height | Size | Notes | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 591 | 154 vB | Funded from Core P2TR wallet | [`107126bc...9b083`](https://mempool.shrincsnet.com/tx/107126bc467e60fcef7aaf9c54d7ae890152a8bf9c533eea3b37de5da729b083) |
| Revoked commitment 2 | 592 | 504 vB | Broadcast by counterparty | [`c2ec60f4...02c9c`](https://mempool.shrincsnet.com/tx/c2ec60f4edcf7811a73789131f974397cc3dab3b6bccdbb4876fe44646202c9c) |
| Penalty (2 inputs) | 592 | 528 vB | Revocation leaf + `to_remote`; took 1,996,904 of 2,000,000 sat | [`44496e69...0bb95`](https://mempool.shrincsnet.com/tx/44496e695b0c0c5cd9a78a4df8ac4866fd2896a966fb087230ea8a963470bb95) |

## Breach and Penalty (Fully Post-Quantum P2MR-Funded)

| Step | Height | Size | Notes | Txid |
|---|---:|---:|---|---|
| Funding (0.02 sBTC) | 607 | 326 vB | Funded from `--pq-wallet` P2MR coin (`0xc2` SHRINCS sig) | [`22b372b4...c2ad5`](https://mempool.shrincsnet.com/tx/22b372b425bc079e64ff1767bfa802b80d21af13ab1dc55c6ba2d38ceb6c2ad5) |
| Revoked commitment 2 | 608 | 504 vB | Broadcast by counterparty | [`b7572337...042c`](https://mempool.shrincsnet.com/tx/b757233739310733b2030d824a6feed70085d352080755e4bbfc8a24f835042c) |
| Penalty (2 inputs) | 608 | 528 vB | Swept to P2MR wallet; took 1,996,904 of 2,000,000 sat | [`196a9ad4...c163`](https://mempool.shrincsnet.com/tx/196a9ad418507bd0e5c6cfa427e017787682e06a14ba266301a85430bd3ac163) |
