from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

import agentpay
from agentpay import Policy, Proposal, decide

V = "G" + "A" * 55
S = "G" + "B" * 55


def pol(**kw):
    return Policy(allowlist={V}, **kw)


def test_allow_small():
    assert decide(pol(), Proposal(V, "2.5", "api", "r"))[0] == "ALLOW"


def test_deny_stranger():
    assert decide(pol(), Proposal(S, "1", "gift", "r"))[0] == "DENY"


def test_deny_over_cap():
    assert decide(pol(), Proposal(V, "50", "big", "r"))[0] == "DENY"


def test_approval_above_threshold():
    assert decide(pol(), Proposal(V, "7", "compute", "r"))[0] == "APPROVAL_REQUIRED"


def test_deny_no_memo():
    assert decide(pol(), Proposal(V, "1", "  ", "r"))[0] == "DENY"


def test_deny_daily_cap():
    p = pol(spent_today_xlm=Decimal(24))
    assert decide(p, Proposal(V, "2", "x", "r"))[0] == "DENY"


def test_deny_zero():
    assert decide(pol(), Proposal(V, "0", "x", "r"))[0] == "DENY"


@pytest.mark.parametrize(
    "amount", ["NaN", "Infinity", "1e0", "1.00000001", "", None, " 2", "1_0"]
)
def test_bad_amount_denied(amount):
    assert decide(pol(), Proposal(V, amount, "api", "r"))[0] == "DENY"


def test_memo_byte_limit_and_threshold():
    assert decide(pol(), Proposal(V, "5", "é" * 14, "r"))[0] == "ALLOW"
    for memo in ["é" * 15, "x" * 29, "a\nb", None]:
        assert decide(pol(), Proposal(V, "1", memo, "r"))[0] == "DENY"


@pytest.mark.parametrize(
    "tty,reply,forced",
    [
        (False, "APPROVE", False),
        (True, "yes", False),
        (True, "APPROVE", True),
        (True, EOFError(), False),
    ],
)
def test_no_implicit_approval(monkeypatch, tty, reply, forced):
    monkeypatch.setattr(agentpay.sys, "stdin", Mock(isatty=lambda: tty))
    prompt = Mock(side_effect=[reply])
    monkeypatch.setattr("builtins.input", prompt)
    send = Mock()
    monkeypatch.setattr(agentpay, "execute", send)
    r = agentpay.process(
        None, None, pol(), Proposal(V, "7", "api", "r"), decline_large=forced
    )
    assert r["state"] == "DECLINED" and "approval" not in r
    send.assert_not_called()
    if forced or not tty:
        prompt.assert_not_called()


def test_confirmed_payment_counts_even_when_verification_fails(monkeypatch):
    monkeypatch.setattr(agentpay.sys, "stdin", Mock(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _: "APPROVE")
    send = Mock(return_value={"tx_hash": "abc", "ledger": 1})
    monkeypatch.setattr(agentpay, "execute", send)
    monkeypatch.setattr(agentpay, "verify", Mock(return_value=False))
    policy = pol(daily_cap_xlm=Decimal(10))
    p, agent = Proposal(V, "7", "api", "r"), Mock(public_key=S)
    result = agentpay.process(None, agent, policy, p)
    assert result["approval"] == "local_terminal_confirmation"
    assert result["state"] == "UNVERIFIED"
    assert agentpay.process(None, agent, policy, p)["state"] == "DENIED"
    send.assert_called_once_with(None, agent, p)


def test_timeout_never_retries_submission(monkeypatch):
    send = Mock(side_effect=requests.Timeout())
    monkeypatch.setattr(agentpay, "execute", send)
    r = agentpay.process(None, None, pol(), Proposal(V, "1", "api", "r"))
    assert r["state"] == "UNKNOWN_OUTCOME"
    send.assert_called_once()


def test_verification_requires_exact_successful_native_payment():
    tx = {
        "hash": "abc",
        "successful": True,
        "operation_count": 1,
        "source_account": S,
        "memo_type": "text",
        "memo": "api",
    }
    op = {
        "transaction_hash": "abc",
        "transaction_successful": True,
        "type": "payment",
        "asset_type": "native",
        "from": S,
        "to": V,
        "amount": "2.5000000",
    }

    def matches(t, ops):
        return agentpay.matches_payment(
            t, ops, "abc", S, Proposal(V, "2.5", "api", "r")
        )

    assert matches(tx, [op])
    for key in tx:
        assert not matches({**tx, key: None}, [op]), key
    for key in op:
        assert not matches(tx, [{**op, key: None}]), key
    assert not matches(tx, [op, op])
    assert not matches(tx, [{**op, "amount": "NaN"}])
    assert not matches(tx, [{**op, "asset_type": "credit_alphanum4"}])


@pytest.mark.parametrize("response", ["success", "timeout", "mismatch"])
def test_sdk_payment_uses_exact_memo_and_retains_local_reference(response):
    from stellar_sdk import Account, Keypair

    agent, vendor = Keypair.random(), Keypair.random()
    server = Mock()
    server.load_account.return_value = Account(agent.public_key, 100)

    def submit(tx):
        if response == "timeout":
            raise requests.Timeout()
        return {
            "hash": tx.hash_hex() if response == "success" else "wrong",
            "ledger": 42,
        }

    server.submit_transaction.side_effect = submit
    proposal = Proposal(vendor.public_key, "7", "é" * 14, "sample")
    result = agentpay.execute(server, agent, proposal)
    server.submit_transaction.assert_called_once()
    envelope = server.submit_transaction.call_args.args[0]
    assert result["tx_hash"] == envelope.hash_hex()
    assert envelope.transaction.memo.memo_text == proposal.memo.encode()
    (operation,) = envelope.transaction.operations
    assert operation.destination.account_id == proposal.destination
    assert operation.amount == proposal.amount_xlm
    if response == "success":
        assert result["ledger"] == 42
    else:
        assert result["state"] == "UNKNOWN_OUTCOME"
