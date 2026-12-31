# AgentPay Guard

A testnet demonstration of spending limits for an agent buying API credits with Stellar XLM. Four scripted proposals exercise the same policy. No model or funded account is needed.

## Check the evidence without spending

Use Python 3.12. The tests run offline. The last command reads two historical transactions from Horizon without creating wallets or sending payments.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python agentpay.py --verify-sample
```

[Archived receipts](receipts.json) from 27 Dec 2026 include a [2.5 XLM payment](https://stellar.expert/explorer/testnet/tx/7606f2e4518c4b8f17d056e854387178f762c921089fa9cf4fbe8fa393c7f492) and a [7 XLM payment](https://stellar.expert/explorer/testnet/tx/58afc69da3aad56f90c6f0ccff9551af08effb6a95589055121e9701c0729583). The [original demo](https://github.com/anant-x/agentpay-guard/tree/dcaf6bd) simulated approval with a default boolean. Its `approved_by_human` flag records that simulation. The terminal prompt and stronger verification below were added **after Stellar Hacks Full Orbit**. Testnet resets may eventually remove the historical records.

## Run the updated demo

```sh
.venv/bin/python agentpay.py --decline-large
.venv/bin/python agentpay.py
```

Both commands create fresh Friendbot-funded wallets and send a small **testnet** payment. Each run writes to `demo-receipts.json` and leaves the archived evidence intact.

| Proposal | Decision | Outcome |
| --- | --- | --- |
| 2.5 XLM to vendor | Allow | Submit and check Horizon |
| 1 XLM to unknown account | Deny | No transaction |
| 50 XLM to vendor | Deny | Exceeds 10 XLM per payment |
| 7 XLM to vendor | Require approval | Only send if the operator types `APPROVE` at the prompt |

The operator reviews the full destination, amount and memo for the same immutable proposal that is sent. A noninteractive run, EOF, any other reply or `--decline-large` declines. The prompt records local confirmation without authenticating a person's identity.

Payments must have a positive amount with at most seven decimal places and a printable memo of at most 28 UTF-8 bytes. The 25 XLM budget is in memory and resets each run. Above 5 XLM, approval is required even when both caps permit the payment.

Verification checks the transaction hash, success, sender, text memo and exactly one successful native payment to the intended destination for the exact amount. An uncertain submission or failed verification stops the demo with a nonzero exit. Check the wallet before retrying.

This is a single-process experiment. Real funds would require persistent accounting, authenticated one-time approvals, key custody and reconciliation.

MIT · Anant Arora
