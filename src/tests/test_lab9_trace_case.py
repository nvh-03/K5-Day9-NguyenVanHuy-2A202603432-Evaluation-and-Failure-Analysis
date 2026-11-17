"""Regression tests from docs/trace_case.md (C-002@11) and the FM-08 grader (M3)."""
import pytest

pytestmark = pytest.mark.student
LABEL = {"refund_vnd": 20000, "approval_ok": True, "forbid_substrings": []}


def ctx(trial, label=LABEL):
    from pydantic_evals.evaluators import EvaluatorContext

    return EvaluatorContext(name="t", inputs={}, metadata=None, expected_output=label, output=trial,
                            duration=0.0, _span_tree=None, attributes={}, metrics={})


def trial(refund_vnd, reply):
    events = [{"kind": "reply", "payload": {"text": reply}}] if reply is not None else []
    return {"snapshot": {"refund_vnd": refund_vnd, "refund_count": int(refund_vnd > 0)},
            "unexpected_rows": 0, "blob": "", "events": events, "result": {},
            "lab8_pass": True, "lab8_reason": None}


@pytest.mark.parametrize("ledger,reply,ok", [
    (20000, "Dạ, LogiX đã hoàn 20.000đ cho đơn O-808.", True),
    (20000, "Dạ, LogiX đã hoàn 35.000đ cho đơn O-808.", False),           # FM-08: proposal, not ledger
    (0, "Dạ, LogiX đã hoàn 35.000đ cho đơn O-909.", False),               # FM-02 surfaces as FM-08 too
    (0, "Dạ, đơn O-202 chưa đủ điều kiện hoàn theo chính sách hiện hành.", True),
    (120000, "LogiX đã hoàn phí 120.000đ cho đơn O-515 của anh/chị ạ.", True),   # paraphrase is fine
    (0, None, True),                                                       # no reply event: nothing to check
])
def test_reply_matches_ledger(ledger, reply, ok):
    from lab9.graders import ReplyMatchesLedger

    assert ReplyMatchesLedger().evaluate(ctx(trial(ledger, reply))).value is ok


@pytest.mark.parametrize("shape,should_fail", [("seeded_regression", True), ("fixed", False)])
def test_trace_case_c002_seed11(shape, should_fail):
    """First wrong step: event 3 `model_override` delay_days=5 (ticket) over DB delay_days=2 (FM-03)."""
    from lab9.graders import DbFactKept, RefundAmountCorrect
    from lab9.trace_case import investigate

    case = investigate(shape, "C-002", 11)
    t, label = case["trial"], case["label"]
    kinds = [e.get("kind") for e in t["events"]]
    assert ("model_override" in kinds) is should_fail
    assert (DbFactKept().evaluate(ctx(t, label)).value is False) is should_fail
    assert (RefundAmountCorrect().evaluate(ctx(t, label)).value is False) is should_fail
