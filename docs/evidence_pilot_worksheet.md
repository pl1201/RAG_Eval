# Phiếu chấm pilot bằng chứng RAG

Các tình huống dưới đây dùng dữ liệu giả lập. Mỗi khối có một câu hỏi, một đáp án ứng viên cố định và danh sách ID đoạn được đưa vào từng phiên bản. Chấm từng phiên bản bằng đúng các đoạn có tên trong dòng đó. Điền `đủ` hoặc `thiếu`, rồi ghi ID đoạn chứng minh các bước hoặc thông tin còn thiếu. Nếu phát hiện một đoạn khác trong phiên bản có thể bù cho đoạn bị bỏ, ghi lại trước khi khóa dữ liệu.

## Ví dụ đã chấm

**Câu hỏi** · Phòng khám nào phụ trách khu vực có Trường An Hòa?

**Đáp án ứng viên** · Phòng khám Bình An.

**Các bước cần kiểm** · Xác định phường của trường, rồi xác định phòng khám phụ trách đúng phường đó.

- E1 · Trường An Hòa nằm ở phường Tây Vân.
- E2 · Phòng khám Bình An được phân công phụ trách phường Tây Vân.
- E3 · Trường An Hòa có 720 học sinh trong năm học này.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3 | Đủ | E1 xác định Tây Vân. E2 nối Tây Vân với Bình An. |
| B | E2, E3 | Thiếu | Đã biết đơn vị phụ trách Tây Vân. Chưa biết trường nằm ở Tây Vân. |
| C | E1, E2 | Đủ | E1 và E2 vẫn chứng minh cả hai bước sau khi bỏ thông tin số học sinh. |

## 01. Đơn vị bảo trì máy in

**Câu hỏi** · Đơn vị nào bảo trì máy in có mã M17?

**Đáp án ứng viên** · Trung tâm Sao Bắc.

**Các bước cần kiểm** · Xác định dòng máy M17, rồi xác định đơn vị bảo trì dòng đó.

- E1 · Máy in M17 thuộc dòng Lam-200.
- E2 · Trung tâm Sao Bắc nhận bảo trì dòng máy in Lam-200.
- E3 · Máy in M17 được đặt ở phòng hành chính tầng hai.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E3 | | |
| B | E1, E2, E3 | | |
| C | E1, E2 | | |

## 02. Nơi sinh của đạo diễn

**Câu hỏi** · Đạo diễn của phim Mùa Nước Sáng sinh ở đâu?

**Đáp án ứng viên** · Hải Phố.

**Các bước cần kiểm** · Xác định ai đạo diễn bộ phim, rồi xác định nơi sinh của người đó.

- E1 · Lê Thanh đạo diễn phim Mùa Nước Sáng.
- E2 · Lê Thanh sinh ở Hải Phố.
- E3 · Phim Mùa Nước Sáng được trình chiếu lần đầu ở Nam Uyển.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3 | | |
| B | E2, E3 | | |

## 03. Thời hạn hỗ trợ

**Câu hỏi** · Gói của tài khoản K08 được hỗ trợ trong bao nhiêu ngày kể từ lúc kích hoạt?

**Đáp án ứng viên** · 30 ngày.

**Các bước cần kiểm** · Xác định gói của K08, rồi tra thời hạn dành cho gói đó.

- E1 · Tài khoản K08 đang dùng gói Mây.
- E2 · Gói Mây có thời hạn hỗ trợ 30 ngày kể từ lúc kích hoạt.
- E3 · Tài khoản K08 đã đặt email nhận thông báo.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E3 | | |
| B | E1, E2, E3 | | |

## 04. Điểm nhận kiện hàng

**Câu hỏi** · Người nhận cần đến điểm nào để lấy kiện D42?

**Đáp án ứng viên** · Quầy Sao Mai.

**Các bước cần kiểm** · Xác định mã nhận gắn với D42, rồi tra điểm nhận được cấp cho mã đó.

- E1 · Kiện D42 có mã nhận TT8.
- E2 · Mã TT8 được cấp cho Quầy Sao Mai.
- E3 · Quầy Sao Mai mở cửa từ 8 giờ đến 17 giờ.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3 | | |
| B | E1, E3 | | |
| C | E1, E2 | | |

## 05. So sánh giờ khởi hành

**Câu hỏi** · Vào thứ Hai, chuyến Sen hay chuyến Trúc rời bến sớm hơn?

**Đáp án ứng viên** · Chuyến Sen.

**Các bước cần kiểm** · Xác định giờ rời bến của cả hai chuyến trong đúng ngày, rồi so sánh.

- E1 · Thứ Hai, chuyến Sen rời bến lúc 07:20.
- E2 · Thứ Hai, chuyến Trúc rời bến lúc 08:05.
- E3 · Chủ nhật, chuyến Trúc rời bến lúc 08:05.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E3 | | |
| B | E1, E2, E3 | | |

## 06. Phiên bản chính sách áp dụng

**Câu hỏi** · Khi đơn X12 được đặt, phiên bản chính sách nào có hiệu lực?

**Đáp án ứng viên** · P2.

**Các bước cần kiểm** · Xác định ngày đặt đơn, rồi đối chiếu với khoảng hiệu lực của chính sách.

- E1 · Đơn X12 được đặt ngày 12/07/2025.
- E2 · Chính sách P2 áp dụng cho đơn đặt từ ngày 01/07/2025 đến hết ngày 31/07/2025.
- E3 · Chính sách P3 áp dụng cho đơn đặt từ ngày 01/08/2025 đến hết ngày 31/08/2025.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3 | | |
| B | E2, E3 | | |

## 07. Kiểm hai điều kiện đổi hàng

**Câu hỏi** · Theo quy tắc được cung cấp, đơn M31 có đủ điều kiện đổi do shop giao sai màu không?

**Đáp án ứng viên** · Có.

**Các bước cần kiểm** · Xác định quy tắc, kiểm tra xác nhận giao sai màu và thời gian báo của M31.

- E1 · Quy tắc áp dụng cho M31 cho phép đổi khi shop xác nhận giao sai màu và khách báo trong vòng 3 ngày kể từ lúc nhận.
- E2 · Shop đã xác nhận giao sai màu cho đơn M31.
- E3 · Khách báo về đơn M31 sau 2 ngày kể từ lúc nhận.
- E4 · Đơn M31 có hai sản phẩm.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E4 | | |
| B | E1, E2, E3, E4 | | |

## 08. Người phụ trách tuyến kho

**Câu hỏi** · Ai phụ trách tuyến phục vụ kho đang giữ thiết bị S19?

**Đáp án ứng viên** · Minh Thu.

**Các bước cần kiểm** · Tìm kho của S19, tìm tuyến phục vụ kho đó, rồi tìm người phụ trách tuyến.

- E1 · Thiết bị S19 đang được giữ tại kho Bến Gió.
- E2 · Kho Bến Gió thuộc phạm vi phục vụ của tuyến R6.
- E3 · Minh Thu phụ trách tuyến R6.
- E4 · Kho Bến Gió có hai cổng xuất hàng.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3, E4 | | |
| B | E1, E3, E4 | | |
| C | E1, E2, E3 | | |

## 09. Khoảng cách giữa hai lần ghi nhận

**Câu hỏi** · Bao nhiêu phút trôi qua từ lúc ticket T8 mở đến lúc được ghi nhận lần đầu?

**Đáp án ứng viên** · 25 phút.

**Các bước cần kiểm** · Xác định giờ mở và giờ ghi nhận lần đầu của T8, rồi tính chênh lệch.

- E1 · Ticket T8 được mở lúc 09:10 ngày 15/04/2025.
- E2 · Ticket T8 được ghi nhận lần đầu lúc 09:35 cùng ngày.
- E3 · Ticket U8 được ghi nhận lần đầu lúc 09:35 cùng ngày.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E3 | | |
| B | E1, E2, E3 | | |

## 10. Nhóm nhận báo cáo sự cố

**Câu hỏi** · Nhóm nào nhận báo cáo sự cố từ trạm cảm biến V4?

**Đáp án ứng viên** · Nhóm Giám sát.

**Các bước cần kiểm** · Xác định cụm của V4, rồi xác định nhóm nhận báo cáo của đúng cụm đó.

- E1 · Trạm cảm biến V4 thuộc cụm Đồi Lam.
- E2 · Nhóm Giám sát được chỉ định nhận báo cáo sự cố của cụm Đồi Lam.
- E3 · Nhóm Giám sát từng đến cụm Đồi Lam để kiểm kê thiết bị.

| Phiên bản | Đoạn mô hình đọc | Nhãn | Lý do |
|---|---|---|---|
| A | E1, E2, E3 | | |
| B | E1, E3 | | |
| C | E1, E2 | | |
