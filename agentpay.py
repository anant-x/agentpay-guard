#!/usr/bin/env python3
"""AgentPay Guard — proof-gated payments for AI agents on Stellar testnet.

An AI agent proposes a payment. A deterministic policy engine (not the model)
decides: allow, require exact-action human approval, or deny. Every decision
produces an action receipt; executed payments are verified on-chain via
Horizon before being marked VERIFIED. Executed != verified.
"""
import argparse, json, sys, time
from dataclasses import dataclass, field, asdict
from decimal import Decimal
import requests
from stellar_sdk import Keypair, Network, Server, TransactionBuilder, Asset

HORIZON = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"

@dataclass
class Policy:
    allowlist: set = field(default_factory=set)   # destination public keys
    per_tx_cap_xlm: Decimal = Decimal("10")
    approval_threshold_xlm: Decimal = Decimal("5")  # above this: human approval
    daily_cap_xlm: Decimal = Decimal("25")
    spent_today_xlm: Decimal = Decimal("0")

@dataclass
class Proposal:
    destination: str
    amount_xlm: str
    memo: str
    reason: str

def decide(policy: Policy, p: Proposal) -> tuple[str, str]:
    """Returns (decision, why). decision in ALLOW / APPROVAL_REQUIRED / DENY."""
    amt = Decimal(p.amount_xlm)
    if amt <= 0:
        return "DENY", "amount must be positive"
    if p.destination not in policy.allowlist:
        return "DENY", "destination not on allowlist"
    if not p.memo.strip():
        return "DENY", "memo required for audit trail"
    if amt > policy.per_tx_cap_xlm:
        return "DENY", f"exceeds per-tx cap {policy.per_tx_cap_xlm} XLM"
    if policy.spent_today_xlm + amt > policy.daily_cap_xlm:
        return "DENY", f"exceeds daily cap {policy.daily_cap_xlm} XLM"
    if amt > policy.approval_threshold_xlm:
        return "APPROVAL_REQUIRED", f"above approval threshold {policy.approval_threshold_xlm} XLM"
    return "ALLOW", "within policy"

def fund(pubkey: str):
    r = requests.get(FRIENDBOT, params={"addr": pubkey}, timeout=60)
    r.raise_for_status()

def balance(server: Server, pubkey: str) -> str:
    acct = server.accounts().account_id(pubkey).call()
    for b in acct["balances"]:
        if b["asset_type"] == "native":
            return b["balance"]
    return "0"

def execute(server: Server, signer: Keypair, p: Proposal) -> dict:
    source = server.load_account(signer.public_key)
    tx = (TransactionBuilder(source, Network.TESTNET_NETWORK_PASSPHRASE, base_fee=100)
          .append_payment_op(p.destination, Asset.native(), p.amount_xlm)
          .add_text_memo(p.memo[:28])
          .set_timeout(60).build())
    tx.sign(signer)
    resp = server.submit_transaction(tx)
    return {"tx_hash": resp["hash"], "ledger": resp["ledger"]}

def verify(server: Server, tx_hash: str, p: Proposal) -> bool:
    """Independent check: fetch tx + operations from Horizon, match amount/dest."""
    for _ in range(10):
        try:
            ops = server.operations().for_transaction(tx_hash).call()["_embedded"]["records"]
            for op in ops:
                if (op.get("type") == "payment" and op.get("to") == p.destination
                        and Decimal(op.get("amount", "0")) == Decimal(p.amount_xlm)):
                    return True
            return False
        except Exception:
            time.sleep(2)
    return False

def run_demo(approve_large: bool = True) -> dict:
    server = Server(HORIZON)
    agent = Keypair.random()       # the AI agent's wallet
    vendor = Keypair.random()      # allowlisted API vendor
    stranger = Keypair.random()    # not allowlisted
    print(f"agent wallet : {agent.public_key}")
    print(f"vendor       : {vendor.public_key}")
    print("funding agent + vendor via friendbot...")
    fund(agent.public_key); fund(vendor.public_key)
    print(f"agent balance: {balance(server, agent.public_key)} XLM")

    policy = Policy(allowlist={vendor.public_key})
    proposals = [
        Proposal(vendor.public_key, "2.5", "api-credits", "agent buys API credits"),
        Proposal(stranger.public_key, "1", "gift", "agent tries unknown address"),
        Proposal(vendor.public_key, "50", "big-order", "agent tries over-cap payment"),
        Proposal(vendor.public_key, "7", "compute", "above threshold, needs human approval"),
    ]
    receipts = []
    for p in proposals:
        decision, why = decide(policy, p)
        receipt = {"proposal": asdict(p), "decision": decision, "why": why,
                   "state": "PLANNED", "tx_hash": None}
        print(f"\nproposal {p.amount_xlm} XLM -> {p.destination[:8]}... ({p.reason})")
        print(f"  policy: {decision} — {why}")
        if decision == "APPROVAL_REQUIRED":
            # Exact-action approval: human sees destination+amount+memo, approves that only.
            print(f"  approval requested for exactly {p.amount_xlm} XLM to {p.destination} memo={p.memo!r}")
            if approve_large:
                decision = "ALLOW"; receipt["approved_by_human"] = True
                print("  human approved exact action")
            else:
                receipt["state"] = "DECLINED"; print("  human declined — nothing sent")
        if decision == "ALLOW":
            result = execute(server, agent, p)
            receipt.update(result); receipt["state"] = "EXECUTED"
            policy.spent_today_xlm += Decimal(p.amount_xlm)
            ok = verify(server, result["tx_hash"], p)
            receipt["state"] = "VERIFIED" if ok else "UNVERIFIED"
            print(f"  tx {result['tx_hash']}")
            print(f"  https://stellar.expert/explorer/testnet/tx/{result['tx_hash']}")
            print(f"  verification: {receipt['state']}")
        elif decision == "DENY":
            receipt["state"] = "DENIED"
        receipts.append(receipt)

    print(f"\nagent balance after: {balance(server, agent.public_key)} XLM")
    print(f"vendor balance     : {balance(server, vendor.public_key)} XLM")
    out = {"network": "stellar-testnet", "agent": agent.public_key,
           "vendor": vendor.public_key, "receipts": receipts}
    with open("receipts.json", "w") as f:
        json.dump(out, f, indent=2)
    print("receipts written to receipts.json")
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--decline-large", action="store_true",
                    help="simulate human declining the above-threshold payment")
    args = ap.parse_args()
    run_demo(approve_large=not args.decline_large)
