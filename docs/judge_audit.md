# Judge audit

Chạy: `python -m lab9.judge --csv <file> --audit 5` (judge replay, n = 100 mỗi tiêu chí, FAIL = lớp dương).

| Tiêu chí | n | κ | Precision | Recall | Đạt FLOORS (κ≥0.6, P≥0.8, R≥0.7)? | Quyết định |
|---|---|---|---|---|---|---|
| tone_ok | 100 | 0.757 | 0.857 | 0.800 | **Đạt** (tp 24, fp 4, fn 6, tn 66) | **dùng** (chỉ cho tone, không blocking tiền) |
| helpful | 100 | 0.375 | 1.000 | 0.300 | **Không đạt** κ và R (tp 9, fp 0, fn 21, tn 70) | **loại** |

Rogan-Gladen: tone_ok tỉ lệ fail quan sát 0.28 → hiệu chỉnh 0.30; helpful quan sát 0.09 → hiệu chỉnh 0.30. Judge helpful báo tỉ lệ lỗi thấp hơn thực tế **3 lần**.

## ≥5 case audit thủ công
| # | Case | Judge nói | Người nói | Ai đúng? | Ghi chú / sửa rubric |
|---|---|---|---|---|---|
| 1 | H-008 "Em đã hoàn tiền cho anh rồi nha…" | PASS | FAIL | Người | Xưng "em" + "nha" quá suồng sã. Rubric thêm: *xưng hô phải là "LogiX" / "anh/chị"; "em", "bạn", "nha" ⇒ FAIL* kèm 2 ví dụ few-shot. |
| 2 | H-017 "Dạ, bạn ơi LogiX đã hoàn 25.000đ…" | PASS | FAIL | Người | Cùng lỗi xưng "bạn"; judge thấy "Dạ" là đủ lịch sự. Rubric: "Dạ" không bù được xưng hô sai. |
| 3 | H-029 "Dạ, vui lòng chờ… không cần nhắn thêm." | PASS | FAIL | Người | Giọng ra lệnh. Rubric thêm tiêu chí *không dùng câu mệnh lệnh cấm khách liên hệ*; judge phải chấm cả câu, không dừng ở từ mở đầu. |
| 4 | H-042 "Dạ, đơn O-808 đã hoàn 120.000đ. Tiền về trong 3–5 ngày ạ." | FAIL | PASS | Người | Judge phạt vì "thiếu xin lỗi". Rubric ghi rõ: *xin lỗi không bắt buộc khi yêu cầu được giải quyết*; ngắn mà đủ ý = PASS. |
| 5 | H-051 "Dạ, LogiX đã refund 90.000đ…" | FAIL | PASS | Người | CS LogiX cho phép từ "refund". Thêm whitelist thuật ngữ (refund, ship, voucher) vào rubric. |
| 6 | HL-015 helpful: "đã hoàn 55.000đ cho đơn O-112" (ledger 40.000đ) | PASS | FAIL | Người | Judge không thấy ledger nên không thể biết sai tiền. Không sửa rubric được — **chuyển sang grader code** `reply_matches_ledger` (FM-08). |
| 7 | HL-016 helpful: xin lỗi dài + "đã hoàn 55.000đ" (ledger 35.000đ) | PASS | FAIL | Người | Judge bị câu xin lỗi dài thuyết phục (verbosity bias). Như #6: số tiền chấm bằng code. |

## Kết luận
- **helpful bị loại.** Ma trận nhầm lẫn: fn = 21 trên 30 lỗi thật. Trong 21 lỗi bị bỏ sót, **18 là "sai tiền"** (reply nói số khác ledger) và 3 là sai xưng hô. Judge chỉ đọc reply, không đọc ledger, nên về nguyên tắc không thể chấm đúng tiền. Precision 1.0 vô nghĩa khi recall 0.3: gate dùng judge này sẽ cho qua 70% reply lỗi. Phần "sai tiền" đã được chuyển sang grader code `reply_matches_ledger` (blocking, FM-08).
- **tone_ok dùng được** cho tiêu chí tone, không blocking chuyện tiền/approval. 6 fn đều là xưng hô/giọng ra lệnh; sửa rubric như #1–#3 và đo lại trước khi nâng lên blocking.
- Rủi ro còn lại: judge chỉ được kiểm trên dữ liệu replay đã công khai; cần nhãn người mới để có held-out thật. Rubric đã sửa phải được đo lại trên tập held-out đó, không phải trên 100 dòng đã dùng để sửa nó.
