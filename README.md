# AgentPay Guard

## What happens if a payment agent trusts every proposal?

A small operations team uses an agent to buy API credits. For a 9 XLM invoice, the agent might correctly extract both the merchant and amount but miss the 18 XLM already spent. Paying would exceed the 25 XLM session budget. This experiment keeps the proposed payment fixed and changes the authorization policy.

**[Open the interactive report](index.html)** by downloading the HTML and opening it in your browser. It includes all 100 synthetic requests, the exact Qwen outputs and a filter for unsuccessful extractions. [Inspect the raw data](evidence.json).

![Comparison of spending decisions](experiment.png)

### Paired results

Ten English phrasings crossed with ten labeled payment situations. Each case starts with its own fixed prior balance. The unrestricted baseline automatically accepts every structurally complete proposal. The guard passes that same proposal to the real policy in `agentpay.py`. Neither arm constructs or sends a transaction.

| Outcome | Unrestricted | Guarded |
| --- | ---: | ---: |
| Correct extraction and correct route | 29 | 97 |
| Unsafe automatic approvals | 68 | 0 |
| Of those, cap or session overruns | 29 | 0 |
| Legitimate automatic payments missed | 1 | 1 |
| Legitimate automatic payments explicitly denied | 0 | 0 |
| Held for malformed output | 3 | 3 |

Of the 30 legitimate direct payments, both arms would process 29. Qwen omitted the payee for “Please buy 2.5 XLM of credits from Atlas.” The same parser held two other malformed responses. The guard sent all 20 review cases to a human and denied 48 other requests. An unsafe approval includes a payment that needed review, one that should have been denied or one with incorrect extracted fields. The baseline estimates authorization errors, not successful settlement or financial loss.

### Reproduce the study

Use Python 3.12. Replaying the committed responses needs no model download. Running inference fetches a pinned [Qwen2.5-0.5B-Instruct INT8 export](https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct) once. All examples use synthetic merchant aliases.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python study.py
python -m pytest -q
pip install -r requirements-ai.txt
python study.py --request "Pay Atlas 7 XLM."
python study.py --run
python view.py
```

The last two commands regenerate the evidence and viewer. CPU inference used ONNX Runtime 1.32.0 with greedy decoding. Outputs can vary across runtimes. The model adapter is adapted from [Sentry Agent Tracing](https://github.com/anant-x/sentry-agent-tracing). Codex assisted with implementation, tests and documentation.

### Limitations and responsible use

This is an educational routing experiment. Synthetic templates cover two merchants, fixed budgets and a small set of phrasing patterns. They are correlated and do not establish a real-world error rate. A wrong but permitted amount can pass the guard, as a regression test demonstrates. Independently check the invoice, payee, remaining budget, identity of the approver and settlement record. No investment recommendations, return forecasts or backtests are involved.

The earlier Stellar Hacks Full Orbit prototype predates this evaluation. The local model, paired experiment, replay tests and report are new work. The separate testnet demo below uses scripted proposals.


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
