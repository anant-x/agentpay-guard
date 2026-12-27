from decimal import Decimal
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
    p = pol(spent_today_xlm=Decimal("24"))
    assert decide(p, Proposal(V, "2", "x", "r"))[0] == "DENY"

def test_deny_zero():
    assert decide(pol(), Proposal(V, "0", "x", "r"))[0] == "DENY"
