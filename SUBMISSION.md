# Stellar Hacks: Full Orbit — submission draft (DO NOT SUBMIT without Anant final approval)

Deadline: 29 Dec 2026 20:00 UTC = 30 Dec 01:30 IST / 04:00 HKT
Prize: $10,000 pool in XLM, top 10 ($3,000 / $2,000 / $1,250 / $1,000 / $750 / $400×5)
Judging: working product 30, innovation 25, market fit 25, code quality 20
Requirements: public open-source repo + README, runs on Stellar testnet/mainnet
with contract IDs or tx hashes, run instructions. Only work in submission
period scored. Winners: ID + selfie check (Didit) + W-8BEN within 14 days.

## Project name
AgentPay Guard

## Tagline
Proof-gated payments for AI agents on Stellar: the model proposes, the
policy decides, the human authorizes big spends, the chain verifies.

## Description (paste-ready)
AI agents are starting to spend money on API credits, compute and data, but
handing an agent a raw wallet is how accounts get drained. AgentPay Guard
puts a deterministic policy engine between the agent and Stellar: destinations
must be allowlisted, per-transaction and daily caps are enforced, memos are
required for audit, and payments above a threshold need human approval bound
to that exact destination, amount and memo. Every decision produces an action
receipt, and executed payments are independently verified against Horizon
before being marked VERIFIED — executed is not the same as verified.

Live testnet demo: fresh wallets funded via Friendbot, a 2.5 XLM API-credit
payment allowed and verified, an unknown-address payment denied, a 50 XLM
over-cap payment denied, and a 7 XLM payment executed only after exact-action
human approval. 7 policy unit tests pass.

## Evidence
- Agent wallet: GBMVDMGWKZVWCSACPJWRAPXVLEUVEIXABTQAIVYXZDYEQFLPNQY4O5UP
- Tx 1 (2.5 XLM, verified): 7606f2e4518c4b8f17d056e854387178f762c921089fa9cf4fbe8fa393c7f492
- Tx 2 (7 XLM approved, verified): 58afc69da3aad56f90c6f0ccff9551af08effb6a95589055121e9701c0729583
- Explorer: https://stellar.expert/explorer/testnet/tx/<hash>

## Blockers before submitting
1. Public repo: needs Anant approval to push to github.com/anant-x (new public repo agentpay-guard).
2. DoraHacks account/registration + submission: needs Anant approval (browser sign-in).
3. Payout wallet if wins: XLM address needed; winners pass ID/selfie + W-8BEN.
4. Optional: 60-90s demo video (screen record of agentpay.py run) — optional per rules.
