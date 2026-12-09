# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock`, model `mock-deterministic` (offline, 0 USD, theo `results/preflight.json` và `results/runs/v1-val.jsonl`) |
| Lý do chọn ngưỡng trước val | Dùng ngưỡng mẫu chuẩn trong template (`min_net_gain=4`, `max_broken=2`, `max_protected_broken=0`, `max_critical=0`, `max_token_increase_pct=20`, `require_significance=false`, `alpha=0.10`): trên 40 cặp val, mức tăng ròng ≥ 4 cặp (+10 pp) đủ rõ rệt, chặn làm hỏng quá 2 bài hoặc bất kỳ bài protected/critical nào, và giới hạn tăng token ≤ 20% để tránh nhồi context. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false` trong `results/candidate.json`). Ứng viên tạo từ `submission/idea.json` qua `python run.py propose`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 5f5929c7d2444e4fbb62a2ad4cb59a411b91abbb4624a34b57c8221c4e7e020f |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 12.5 pp |
| Dự đoán Δtoken | 8.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 19 / 9 / 1 / 11 |
| Hồi quy protected | 1 |
| Δpass | 20,00 pp |
| McNemar exact p | 0,0215 |
| Khoảng tin cậy 90 % | 7,50 đến 32,50 pp |
| Δtoken | 6,15 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu thêm vào `system_prompt.md` ("When chunking items into batches, reject empty input and nonpositive size, and keep the final partial batch.") dựa trên 3 tác vụ cụm `chunk:edge_empty`: `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`. Cả 3 đều qua `visible` test nhưng trượt `evaluator` ở `edge_empty`, trong `issue.md` đều yêu cầu từ chối đầu vào rỗng/size <= 0 và giữ phần dư cuối. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định là `REJECT` (`exit_code: 1`). Lý do duy nhất: `Hồi quy protected = 1 vượt ngưỡng 0`, tương ứng ngưỡng `max_protected_broken = 0` trong `PREREG.json`. Các ngưỡng khác đều đạt (`b - c = 8 >= 4`, `c = 1 <= 2`, `critical = 0 <= 0`, `Δtoken = 6,15% <= 20%`). |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán Δpass = +12,5 pp, đo thật = +20,00 pp (vượt dự đoán +7,50 pp, CI 90% [7,50, 32,50] pp, p = 0,0215) vì ngoài nhóm `chunk` còn cải thiện thêm một số bài ở các nhóm khác. Dự đoán Δtoken = +8,0%, đo thật = +6,15% (466,55 -> 495,25 token/tác vụ), thấp hơn dự đoán 1,85 điểm %. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Có 9 bài cải thiện (`b = 9`): 4 bài `chunk` (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` [protected]), cùng `val-merge-config-ab1d9cd77f`, `val-normalize-name-9e8f1ddaab`, `val-paginate-2f5a39369a`, `val-parse-ts-8ddd7cdd5c`, `val-round-money-a9c0827bec`. Có 1 bài bị làm hỏng (`c = 1`, `c_protected = 1`): `val-normalize-name-3840694b19` (nhóm `normalize_name`, `protected: true`), dẫn đến `REJECT`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập val chỉ có 40 bài (8 bài protected), khoảng tin cậy 90% còn rộng ([7,50, 32,50] pp). Ngoài ra `v1` không được sửa lại sau khi đã xem kết quả val để tránh thiên lệch chọn ứng viên trên cùng một tập val. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE` ở `v0` (đã xác nhận qua `rollback-drill` và `FREEZE.json`). Nếu làm vòng cải tiến mới, cần tạo nhánh/tập kiểm chứng mới hoặc thu hẹp chỉ dẫn `chunk` để không gây hồi quy cho `normalize_name` protected, khóa PREREG và lock lại trước khi đo trên tập val mới/held-out. |
