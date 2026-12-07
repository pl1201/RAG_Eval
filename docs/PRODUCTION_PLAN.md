# Kế hoạch đưa EviRAG-SLM từ nghiên cứu sang sản phẩm

Trạng thái tài liệu: bản nháp để bạn quyết định. Các con số mục tiêu (SLO, ngưỡng chất lượng) là **đề xuất ban đầu**, phải chốt cùng người dùng/chủ sản phẩm ở Giai đoạn 0. Thời gian là **ước lượng** cho nhóm 1–2 kỹ sư, chưa tính chờ duyệt pháp lý/mua sắm GPU.

---

## 1. Điểm xuất phát: đã biết gì, chưa biết gì

Dữ liệu từ các lần chạy hiện có (Qwen2.5-1.5B, VIMQA tiếng Việt N=100, HotpotQA tiếng Anh N=50):

| Đã có bằng chứng | Chưa có bằng chứng |
|---|---|
| Truy hồi giúp mạnh: F1 span 0.16 → 0.57 (VIMQA) | EviRAG hơn RAG một bước (span: 0.558 vs 0.572, khoảng tin cậy chứa 0) |
| Kiểm chứng giúp RAG đa bước: +0.080 F1, CI95 [+0.024, +0.142] | Độ tin cậy của EviRAG phân biệt được đúng/sai (AUROC 0.52 ≈ ngẫu nhiên) |
| Pipeline chạy end-to-end, trace đầy đủ, web kiểm tra | Chuỗi nhiều bước thực sự giúp ích với mô hình 1.5B |
| Planner không lỗi định dạng (0/170) | Hiệu quả trên dữ liệu miền thật của bạn (chưa có) |

Phân tích phụ (sau khi có kết quả, nên coi là **gợi ý**, n nhỏ):

1. Ba ablation (bỏ NLI / grounding / retry) đều cho F1 0.590–0.605, **không đổi** so với 0.598. Từng thành phần kiểm chứng riêng lẻ chưa có đóng góp đo được ở tiếng Việt.
2. Trên 43/100 câu mà **không bước nào qua kiểm chứng**, EviRAG rơi về truy hồi bằng câu hỏi gốc (giống RAG một bước) và đạt F1 0.642. Trên 57 câu còn lại (có ≥1 bước đạt): EviRAG 0.564, RAG một bước 0.595, RAG đa bước 0.562. Tức phần cải thiện so với RAG đa bước nhiều khả năng đến từ **tránh chuỗi suy luận hỏng**, chưa phải từ suy luận nhiều bước tốt hơn.
3. 86/178 bước bị loại vì đáp án không nằm trong câu được trích, nhưng số bước lỗi gần như bằng nhau giữa câu đúng và sai: tín hiệu kiểm chứng hiện **chưa mang thông tin**.
4. Nhóm câu có/không bị méo bởi nhãn lệch (VIMQA dev: 243/300 là "đúng"; luôn trả "đúng" đạt F1 0.778 trên nhóm này).

**Hệ quả cho kế hoạch:** chưa nên cam kết kiến trúc EviRAG đa bước. Kế hoạch dưới đây coi **"RAG một bước mạnh + từ chối trả lời được hiệu chỉnh"** là phương án cơ sở (A), và EviRAG đa bước là phương án thử nghiệm (B) phải thắng A một cách có ý nghĩa thống kê trước khi được đưa vào sản phẩm (Cổng G2).

## 2. Định nghĩa "sẵn sàng production"

Sản phẩm đạt khi thỏa **cả năm nhóm** sau (ngưỡng cụ thể chốt ở G0):

| Nhóm | Tiêu chí đề xuất |
|---|---|
| Chất lượng | Độ chính xác trên câu **đã trả lời** ≥ X% tại coverage ≥ Y% (do bạn chọn theo rủi ro nghiệp vụ); tỉ lệ câu trả lời không có căn cứ trong tài liệu ≤ Z% |
| Tin cậy | Hệ thống **từ chối đúng** khi tài liệu không có đáp án; độ tin cậy được hiệu chỉnh (ECE thấp, AUROC ≥ 0.80 là mục tiêu khởi điểm) |
| Hiệu năng | p95 độ trễ ≤ T giây; thông lượng đạt tải dự kiến; chi phí/câu hỏi trong ngân sách |
| An toàn & pháp lý | Kiểm soát truy cập theo tài liệu; chống prompt injection; không rò dữ liệu nhạy cảm; giấy phép dữ liệu/mô hình rõ ràng (VIMQA/ViHERMES là phi thương mại: **không** dùng huấn luyện/đóng gói sản phẩm thương mại) |
| Vận hành | Theo dõi chất lượng/độ trễ, cảnh báo, rollback, quy trình sự cố, đánh giá định kỳ |

## 3. Kiến trúc đích

```mermaid
flowchart LR
  subgraph Ingest[Nạp tài liệu - offline]
    D[Tài liệu PDF/DOCX/HTML] --> P[Parse + làm sạch]
    P --> C[Chia đoạn + metadata + ACL]
    C --> E[Embedding]
    E --> V[(Vector DB + chỉ mục BM25)]
  end
  subgraph Serve[Phục vụ truy vấn - online]
    U[Người dùng] --> G[API gateway: auth, rate limit]
    G --> Q[Query service]
    Q --> R[Truy hồi lai + rerank]
    R --> V
    Q --> L[LLM serving: vLLM / llama.cpp]
    Q --> X[Kiểm chứng + hiệu chỉnh độ tin cậy]
    X --> A{Đủ tin cậy?}
    A -->|có| O[Trả lời + trích dẫn]
    A -->|không| N[Từ chối: không đủ thông tin]
  end
  O --> F[Phản hồi người dùng]
  N --> F
  F --> M[(Log + trace + feedback)]
  M --> EV[Đánh giá liên tục + CI regression]
  EV --> Q
```

**Tận dụng được từ repo hiện tại:** schema trace (plan/hop/verify), bộ chỉ số, quy trình chạy + bootstrap, web "EviRAG Lab" (dùng làm công cụ đánh giá nội bộ), cấu hình `language: vi`.
**Phải viết lại:** `llm.py` (HuggingFace `generate` tuần tự → client vLLM/llama.cpp có batch, streaming), `retriever.py` (BM25 trong bộ nhớ → vector DB + lai + rerank), `server/app.py` (khóa tuần tự một GPU → dịch vụ bất đồng bộ, auth, hàng đợi), nạp tài liệu (chưa có).

## 4. Lộ trình theo giai đoạn

| GĐ | Nội dung | Thời gian ước lượng | Cổng ra |
|---|---|---|---|
| 0 | Chốt phạm vi + dữ liệu miền + bộ đánh giá vàng | 1–2 tuần | G0 |
| 1 | Nền đánh giá tin cậy + CI | 2–3 tuần | G1 |
| 2 | Nâng chất lượng lõi + **quyết định kiến trúc A hay B** | 4–6 tuần | G2 |
| 3 | Kỹ thuật production (nạp tài liệu, phục vụ, bảo mật, quan sát) | 4–6 tuần | G3 |
| 4 | Thử nghiệm thực tế (shadow + pilot) | 3–4 tuần | G4 |
| 5 | Ra mắt theo đợt + vận hành | liên tục | – |
| 6 | Cải tiến (tinh chỉnh mô hình, học từ phản hồi) | tuỳ chọn | – |

Tổng ước lượng đến G4: khoảng **4–5 tháng** với 1 kỹ sư ML + 1 kỹ sư backend + chuyên gia miền bán thời gian để gán nhãn. GĐ3 có thể chạy song song một phần với GĐ2 sau khi chốt phương án phục vụ.

### Giai đoạn 0: Chốt phạm vi và dữ liệu miền (cổng G0)

Đây là giai đoạn quan trọng nhất và chỉ bạn làm được. Không có nó, mọi tinh chỉnh sau đều tối ưu cho benchmark chứ không cho sản phẩm.

- Xác định: người dùng là ai, họ hỏi gì, sai thì hậu quả gì (tra cứu nội bộ khác hẳn y tế/pháp lý).
- Thu **200–500 tài liệu thật** đại diện (có quyền sử dụng) và viết/thu **200–300 câu hỏi** kèm đáp án và đoạn bằng chứng chuẩn.
  - ≥ 30% cần ghép nhiều tài liệu (multi-hop), ≥ 15% **không có đáp án** trong kho (để thử từ chối), phủ đủ các loại tài liệu/độ dài.
  - Tách cố định **dev (60%)** để chỉnh, **test (40%)** chỉ nhìn ở G2 và G4. Hai nhà gán nhãn độc lập cho ≥ 20% số câu để đo độ đồng thuận.
- Chốt ràng buộc: triển khai tại chỗ hay đám mây, GPU có sẵn, ngân sách mỗi câu hỏi, yêu cầu bảo mật/quyền truy cập, giấy phép.
- Chốt ngưỡng X/Y/Z/T ở mục 2.

**Cổng G0:** có PRD ngắn được duyệt, bộ đánh giá miền, ngưỡng thành công bằng số.

### Giai đoạn 1: Nền đánh giá tin cậy (cổng G1)

Mọi con số hiện tại chưa nên dùng để ra quyết định cho đến khi xong giai đoạn này.

- **Kiểm tra chỉ số:** so EM/F1/SP với script chính thức trên cùng dự đoán (tiếng Anh) và test chuẩn hoá tiếng Việt (NFC, đúng/không); kiểm tra dữ liệu (gold title có trong kho, chỉ số câu hợp lệ, title trùng khác nội dung).
- **Đo lỗi ngầm:** ghi và báo cáo tỉ lệ lỗi phân tích đầu ra SLM (planner, extract), số lần rơi về đường dự phòng, tỉ lệ bước bị loại theo từng lý do.
- **Kiểm thử pipeline** bằng LLM giả lập cho các bất biến: bước lỗi thì dừng; bằng chứng chưa kiểm chứng không vào câu trả lời cuối; số retry đúng; không lặp câu hỏi con.
- **Thống kê:** N ≥ 500 trên VIMQA (dev), thêm UIT-ViQuAD 2.0 cho phép thử từ chối, 3 seed/mẫu, bootstrap cặp; **báo cáo riêng** nhóm có/không (có baseline đa số).
- **Chống nhiễm bẩn:** kiểm tra mô hình đã gặp benchmark chưa (so điểm trên bộ miền vs benchmark công khai).
- **Hạ tầng CI:** mọi thay đổi chạy lại bộ test + tập đánh giá cố định; lưu cấu hình + phiên bản mã + kết quả mỗi lần chạy; chặn merge nếu chỉ số tụt vượt ngưỡng.

**Cổng G1:** chạy lại hai lần cho cùng kết quả; không còn lệch giữa chỉ số của ta và chỉ số chính thức; báo cáo lỗi ngầm đã đọc và xử lý.

### Giai đoạn 2: Nâng chất lượng lõi và chọn kiến trúc (cổng G2)

Mỗi hạng mục có **kết quả đo trên tập dev miền** trước và sau; thay đổi nào không cải thiện thì không giữ.

| Hạng mục | Việc làm | Đo bằng |
|---|---|---|
| 2a Truy hồi | Tách từ tiếng Việt; thử embedding đa ngôn ngữ/tiếng Việt; truy hồi lai BM25 + dense (hợp nhất xếp hạng); reranker; thử cách chia đoạn | recall@k, nDCG, title recall của đoạn gold |
| 2b Mô hình | So 1.5B / 3B / 7B và các mô hình có tiếng Việt tốt hơn (cần đo, chưa kiểm chứng), có lượng tử hoá | F1 span, chi phí/câu, độ trễ; vẽ đường chất lượng–chi phí |
| 2c Bộ kiểm chứng | Bộ kiểm chứng **độc lập** (NLI cross-encoder đa ngôn ngữ, hoặc mô hình lớn chỉ gọi khi độ tin cậy thấp); sửa grounding (khớp mờ/ngữ nghĩa thay vì chuỗi con, chọn câu bằng chứng tốt hơn); tập nhãn (bằng chứng, đáp án, đúng/sai) | Độ chính xác/AUROC của bộ kiểm chứng **riêng**, rồi AUROC ở cấp hệ thống |
| 2d Hiệu chỉnh + từ chối | Isotonic/Platt trên dev; chọn ngưỡng theo mục tiêu rủi ro; câu "không đủ thông tin" | ECE, đường coverage–risk, tỉ lệ từ chối đúng trên câu không có đáp án |
| 2e Suy luận nhiều bước | Planner có ví dụ mẫu, viết lại truy vấn bằng thực thể bắc cầu, quay lui khi bước sau lỗi; hoặc **bỏ** nhiều bước nếu không thắng một bước | So A và B (dưới) |
| 2f (tuỳ chọn) | Tinh chỉnh LoRA/chưng cất cho planner và verifier bằng **dữ liệu của bạn** (kiểm tra giấy phép mô hình giáo viên) | F1, AUROC, trên test miền |

**Cổng G2 (quyết định kiến trúc):** so trên **tập test miền**, một lần duy nhất:
- (A) RAG một bước tốt nhất + từ chối đã hiệu chỉnh.
- (B) EviRAG đa bước tốt nhất.

Chọn B **chỉ khi** B hơn A có ý nghĩa thống kê (khoảng tin cậy bootstrap cặp không chứa 0) ở cùng coverage và chi phí chấp nhận được. Nếu không, **chọn A để ra sản phẩm**, giữ B như chế độ "phân tích sâu" tuỳ chọn cho câu hỏi phức tạp. Đây vẫn là kết quả nghiên cứu hợp lệ.
Đồng thời phải đạt các ngưỡng chất lượng/tin cậy đã chốt ở G0; nếu chưa đạt thì lặp lại 2a–2d hoặc đổi mô hình lớn hơn trước khi sang GĐ3.

### Giai đoạn 3: Kỹ thuật production (cổng G3)

| Mảng | Việc làm |
|---|---|
| Nạp tài liệu | Bộ đọc PDF/DOCX/HTML (có OCR nếu tài liệu quét), làm sạch, chia đoạn, khử trùng, metadata, **quyền truy cập theo tài liệu**, cập nhật tăng dần và phiên bản chỉ mục |
| Lưu trữ | Vector DB + chỉ mục từ khoá; sao lưu; di chuyển chỉ mục khi đổi embedding |
| Phục vụ mô hình | vLLM hoặc llama.cpp (batch, streaming, lượng tử hoá); ngân sách độ trễ cho từng bước; gộp bước/thoát sớm để giảm số lời gọi (hiện EviRAG tốn 7 lời gọi/câu) |
| API | Dịch vụ bất đồng bộ, xác thực, phân quyền, giới hạn tốc độ, hàng đợi, cache (embedding + truy vấn), phiên bản API |
| An toàn | Coi nội dung truy hồi là **dữ liệu, không phải lệnh** (chống prompt injection); kiểm tra đầu ra bắt buộc có trích dẫn; che thông tin cá nhân trong log; lọc đầu vào |
| Quan sát | Trace theo yêu cầu (tái dùng schema plan/hop/verify), chỉ số: độ trễ, token, tỉ lệ từ chối, tỉ lệ bước lỗi, lỗi phân tích; bảng điều khiển + cảnh báo |
| Giao diện người dùng | Giao diện đơn giản: câu trả lời + trích dẫn có liên kết tới đoạn gốc + trạng thái "không đủ thông tin" + nút phản hồi đúng/sai. Web "EviRAG Lab" giữ làm công cụ nội bộ |
| Triển khai | Docker/compose hoặc K8s, cấu hình theo môi trường, CI/CD, canary, rollback |
| Kiểm thử | Kiểm thử tải, kiểm thử chịu lỗi (mô hình/CSDL chậm, tài liệu hỏng), rà soát bảo mật |

**Cổng G3:** đạt mục tiêu p95 dưới tải dự kiến; qua rà soát bảo mật; có runbook (xử lý sự cố, rollback); chất lượng trên tập test không tụt so với G2 khi chạy qua dịch vụ thật.

### Giai đoạn 4: Thử nghiệm thực tế (cổng G4)

1. **Shadow mode:** hệ thống chạy song song, chưa hiển thị cho người dùng; so với câu trả lời của chuyên gia/quy trình hiện tại.
2. **Pilot nhóm nhỏ:** người dùng thật, bắt buộc có phản hồi; mẫu ngẫu nhiên được người thật chấm hằng tuần.
3. Theo dõi: chất lượng thật, tỉ lệ từ chối, độ trễ, chi phí, loại câu hỏi mới ngoài tập đánh giá. Đưa các câu sai vào tập đánh giá (vòng phản hồi).

**Cổng G4:** đạt SLO liên tiếp ≥ 2 tuần, không sự cố nghiêm trọng, người dùng pilot chấp nhận, chất lượng thật không lệch quá ngưỡng so với đánh giá offline.

### Giai đoạn 5–6: Ra mắt và cải tiến

- Ra mắt theo đợt (theo nhóm người dùng/phần trăm lưu lượng), có nút tắt khẩn (quay về từ chối/nhân viên).
- Vận hành: SLO và cảnh báo, lịch đánh giá lại hằng tháng bằng mẫu mới, quy trình cập nhật mô hình/chỉ mục có kiểm thử hồi quy, theo dõi trôi dạt dữ liệu, kiểm soát chi phí.
- Cải tiến: tinh chỉnh mô hình bằng dữ liệu phản hồi, chưng cất để giảm chi phí, mở rộng miền/ngôn ngữ.

## 5. Rủi ro chính

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Mô hình nhỏ yếu ở tiếng Việt, không đạt ngưỡng chất lượng | Cao | Đo sớm ở 2b; sẵn sàng dùng 7B hoặc mô hình tiếng Việt chuyên biệt; kiến trúc A đơn giản |
| EviRAG đa bước không thắng RAG một bước | Cao (hiện chưa chứng minh) | Cổng G2 bắt buộc; không đầu tư kỹ thuật cho B trước G2 |
| Bộ kiểm chứng không phân biệt được đúng/sai | Cao (AUROC 0.52 hiện nay) | Bộ kiểm chứng độc lập + tập nhãn riêng ở 2c; thay bằng quy tắc dựa trên điểm truy hồi nếu cần |
| Dữ liệu miền thiếu/chất lượng nhãn kém | Cao | G0 là cổng bắt buộc; đo độ đồng thuận người gán nhãn |
| Prompt injection từ tài liệu | Trung bình–cao | Xử lý ở GĐ3; thử bằng tài liệu độc hại trong kiểm thử bảo mật |
| Giấy phép dữ liệu phi thương mại | Trung bình | Chỉ dùng VIMQA/ViHERMES cho nghiên cứu/đánh giá; sản phẩm dùng dữ liệu của bạn |
| Chi phí/độ trễ (7 lời gọi mỗi câu) | Trung bình | Ngân sách độ trễ, gộp bước, vLLM, gọi bộ kiểm chứng đắt chỉ khi cần |
| Mô hình/tài liệu thay đổi làm tụt chất lượng | Trung bình | CI hồi quy + đánh giá định kỳ |

## 6. Công việc cụ thể cho 2 tuần tới (khởi động, chưa cần GĐ0 xong)

Những việc không phụ thuộc quyết định miền, làm ngay trong repo hiện tại:

1. Thêm test: so chỉ số với script chính thức; kiểm tra tính toàn vẹn dữ liệu (gold title, chỉ số câu); bất biến pipeline với LLM giả; báo cáo tỉ lệ lỗi phân tích và lý do bước bị loại vào `summary`.
2. Báo cáo riêng nhóm có/không kèm baseline đa số ("luôn đúng"); thêm chỉ số trên câu trích đoạn làm chỉ số chính.
3. Chạy VIMQA N=500+ và UIT-ViQuAD 2.0 (chuyển sang schema, thêm trường `answerable`, đo tỉ lệ từ chối đúng).
4. Chạy Qwen2.5-3B/7B trên VIMQA để biết mô hình có phải điểm nghẽn.
5. Phân tích 50 trace sai, gán nhãn lỗi E1–E5; tách riêng lỗi grounding để quyết định sửa bộ kiểm chứng.
6. Thử bộ truy hồi lai + reranker trên VIMQA; so recall với BM25 hiện tại.
7. Chuẩn bị mẫu bộ đánh giá miền (biểu mẫu, hướng dẫn gán nhãn) để G0 chạy ngay khi có tài liệu.

## 7. Cần bạn quyết định (chặn G0)

1. Sản phẩm dành cho miền nào, người dùng nào, và sai thì rủi ro ra sao?
2. Có tài liệu thật và quyền sử dụng chưa? Ai gán nhãn câu hỏi/đáp án chuẩn?
3. Triển khai tại chỗ hay đám mây? GPU có sẵn là gì, ngân sách mỗi câu hỏi?
4. Yêu cầu bảo mật/quyền truy cập theo người dùng hoặc theo tài liệu?
5. Mức chấp nhận: thà từ chối nhiều hơn (an toàn) hay trả lời nhiều hơn (tiện)?

---

## 8. Danh sách nghiệm thu (checklist) khi ra mắt

- [ ] Tập test miền chỉ nhìn ở G2 và G4, kết quả đạt ngưỡng đã chốt ở G0
- [ ] So sánh A và B có khoảng tin cậy; kiến trúc chọn có biện minh bằng số liệu
- [ ] Độ tin cậy đã hiệu chỉnh, ngưỡng từ chối chọn theo mục tiêu rủi ro
- [ ] Mọi câu trả lời có trích dẫn kiểm tra được tới đoạn gốc
- [ ] Kiểm thử tải, bảo mật (kể cả prompt injection), chịu lỗi đạt
- [ ] Quan sát, cảnh báo, runbook, quy trình rollback sẵn sàng
- [ ] CI hồi quy chặn thay đổi làm tụt chất lượng
- [ ] Giấy phép dữ liệu/mô hình và quy định riêng tư đã rà soát
- [ ] Vòng phản hồi người dùng → tập đánh giá hoạt động
