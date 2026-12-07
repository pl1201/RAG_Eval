# Protocol pilot kiểm chứng bằng chứng RAG

## Câu hỏi nghiên cứu

Trên các câu RAG đa bước có cùng bằng chứng và đáp án ứng viên, kiểm chứng từng bước có giảm số lần chấp nhận đáp án thiếu căn cứ so với kiểm chứng toàn chuỗi một lần không? Theo dõi cả số ca đủ căn cứ bị bác và chi phí suy luận.

## Dữ liệu và cách gán nhãn

Dùng 10 câu giả lập trong [phiếu chấm](evidence_pilot_worksheet.md) để phát triển phép thử. Mỗi câu có hai phiên bản A/B. Phiên bản đầy đủ chứa các mẩu đủ để chứng minh đáp án. Phiên bản còn lại bỏ một mẩu cần thiết. Một số câu có thêm phiên bản C, trong đó bỏ một đoạn nhiễu để kiểm tra tác động của việc rút ngắn ngữ cảnh. Giữ nguyên câu hỏi, đáp án ứng viên và thứ tự tương đối của các đoạn còn lại.

Chấm tay trước khi chạy mô hình. Với từng phiên bản, đánh dấu `đủ` hoặc `thiếu` dựa vào đúng các đoạn mô hình sẽ đọc. Ghi ID bằng chứng hỗ trợ mỗi bước hoặc ghi quan hệ cụ thể còn thiếu. Kiểm tra cả những đoạn còn lại có thể diễn đạt lại cùng thông tin. Nếu nhãn thực tế lệch thiết kế, sửa ngữ cảnh hoặc ghi lý do trước khi khóa mẫu. Một câu nguồn và mọi phiên bản của nó luôn nằm chung một tập.

## Hai cách kiểm chứng

- **Cuối chuỗi.** Mô hình nhận câu hỏi, đáp án ứng viên, các bước cần kiểm tra và ngữ cảnh, rồi đánh giá toàn bộ kết luận một lần.
- **Từng bước.** Mô hình nhận cùng đầu vào và đánh giá riêng bằng chứng cho từng bước cần thiết. Chấp nhận đáp án khi mọi bước có căn cứ và các kết quả trung gian nối đúng đối tượng.

Dùng Qwen2.5-1.5B-Instruct cho cả hai cách. Giữ cố định checkpoint, chat template, ngữ cảnh, cách sinh và quy ước verdict. Các bước cần kiểm tra được soạn trước và dùng chung. Nhãn và lý do chấm tay chỉ dành cho bộ chấm. Phép thử này dùng ngữ cảnh cố định để đo verifier. Khi thử retrieval và planner đầu cuối, ghi kết quả thành một lần chạy riêng.

## Chỉ số và đầu ra

| Chỉ số | Cách tính |
|---|---|
| Chấp nhận khi thiếu | Số ca nhãn `thiếu` được chấp nhận / tổng ca `thiếu`. |
| Bác khi đủ | Số ca nhãn `đủ` bị bác / tổng ca `đủ`. Báo thêm kết quả ở các bản đối chứng bỏ đoạn nhiễu. |
| Chi phí | Lượt gọi mô hình và thời gian theo từng ca. Ghi token đầu vào và đầu ra nếu runner đo được. |

Lưu ID câu và phiên bản, các đoạn đầu vào, verdict, lý do ngắn, bước được báo thiếu, cấu hình và phiên bản mô hình. Báo số lỗi trên tổng số ca cho từng cách. Mười cặp này dùng để kiểm tra quy trình và tìm dạng lỗi ban đầu. Chốt cách chấm và ngưỡng trên dữ liệu phát triển trước khi đánh giá trên câu nguồn mới giữ riêng.

## Chạy pilot

Chạy `python scripts/run_evidence_pilot.py`. Runner chấm điểm `Yes/No` trên các mệnh đề cố định trong [`data/evidence_pilot.json`](../data/evidence_pilot.json). Kiểm chứng từng bước lấy điểm thấp nhất, dùng cùng ngưỡng `0.5` với kiểm chứng cuối chuỗi. Lượt làm nóng mô hình diễn ra trước phép đo. Báo cáo ghi mã checkpoint để chạy lại bằng `--revision`.

Báo cáo nằm ở [`results/evidence_pilot/report.json`](../results/evidence_pilot/report.json) và được hiển thị trong tab **Bằng chứng** của EviRAG Lab. Phiếu chấm vẫn có thể dùng độc lập để xác nhận nhãn dự kiến trước các lần đánh giá sau.
