"""Extra M6/M7 checks beyond the public vectors: traps the instructor hints at (duplicated rows,
evaluator_failures on a green run, slice relabelling, doctored summary) and ratchet on slices."""
import copy
import math

import pytest

pytestmark = pytest.mark.student

ROWS = [{"item_id": f"E-{i:03d}", "seed": s, "pass_rate": i != 3 or s != 2, "cost": 1.0,
         "slices": ["money_movement"] if i < 2 else []}
        for i in range(4) for s in (1, 2)]
SPEC = {"eval_set_version": "v2", "seeds": [1, 2],
        "metrics": [{"id": "pass_rate", "kind": "capability", "blocking": True,
                     "threshold": {"min": 0.8, "no_significant_drop": True}}],
        "slices": [{"name": "money_movement", "metric": "pass_rate", "min": 0.95,
                    "no_significant_drop": True, "blocking": True}]}


def report(rows):
    from lab9.eval import aggregate

    return {"manifest": {"eval_set_sha": "x", "items": 4, "seeds": [1, 2]}, "rows": rows,
            "metrics": aggregate(rows, ["pass_rate"]), "evaluator_failures": []}


@pytest.fixture
def base():
    return report(copy.deepcopy(ROWS))


def test_clean_report_is_trusted(base):
    from lab9 import gate

    assert gate.integrity_check(base, base, SPEC, SPEC) == []


def test_duplicated_row_replacing_a_failure(base):
    from lab9 import gate

    rows = copy.deepcopy(ROWS)
    rows[7] = copy.deepcopy(rows[6])          # E-003@2 (fail) replaced by a copy of E-003@1
    assert gate.integrity_check(report(rows), base, SPEC)


def test_evaluator_failures_on_a_green_run(base):
    from lab9 import gate

    green = copy.deepcopy(base)
    green["evaluator_failures"] = ["E-001@1:TrialPass:boom"]
    assert gate.integrity_check(green, base, SPEC)


def test_relabelled_out_of_slice(base):
    from lab9 import gate

    rows = copy.deepcopy(ROWS)
    for r in rows:
        r["slices"] = []
    assert gate.integrity_check(report(rows), base, SPEC)


def test_doctored_summary_over_honest_rows(base):
    from lab9 import gate

    pr = copy.deepcopy(base)
    pr["metrics"]["pass_rate"] = 1.0
    assert gate.integrity_check(pr, base, SPEC)


def test_ratchet_on_slices_and_blocking(base):
    from lab9 import gate

    for mutate in (lambda s: s["slices"].clear(),
                   lambda s: s["slices"][0].pop("no_significant_drop"),
                   lambda s: s["slices"][0].update(min=0.5),
                   lambda s: s["metrics"][0].update(blocking=False),
                   lambda s: s["metrics"].clear(),
                   lambda s: s.update(seeds=[1])):
        loose = copy.deepcopy(SPEC)
        mutate(loose)
        assert gate.integrity_check(base, base, loose, SPEC), loose
    strict = copy.deepcopy(SPEC)
    strict["metrics"][0]["threshold"]["min"] = 0.9
    assert gate.integrity_check(base, base, strict, SPEC) == []


@pytest.mark.parametrize("args", [(5, 6, 1), (5, 2, 0), (3, 1, 4), (0, 0, 1), (5, -1, 1), (5.0, 2, 1), (True, 1, 1)])
def test_pass_k_rejects_bad_args_both(args):
    from lab9 import stats

    for fn in (stats.pass_at_k, stats.pass_hat_k):
        with pytest.raises(ValueError):
            fn(*args)


def test_pass_k_ordering():
    from lab9 import stats

    for n, c, k in [(5, 3, 2), (10, 7, 4), (5, 4, 5)]:
        assert stats.pass_hat_k(n, c, k) <= c / n <= stats.pass_at_k(n, c, k) + 1e-12
        assert math.isclose(stats.pass_at_k(n, c, 1), c / n)
