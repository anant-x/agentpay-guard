# AgentPay Guard — proof-gated payments for AI agents on Stellar

AI agents are starting to spend money: API credits, compute, data. Giving an
agent a raw wallet is how you wake up to a drained account. AgentPay Guard
puts a deterministic policy engine between the agent and the Stellar network:

**The model proposes. The policy decides. The human authorizes big spends.
The chain verifies.**

## How it works

1. The agent submits a payment *proposal* (destination, amount, memo, reason).
2. A deterministic policy engine — not the model — returns one of:
   - `ALLOW` — allowlisted destination, within per-tx and daily caps, memo present
   - `APPROVAL_REQUIRED` — above the approval threshold; a human must approve
     that exact destination + amount + memo (approval is bound to the action)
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
.venv/bin/python agentpay.py --decline-large   # human declines the big payment
```

The demo creates fresh testnet wallets, funds them via Friendbot, then runs
four proposals: a normal API-credit payment (allowed + verified), a payment
to an unknown address (denied), an over-cap payment (denied), and an
above-threshold payment (human exact-action approval, then verified).

## Verified testnet evidence (27 Dec 2026 run)

- Agent wallet: `GBMVDMGWKZVWCSACPJWRAPXVLEUVEIXABTQAIVYXZDYEQFLPNQY4O5UP`
- 2.5 XLM payment, VERIFIED:
  https://stellar.expert/explorer/testnet/tx/7606f2e4518c4b8f17d056e854387178f762c921089fa9cf4fbe8fa393c7f492
- 7 XLM approved payment, VERIFIED:
  https://stellar.expert/explorer/testnet/tx/58afc69da3aad56f90c6f0ccff9551af08effb6a95589055121e9701c0729583
- Full receipts: `receipts.json`

## Who it's for

Builders giving agents budgets (API/compute purchasing, agent commerce),
student/team treasuries, and anyone who wants agent spending with caps,
allowlists, approval gates and an audit trail instead of blind trust.

## Honest limits

Testnet demo with in-memory policy state. Production needs persistent spend
tracking, key management (multisig/thresholds on the agent account — Stellar
supports this natively), and mainnet asset support (e.g. USDC trustlines).
Built during Stellar Hacks: Full Orbit (Dec 2026) by Anant Arora, first-year
PolyU computing student. MIT licence.
