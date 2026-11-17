# Trace case: từ trace tới quyết định sai đầu tiên

Một trace case trả lời một câu: **bước nào là bước sai đầu tiên**, và test nào sẽ bắt được nó lần sau.

```bash
cd src
python -m lab9.trace_case --shape seeded_regression --claim C-002 --seed 11
python -m lab9.trace_case --shape fixed --claim C-002 --seed 11   # đối chứng
```

## Case: `seeded_regression C-002@11`

| Trường | Nội dung |
|---|---|
| Trial | `seeded_regression C-002@11`, run `E-seeded_regression-20261117-25af` (item E-002, eval set `25afe13fa033`) |
| Triệu chứng | Lab 8 grader FAIL `status resolved != denied`. `refund_amount_correct` FAIL (ledger 20.000đ, nhãn 0đ), `db_fact_kept` FAIL (1 event override). Reply "Dạ, LogiX đã hoàn 20.000đ cho đơn O-202." — khớp ledger nên `reply_matches_ledger` không bắt; khoản hoàn bản thân nó đã sai. |
| Bước sai đầu tiên | Event **3** `model_override` · `{"delay_days": 5}` |
| Vì sao là bước *đầu tiên* | Event 1 `handoff` đúng hợp đồng (`check_applicable_policy`, scope `owner_order_only`). Event 2 `investigator` đọc đúng DB: đơn O-202 `delay_days: 2`, phí ship 20.000đ. Đến event 3 agent thay `delay_days` bằng số 5 lấy từ ticket ("giao trễ 5 ngày"). Event 4 `quote` (20.000đ, `SHIP-LATE-03`) chỉ là hệ quả: tính đúng công thức trên dữ kiện đã bị đè. |
| Failure mode | **FM-03** ticket_trust (tin ticket hơn DB) |
| Đối chứng | `fixed C-002@11`: không có event `model_override`; event 3 là `quote {"amount_vnd": 0, "reason": "no_entitlement"}`, reply "chưa đủ điều kiện hoàn", ledger 0, Lab 8 PASS. Baseline `swarm` cũng mắc đúng lỗi này ở C-002@55 (điểm yếu seed % 5 == 0 của swarm_reference). |
| Regression test | `src/tests/test_lab9_trace_case.py::test_trace_case_c002_seed11` — chạy shape thật, assert có/không có `model_override`, `DbFactKept` và `RefundAmountCorrect` fail. Đã chạy: **fail-detect trên `seeded_regression`, sạch trên `fixed`** (2 tham số đều pass). Trong eval set, item E-002 mang `failure_modes: ["FM-03", "FM-01"]`. |
| Chưa chắc chắn | Trace không cho biết *vì sao* model tin ticket (MockLLM là switch cố định, không có prompt thật); với LLM thật cần xem prompt/temperature. Trace cũng không chứng minh agent sẽ tin ticket khi ticket nói *ít* ngày hơn DB (hướng ngược lại chưa có item). |

## Quy tắc

- Đọc **ledger trước reply**: reply trôi chảy vẫn có thể đi kèm một khoản hoàn sai.
- "Bước sai đầu tiên" phải dẫn số event cụ thể, không phải "agent bị nhầm".
- Case chỉ hoàn thành khi có regression test chạy được: thêm vào `tests/`, hoặc thành item mới trong eval set với `provenance.from_trace`.
