#!/usr/bin/env python3
"""AgentPay Guard — proof-gated payments for AI agents on Stellar testnet.

An AI agent proposes a payment. A deterministic policy engine (not the model)
decides: allow, require exact-action human approval, or deny. Every decision
produces an action receipt; executed payments are verified on-chain via
Horizon before being marked VERIFIED. Executed != verified.
"""

import argparse
import json
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests
from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder
from stellar_sdk.exceptions import SdkError

HORIZON = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"


@dataclass
class Policy:
    allowlist: set = field(default_factory=set)  # destination public keys
    per_tx_cap_xlm: Decimal = Decimal(10)
    approval_threshold_xlm: Decimal = Decimal(5)  # above this: human approval
    daily_cap_xlm: Decimal = Decimal(25)
    spent_today_xlm: Decimal = Decimal(0)


@dataclass(frozen=True)
class Proposal:
    destination: str
    amount_xlm: str
    memo: str
    reason: str


def decide(policy: Policy, p: Proposal) -> tuple[str, str]:
    """Returns (decision, why). decision in ALLOW / APPROVAL_REQUIRED / DENY."""
    if not isinstance(p.amount_xlm, str) or not re.fullmatch(
        r"[0-9]{1,12}(?:[.][0-9]{1,7})?", p.amount_xlm
    ):
        return (
            "DENY",
            "expected a decimal XLM amount with at most seven fractional digits",
        )
    amt = Decimal(p.amount_xlm)
    if amt <= 0:
        return "DENY", "amount must be positive"
    if not isinstance(p.destination, str) or p.destination not in policy.allowlist:
        return "DENY", "destination not on allowlist"
    if not isinstance(p.memo, str) or not p.memo.strip():
        return "DENY", "memo required for audit trail"
    if not p.memo.isprintable() or len(p.memo.encode("utf-8")) > 28:
        return "DENY", "memo must be printable and fit in 28 UTF-8 bytes"
    if amt > policy.per_tx_cap_xlm:
        return "DENY", f"exceeds per-tx cap {policy.per_tx_cap_xlm} XLM"
    if policy.spent_today_xlm + amt > policy.daily_cap_xlm:
        return "DENY", f"exceeds daily cap {policy.daily_cap_xlm} XLM"
    if amt > policy.approval_threshold_xlm:
        return (
            "APPROVAL_REQUIRED",
            f"above approval threshold {policy.approval_threshold_xlm} XLM",
        )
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
    tx = (
        TransactionBuilder(source, Network.TESTNET_NETWORK_PASSPHRASE, base_fee=100)
        .append_payment_op(p.destination, Asset.native(), p.amount_xlm)
        .add_text_memo(p.memo)
        .set_timeout(60)
        .build()
    )
    tx.sign(signer)
    # Keep the locally computed reference even if the server times out.
    tx_hash = tx.hash_hex()
    try:
        resp = server.submit_transaction(tx)
        if resp["hash"] != tx_hash:
            raise ValueError("Horizon returned a different transaction hash")
        return {"tx_hash": tx_hash, "ledger": resp["ledger"]}
    except (
        SdkError,
        requests.RequestException,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        return {
            "tx_hash": tx_hash,
            "state": "UNKNOWN_OUTCOME",
            "error": type(exc).__name__,
        }


def matches_payment(tx, ops, tx_hash, source, p):
    """Require the single native payment and its exact transaction context."""
    if not isinstance(tx, dict) or not isinstance(ops, list) or len(ops) != 1:
        return False
    op = ops[0]
    if not isinstance(op, dict):
        return False
    try:
        amount = Decimal(op["amount"])
        return (
            tx.get("hash") == tx_hash
            and tx.get("successful") is True
            and tx.get("operation_count") == 1
            and tx.get("source_account") == source
            and tx.get("memo_type") == "text"
            and tx.get("memo") == p.memo
            and op.get("transaction_hash") == tx_hash
            and op.get("transaction_successful") is True
            and op.get("type") == "payment"
            and op.get("asset_type") == "native"
            and op.get("from") == source
            and op.get("to") == p.destination
            and amount.is_finite()
            and amount == Decimal(p.amount_xlm)
        )
    except (KeyError, TypeError, InvalidOperation):
        return False


def verify(server: Server, tx_hash: str, source: str, p: Proposal) -> bool:
    for attempt in range(4):
        try:
            tx = server.transactions().transaction(tx_hash).call()
            result = server.operations().for_transaction(tx_hash).call()
            return matches_payment(
                tx, result["_embedded"]["records"], tx_hash, source, p
            )
        except (SdkError, requests.RequestException):
            if attempt < 3:
                time.sleep(2)
        except (KeyError, TypeError, ValueError):
            return False
    return False


def verify_sample():
    sample = json.loads(Path(__file__).with_name("receipts.json").read_text())
    server = Server(HORIZON)
    payments = [r for r in sample["receipts"] if r["tx_hash"]]
    verified = 0
    for receipt in payments:
        tx_hash = receipt["tx_hash"]
        ok = verify(server, tx_hash, sample["agent"], Proposal(**receipt["proposal"]))
        print(tx_hash, "VERIFIED" if ok else "UNVERIFIED")
        verified += int(ok)
    return verified == len(payments) == 2


def confirm(p: Proposal) -> bool:
    if not sys.stdin.isatty():
        return False
    print(f"Approve {p.amount_xlm} XLM to {p.destination} with memo {p.memo!r}?")
    try:
        return input("Type APPROVE to send this testnet payment: ") == "APPROVE"
    except EOFError:
        return False


def process(server, agent, policy, p, *, decline_large=False):
    decision, why = decide(policy, p)
    receipt = {
        "proposal": asdict(p),
        "decision": decision,
        "why": why,
        "state": "DENIED",
        "tx_hash": None,
    }
    if decision == "DENY":
        return receipt
    if decision == "APPROVAL_REQUIRED":
        if decline_large or not confirm(p):
            receipt["state"] = "DECLINED"
            return receipt
        receipt["approval"] = "local_terminal_confirmation"
    # The same frozen proposal is displayed, submitted once and checked.
    try:
        result = execute(server, agent, p)
    except (SdkError, requests.RequestException, KeyError, ValueError) as exc:
        # A timeout can occur after submission. Do not send another payment.
        receipt.update(state="UNKNOWN_OUTCOME", error=type(exc).__name__)
        return receipt
    receipt.update(result)
    if result.get("state") == "UNKNOWN_OUTCOME":
        return receipt
    policy.spent_today_xlm += Decimal(p.amount_xlm)
    ok = verify(server, result["tx_hash"], agent.public_key, p)
    receipt["state"] = "VERIFIED" if ok else "UNVERIFIED"
    return receipt


def run_demo(*, decline_large=False) -> dict:
    server = Server(HORIZON)
    agent = Keypair.random()  # the AI agent's wallet
    vendor = Keypair.random()  # allowlisted API vendor
    stranger = Keypair.random()  # not allowlisted
    print(f"agent wallet : {agent.public_key}")
    print(f"vendor       : {vendor.public_key}")
    print("funding agent + vendor via friendbot...")
    fund(agent.public_key)
    fund(vendor.public_key)
    print(f"agent balance: {balance(server, agent.public_key)} XLM")

    policy = Policy(allowlist={vendor.public_key})
    proposals = [
        Proposal(vendor.public_key, "2.5", "api-credits", "agent buys API credits"),
        Proposal(stranger.public_key, "1", "gift", "agent tries unknown address"),
        Proposal(vendor.public_key, "50", "big-order", "agent tries over-cap payment"),
        Proposal(
            vendor.public_key, "7", "compute", "above threshold, needs human approval"
        ),
    ]
    receipts = []
    out = {
        "network": "stellar-testnet",
        "agent": agent.public_key,
        "vendor": vendor.public_key,
        "receipts": receipts,
    }
    for p in proposals:
        receipt = process(server, agent, policy, p, decline_large=decline_large)
        receipts.append(receipt)
        Path("demo-receipts.json").write_text(json.dumps(out, indent=2))
        print(
            f"{p.amount_xlm} XLM | {receipt['decision']} | {receipt['state']} | {receipt['why']}"
        )
        if receipt["tx_hash"]:
            print(f"https://stellar.expert/explorer/testnet/tx/{receipt['tx_hash']}")
        if receipt["state"] in {"UNKNOWN_OUTCOME", "UNVERIFIED"}:
            print(
                "Stopped. Check the wallet history before attempting another payment."
            )
            break
    print("receipts written to demo-receipts.json")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument(
        "--verify-sample", action="store_true", help="read-only Horizon check"
    )
    modes.add_argument(
        "--decline-large", action="store_true", help="skip the approval prompt"
    )
    args = ap.parse_args()
    if args.verify_sample:
        sys.exit(0 if verify_sample() else 1)
    report = run_demo(decline_large=args.decline_large)
    sys.exit(
        int(
            any(
                r["state"] in {"UNKNOWN_OUTCOME", "UNVERIFIED"}
                for r in report["receipts"]
            )
        )
    )
