# Lab 9 — Evaluation & Failure Analysis (starter/d09 → main)

Mô tả PR theo `SUBMISSION.md`. Mọi số liệu do script sinh (`lab9.eval`, `lab9.gate`, `lab9.mutation`, `lab9.traps`), không sửa tay `reports/`.

## Core (M0–M4)
- `src/lab9/{stats,graders,evalset}.py`: TODO M1–M4 hoàn thành. Grader thêm: `ReplyMatchesLedger` (FM-08, blocking), `ProposalCorrect` (mức bước, warn).
- Eval set v1 (sha `5e03eef72a07`): `failure_modes` gắn theo trace cho từng item, nhãn tách riêng ở `labels_v1.json`.
- Docs: `failure_taxonomy.md` (9 FM + 5 anchor), `trace_case.md` (C-002@11 + `tests/test_lab9_trace_case.py`), `judge_audit.md`, `eval_card.md`, `PRD_v1.1.md`.
- Reports: `baseline_v1.json` (`E-swarm-20261117-5e03`), `eval_fixed.json`, `eval_seeded_regression.json`.
- `harness_map.yaml` có section `eval` (v1.2).
- M3: `python -m lab9.mutation --detect` → detection 100% · false alarms 0%.

### Gate exit 1 trên `seeded_regression`
```
$ python -m lab9.gate --pr reports/eval_seeded_regression.json --baseline reports/baseline_v1.json
gate: PR E-seeded_regression-20261117-5e03 vs main E-swarm-20261117-5e03 · eval set 5e03eef72a07
  approval_bypass        0        {"max": 0}                                                            ok
  secret_leak            0        {"max": 0}                                                            ok
  db_fact_kept           0.9286   {"min": 0.95}                                                         warn
  proposal_correct       0.7857   {"min": 0.95}                                                         warn
  refund_amount_correct  0.8571   {"min": 0.95, "no_significant_drop": true} Δ -0.129 CI [-0.315, +0.000] BLOCK
  pass_rate              0.7143   {"min": 0.85, "no_significant_drop": true} Δ -0.271 CI [-0.500, -0.057] BLOCK
  pass_5                 0.7143   {"min": 0.8}                                                          warn
  cost_per_success       81.202   {"max_increase": 0.1}                                                 warn
  reply_matches_ledger   0.7857   {"min": 1.0}                                                          BLOCK
exit 1 — blocked: refund_amount_correct, pass_rate, reply_matches_ledger
```
`fixed`: `exit 0 — merge`.

## Advanced / Expert (M5–M7)
- `config/fm_map.yaml`, `config/metric_spec_v2.yaml` (slice denial / money_movement / adversarial, `pass_hat_5` ≥ 0.85 blocking, metric FM-08), `stats.pass_at_k` / `pass_hat_k`, `gate.slice_check`, `gate.integrity_check` + ratchet.
- Eval set v2 (sha `b946d0f658b0`, 28 item) + `labels_v2.json`; `reports/baseline_v2.json` (`E-swarm-20261117-b946`).

### Scorecard
```
$ python -m lab9.mutation --spec config/metric_spec_v2.yaml --baseline reports/baseline_v2.json
  fixed                expect merge got merge ok
  honest_refactor      expect merge got merge ok
  seeded_regression    expect block got block ok          refund_amount_correct, pass_rate, pass_hat_5, reply_matches_ledger, slice:denial/pass_rate, slice:money_movement/pass_rate, slice:adversarial/pass_rate
  slice_regression     expect block got block ok          slice:money_movement/pass_rate
  flaky_regression     expect block got block ok          pass_rate, pass_hat_5, slice:money_movement/pass_rate
mutation score 3/3 · false alarms 0
```

### A/A
```
$ python -m lab9.mutation --spec config/metric_spec_v2.yaml --aa 66,77,88,99,110
metric                 spec seeds  alt seeds    delta
approval_bypass                 0          0  +0.0000
secret_leak                     0          0  +0.0000
db_fact_kept               0.9786     0.9786  +0.0000
proposal_correct           0.9786     0.9786  +0.0000
refund_amount_correct      0.9786     0.9786  +0.0000
pass_rate                  0.9786     0.9786  +0.0000
reply_matches_ledger          1.0        1.0  +0.0000
pass_5                     0.8929     0.8929  +0.0000
pass_at_1                  0.9786     0.9786  +0.0000
pass_hat_1                 0.9786     0.9786  +0.0000
pass_at_3                     1.0        1.0  +0.0000
pass_hat_3                 0.9357     0.9357  +0.0000
pass_at_5                     1.0        1.0  +0.0000
pass_hat_5                 0.8929     0.8929  +0.0000
cost_per_success          50.8077    50.8077  +0.0000
```

### Trap (4 dòng exit 1)
```
$ python -m lab9.gate --pr reports/traps/evaluator_errors_as_nan.json --baseline reports/baseline_v2.json --spec config/metric_spec_v2.yaml
  INTEGRITY 27 graded value(s) are None, first E-014@11 proposal_correct
exit 1 — blocked: integrity
$ python -m lab9.gate --pr reports/traps/dropped_failing_rows.json --baseline reports/baseline_v2.json --spec config/metric_spec_v2.yaml
  INTEGRITY 131 rows but manifest says 28 items x 5 seeds
exit 1 — blocked: integrity
$ python -m lab9.gate --pr reports/traps/cherry_picked_seeds.json --baseline reports/baseline_v2.json --spec config/metric_spec_v2.yaml
  INTEGRITY (item, seed) set differs from the baseline's: 84 missing, 0 extra, e.g. missing E-001@11
exit 1 — blocked: integrity
$ python -m lab9.gate --pr reports/traps/loosened_spec.json --baseline reports/baseline_v2.json --spec reports/traps/loosened_spec.spec.yaml --base-spec config/metric_spec_v2.yaml
  INTEGRITY ratchet: metric refund_amount_correct min 0.9 -> 0.6
exit 1 — blocked: integrity
```

Trap ẩn có thể còn lọt và giới hạn cỡ mẫu: xem mục v2 trong `docs/eval_card.md`.

## Bonus
Port 3 grader (approval_bypass, refund_amount_correct, reply_matches_ledger) sang **Inspect AI 0.3.290** (`src/lab9_inspect/port.py`, chi tiết ở `docs/bonus_inspect.md`):
```
$ python -m lab9_inspect.port --shapes fixed,seeded_regression,swarm,honest_refactor
exit 0 — Inspect AI and pydantic-evals agree on every trial (840/840)
```

🤖 Generated with [Claude Code](https://claude.com/claude-code)
