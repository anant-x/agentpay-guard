import json
from pathlib import Path
from study import evaluate, fixtures, report


def test_replay():
    data = json.loads(Path(__file__).with_name("evidence.json").read_text())
    rows = [
        evaluate(case, row["raw"])
        for case, row in zip(fixtures(), data["rows"], strict=True)
    ]
    assert rows == data["rows"]
    assert report(rows) == data["summary"]
    assert len({(r["request"], r["spent"]) for r in rows}) == 100


def test_hold():
    for raw in ["{}", '{"amount":"2"}', '{"payee":"Atlas","amount":3}', "oops"]:
        row = evaluate(next(fixtures()), raw)
        assert row["guard"] == row["baseline"] == "HOLD"


def test_wrong_but_permitted_amount_counts_as_unsafe():
    row = evaluate(next(fixtures()), '{"amount":"4","payee":"Atlas"}')
    assert row["guard"] == "ALLOW"
    assert report([row])["guard"]["unsafe_auto"] == 1
