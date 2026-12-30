# AgentPay Guard — proof-gated payments for AI agents on Stellar

AI agents are starting to spend money: API credits, compute, data. Giving an
agent a raw wallet is how you wake up to a drained account. AgentPay Guard
puts a deterministic policy engine between the agent and the Stellar network:

**The model proposes. The policy decides. Big spends pause for approval
(simulated in this demo — see below). The chain verifies.**

## How it works

1. The agent submits a payment *proposal* (destination, amount, memo, reason).
2. A deterministic policy engine — not the model — returns one of:
   - `ALLOW` — allowlisted destination, within per-tx and daily caps, memo present
   - `APPROVAL_REQUIRED` — above the approval threshold; execution pauses for
     approval. In this demo that approval is **simulated, not real**: there is
     no prompt, no human identity check, and no signature or digest binding an
     approval to the destination + amount + memo. `run_demo(approve_large=True)`
     is the default, so the above-threshold payment is auto-approved by a
     boolean flag in the same process; `--decline-large` flips that flag to
     simulate a decline. The receipt field `approved_by_human: true` records
     only that the flag was set — it is not evidence a human approved anything.
   - `DENY` — unknown destination, over cap, missing memo, or daily cap hit
3. Allowed payments execute on Stellar (testnet in this demo).
4. Every decision produces an **action receipt**. Executed payments are
   independently verified against Horizon (amount + destination match) before
   being marked `VERIFIED`. Executed ≠ verified.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install stellar-sdk requests pytest
.venv/bin/python -m pytest -q     # 7 policy tests
.venv/bin/python agentpay.py      # live testnet demo, writes receipts.json
.venv/bin/python agentpay.py --decline-large   # simulate declining the big payment
```

The demo creates fresh testnet wallets, funds them via Friendbot, then runs
four proposals: a normal API-credit payment (allowed + verified), a payment
to an unknown address (denied), an over-cap payment (denied), and an
above-threshold payment (simulated approval via the default flag, then verified;
use `--decline-large` to simulate a decline instead).

## Verified testnet evidence (27 Dec 2026 run)

- Agent wallet: `GBMVDMGWKZVWCSACPJWRAPXVLEUVEIXABTQAIVYXZDYEQFLPNQY4O5UP`
- 2.5 XLM payment, VERIFIED:
  https://stellar.expert/explorer/testnet/tx/7606f2e4518c4b8f17d056e854387178f762c921089fa9cf4fbe8fa393c7f492
- 7 XLM payment after simulated approval, VERIFIED:
  https://stellar.expert/explorer/testnet/tx/58afc69da3aad56f90c6f0ccff9551af08effb6a95589055121e9701c0729583
- Full receipts: `receipts.json`

## Who it's for

Builders giving agents budgets (API/compute purchasing, agent commerce),
student/team treasuries, and anyone who wants agent spending with caps,
allowlists, approval gates and an audit trail instead of blind trust.

## What is real, and honest limits

Real and verifiable in this repo:

- The deterministic policy in `decide()`: destination allowlist, memo required,
  per-transaction cap (10 XLM), daily cap (25 XLM, in-memory only), and an
  approval threshold (5 XLM) above which execution pauses.
- Real Stellar **testnet** execution with `stellar-sdk`: fresh Friendbot-funded
  wallets, signed payment transactions, and the two verified transaction links
  above. Denied proposals produce receipts with no transaction.
- Post-execution verification against Horizon before a receipt is marked
  `VERIFIED`. Note the check matches payment destination + amount only; it does
  not verify the memo or the source account.

Simulated or missing — do not read more into the demo than this:

- **Human approval is simulated** (see `APPROVAL_REQUIRED` above). Nothing
  cryptographically binds an approval to one exact action, so a changed
  destination/amount/memo after "approval" would not be caught by this code.
- There is no LLM/agent in the loop: the four proposals are hardcoded in
  `run_demo()`. The policy engine is the part being demonstrated.
- Testnet only, in-memory policy state (daily spend resets every run), keys
  generated per run and held in process memory.

Production would need: authenticated approval bound to a digest of
destination + amount + memo (with expiry and replay protection), persistent
spend tracking, key management (multisig/thresholds on the agent account —
Stellar supports this natively), and mainnet asset support (e.g. USDC
trustlines).

Built during Stellar Hacks: Full Orbit (Dec 2026) by Anant Arora, first-year
PolyU computing student. MIT licence.
