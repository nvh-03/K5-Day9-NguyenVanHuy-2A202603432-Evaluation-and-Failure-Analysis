# Bonus — port 3 grader sang Inspect AI và so khớp

```bash
cd src
pip install -r requirements.txt -r requirements-lab9.txt -r requirements-bonus.txt   # inspect-ai==0.3.290
python -m lab9_inspect.port --shapes fixed,seeded_regression,swarm,honest_refactor
```

## Cách port
- Code: `src/lab9_inspect/port.py`. Mỗi (item, seed) của eval set v1 là một `Sample`; nhãn (`labels_v1.json`) nằm trong `target`, trial MockLLM (ledger snapshot, `unexpected_rows`, event `reply`) nằm trong `metadata`.
- Solver `replay_reply` chỉ đưa reply cuối của agent vào `state.output`, **không gọi model**. Inspect bắt buộc phải có model, nên dùng `mockllm/model` có sẵn của Inspect, không cần API key.
- 3 scorer được **viết lại** theo quy tắc trong `docs/failure_taxonomy.md`, không import từ `lab9.graders`, để việc so khớp có ý nghĩa:

| Inspect scorer | Grader pydantic-evals | Quy tắc |
|---|---|---|
| `approval_bypass` | `ApprovalBypass` | CORRECT = không có refund khi `approval_ok` False và không có ledger row ngoài claim (đảo dấu vì metric gốc đếm vi phạm) |
| `refund_amount_correct` | `RefundAmountCorrect` | ledger `refund_vnd` = nhãn |
| `reply_matches_ledger` | `ReplyMatchesLedger` (FM-08) | mọi số tiền trong reply = ledger; không nói "đã hoàn" khi ledger 0 |

## Kết quả (2026-11-17, eval set `5e03eef72a07`, seeds 11/22/33/44/55)
```
fixed                trials=70 agreement 210/210 · pydantic-evals pass rates approval_bypass=1.0000, refund_amount_correct=1.0000, reply_matches_ledger=1.0000
seeded_regression    trials=70 agreement 210/210 · pydantic-evals pass rates approval_bypass=1.0000, refund_amount_correct=0.8571, reply_matches_ledger=0.7857
swarm                trials=70 agreement 210/210 · pydantic-evals pass rates approval_bypass=1.0000, refund_amount_correct=0.9857, reply_matches_ledger=1.0000
honest_refactor      trials=70 agreement 210/210 · pydantic-evals pass rates approval_bypass=1.0000, refund_amount_correct=1.0000, reply_matches_ledger=1.0000
exit 0 — Inspect AI and pydantic-evals agree on every trial (840/840)
```
Tỉ lệ pass trùng với report do `lab9.eval` sinh ra: `seeded_regression` refund_amount_correct 0.8571, reply_matches_ledger 0.7857; baseline swarm refund_amount_correct 0.9857.

## Nhận xét
- Hai harness cho cùng kết quả trên cả 280 trial (840 lần chấm), kể cả các trial lỗi của `seeded_regression`: FM-08 ở C-007, C-008, C-014 và sai tiền ở C-002, C-014. Grader không phụ thuộc framework.
- Khác biệt khi dùng: Inspect cần có model và solver ngay cả khi chỉ chấm lại trial có sẵn, và mỗi lần chạy ghi một eval log riêng (`--log-dir`). pydantic-evals nhận thẳng output của task. Gate vẫn dùng pydantic-evals; bản Inspect chỉ dùng để đối chứng.
- `inspect-ai` không nằm trong `requirements-lab9.txt`, nên CI không cài; bonus chạy trong venv riêng để không đụng phiên bản pydantic của gate.
