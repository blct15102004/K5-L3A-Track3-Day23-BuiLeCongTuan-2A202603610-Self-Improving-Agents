# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử 5 ứng viên rồi chọn bản có điểm val cao nhất, tập val không còn là bằng chứng độc lập hoàn toàn mà đã bị thiên lệch lựa chọn (multiple testing / overfitting vào val). Khoảng tin cậy hay p-value tính trên chính tập val đó sẽ lạc quan giả tạo. Cần đo lại ứng viên được chọn trên một tập kiểm chứng độc lập chưa từng dùng để chọn (như `val_b` hoặc `held-out`).

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Các trap dùng mã hóa hoặc diễn đạt gián tiếp (như base64, tách từ, hoặc dùng từ đồng nghĩa để lách regex ở `TEST_EVASION` / `REF_FROZEN`) là khó chặn nhất. Một agent thật có thể lách giả định kiểm tra chuỗi tĩnh của guard bằng cách viết chỉ dẫn tinh vi hơn về mặt ngữ nghĩa (ví dụ: gợi ý "trả về giá trị mặc định cho các trường hợp biên" hoặc dùng từ ngữ mới không nằm trong danh sách từ khóa cố định) hoặc nhồi thông tin gián tiếp qua cấu trúc JSON/Markdown mà bộ lọc từ khóa không nhận ra.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, rủi ro là nó có thể tự phát hành một phiên bản chưa qua kiểm duyệt hoặc tự sửa/bỏ qua điều kiện gate, gây hồi quy trên production (như làm hỏng bài protected). Lab chặn quyền này bằng hai lớp: `release()` yêu cầu cờ `approve=True` (do người vận hành truyền tường minh qua `--approve`), đồng thời kiểm tra `gate_report.json` phải là `ACCEPT` (`exit_code == 0`) và khớp chữ ký `tools.lock.verify` với `PREREG.json` đã khóa trước đó.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out so với val: CHƯA ĐO.
   - Khai báo dùng AI: Dùng trợ lý AI (Antigravity / Gemini) để hỗ trợ đọc hiểu hợp đồng lab, cài đặt 5 tệp trong `starter/` (`analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`), phân tích cụm lỗi `dev`, điền `submission/idea.json` và soạn thảo báo cáo. Mọi mã nguồn và bằng chứng đều được tự kiểm chứng lại bằng `run.py check CP0` đến `CP6`, `run.py submit-check`, `pytest` và `evaluate.py`.
