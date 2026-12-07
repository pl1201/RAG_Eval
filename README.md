# EviRAG-SLM

**Phát triển cơ chế suy luận và kiểm chứng bằng chứng nhằm nâng cao độ tin cậy của hệ thống RAG đa bước sử dụng mô hình ngôn ngữ nhỏ**

> Trạng thái: **v0 – baseline đơn giản đã chạy được end-to-end** (HotpotQA, 50 câu, Qwen2.5-1.5B-Instruct, BM25).
> Mọi con số trong README này là kết quả thật của lần chạy v0; xem mục [Kết quả v0](#6-kết-quả-v0) và mục [Hạn chế](#8-hạn-chế-đã-biết-của-v0).

---

## 1. Đặt vấn đề

RAG đa bước (multi-hop RAG) trả lời các câu hỏi cần nối nhiều mẩu thông tin, ví dụ:
*"Trường nơi tổ chức Wilmslow Show được xếp hạng là gì?"* → cần (1) tìm trường, (2) tìm xếp hạng của trường đó.

Khi dùng **mô hình ngôn ngữ nhỏ (SLM, ≤ 3B tham số)** – chạy được trên GPU 8 GB/CPU, riêng tư, rẻ – độ tin cậy giảm mạnh vì:

| # | Dạng lỗi | Biểu hiện |
|---|----------|-----------|
| E1 | **Phân rã sai** | Câu hỏi con hỏi sai thứ, hoặc lặp lại câu hỏi cũ |
| E2 | **Truy hồi trượt** | Đoạn cần thiết không nằm trong top-k của bước đó |
| E3 | **Ảo giác trung gian** | SLM "trả lời" câu hỏi con mà bằng chứng không hề nói vậy |
| E4 | **Lan truyền lỗi** | Đáp án sai ở bước 1 được dùng làm đầu vào cho bước 2, 3 → kết luận sai nhưng rất tự tin |
| E5 | **Tự tin sai** | Xác suất token cao dù sai → không thể dùng để từ chối trả lời |

Hệ thống RAG thông thường (kể cả đa bước) **không kiểm tra** từng bước có thực sự được bằng chứng ủng hộ hay không.

## 2. Câu hỏi nghiên cứu & giả thuyết

- **RQ1** – Kiểm chứng bằng chứng *theo từng bước suy luận* có tăng độ chính xác/độ trung thực (faithfulness) của RAG đa bước dùng SLM so với RAG đa bước không kiểm chứng?
- **RQ2** – Có thể dùng *chính SLM* làm bộ kiểm chứng (entailment bằng P(Yes)) hiệu quả đến đâu, so với bộ kiểm chứng riêng (NLI cross-encoder) hay LLM lớn?
- **RQ3** – Tín hiệu kiểm chứng có dự đoán tốt đúng/sai (AUROC, AURC) hơn xác suất token không → cho phép *từ chối trả lời có chọn lọc* (selective prediction)?
- **RQ4** – Cơ chế *thử lại có định hướng* (reformulate + mở rộng truy hồi khi bước không qua kiểm chứng) cứu được bao nhiêu % bước lỗi, với chi phí bao nhiêu lời gọi mô hình?

Giả thuyết: (H1) kiểm chứng giảm E3/E4 → tăng SP-F1 và giảm tỉ lệ ảo giác; (H2) độ tin cậy cấp chuỗi (từ các bước đã kiểm chứng) có AUROC cao hơn xác suất token; (H3) retry tăng F1 với chi phí ≤ ~1.5× số lời gọi.

## 3. Phương pháp đề xuất: EviRAG-SLM

```
                    ┌────────────────────── lặp tối đa max_hops bước ──────────────────────┐
 Câu hỏi Q ──► [1] PLAN ──► sub-question q_h ──► [2] RETRIEVE (BM25, top-k)
                 ▲                                      │
                 │                                      ▼
                 │                          [3] EXTRACT: SLM chọn số câu bằng chứng
                 │                              + trả lời ngắn a_h (định dạng dòng)
                 │                                      │
                 │                                      ▼
                 │              [4] VERIFY  (a) grounding: a_h phải nằm trong các câu được trích
                 │                          (b) entailment: P(Yes | bằng chứng ⊨ "q_h → a_h")
                 │                                      │
                 │                 pass ──► thêm (q_h,a_h) vào "facts đã kiểm chứng"
                 │                 fail ──► [5] RETRY: truy vấn Q+q_h, mở rộng top-k ×2
                 │                          vẫn fail ──► DỪNG chuỗi (không lan truyền lỗi)
                 └──────────────────────────────────────┘
                    └───────────────────────────────────────────────────────────────────────┘
 [6] ANSWER: chỉ dùng bằng chứng + facts đã qua kiểm chứng
 [7] CHAIN CONFIDENCE: trung bình hình học {conf_h} ∪ {P(Yes | toàn bộ bằng chứng ⊨ "Q → A")}
 [8] (tuỳ chọn) ABSTAIN nếu conf < τ_abstain
```

Điểm thiết kế chính:

1. **Trích dẫn bằng số câu, không bằng văn bản tự do.** Mỗi câu trong đoạn được đánh số toàn cục; SLM chỉ cần xuất `Evidence: 2, 5`. Bằng chứng có cấu trúc `(title, sent_idx)` → so thẳng với *supporting facts* của HotpotQA để đo SP-F1, và không thể bịa trích dẫn.
2. **Hai lớp kiểm chứng bổ trợ.** Grounding từ vựng (rẻ, chính xác cao, nhưng chỉ bắt lỗi "đáp án không có trong bằng chứng") + entailment bằng P(Yes) (bắt lỗi "đáp án có mặt nhưng bằng chứng không nói vậy"). Điểm P(Yes) liên tục nên dùng được cho hiệu chỉnh độ tin cậy, không chỉ là cổng nhị phân.
3. **Dừng thay vì lan truyền.** Bước không qua kiểm chứng (sau retry) làm dừng chuỗi; câu trả lời cuối chỉ dựa vào bằng chứng đã qua kiểm chứng; độ tin cậy cuối bị kéo xuống bởi mắt xích yếu nhất (trung bình hình học).
4. **So sánh sạch (controlled).** `iter_rag` và `evi_rag` dùng *cùng một lớp mã* (`MultiHopRAG`), chỉ khác cờ `verify` → chênh lệch kết quả quy được cho khâu kiểm chứng.

## 4. Thiết kế thực nghiệm

**Dữ liệu.** HotpotQA *distractor* (validation), lấy mẫu có seed, chỉ `bridge` + `comparison`. Kho truy hồi **gộp chung** mọi đoạn của N câu (≈10·N đoạn, khử trùng theo title) → truy hồi phải tìm đúng đoạn giữa nhiều đoạn gây nhiễu (khó hơn thiết lập distractor gốc). Có sẵn nhãn *supporting facts* để đo bằng chứng.

**Mô hình.** `Qwen/Qwen2.5-1.5B-Instruct` (fp16, greedy). Đổi bằng `model:` trong config (thử `Qwen2.5-3B-Instruct`, `Llama-3.2-1B/3B`, `Phi-3.5-mini`).

**Hệ thống so sánh.**

| Tên | Mô tả |
|-----|-------|
| `no_retrieval` | Closed-book – cận dưới |
| `single_rag` | Truy hồi 1 lần bằng câu hỏi gốc, trả lời |
| `iter_rag` | Đa bước (plan→retrieve→extract), **không kiểm chứng** – baseline mạnh |
| `evi_rag` | **Đề xuất**: iter_rag + kiểm chứng + retry + độ tin cậy chuỗi |
| `evi_no_nli`, `evi_no_ground`, `evi_no_retry` | Ablation (khai báo trong `variants` của config) |

**Chỉ số.**

| Nhóm | Chỉ số | Ý nghĩa |
|------|--------|---------|
| Đúng | EM, F1 | Chuẩn HotpotQA |
| Bằng chứng | SP-P/R/F1, TitleRecall | Câu được trích có khớp supporting facts không; đoạn gold có được truy hồi không |
| Trung thực | AnsInCtx | Câu trả lời xuất hiện trong ngữ cảnh mô hình *dùng* (proxy ảo giác; thấp = nhiều bịa) |
| Tin cậy | AUROC(conf), AURC↓, F1@coverage | Độ tin cậy có phân biệt được đúng/sai; chất lượng khi từ chối câu kém tin cậy |
| Chi phí | Calls/q, Sec/q | Số lời gọi SLM và thời gian mỗi câu |

`conf` = độ tin cậy dựa trên kiểm chứng (evi_rag) hoặc xác suất token (các hệ khác); `conf_tok` = xác suất token cho *mọi* hệ → so sánh công bằng "kiểm chứng vs xác suất token" ngay trong cùng một lần chạy.

## 5. Chạy thử

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1   # tạo .venv + torch CUDA (cu128) + requirements
.\.venv\Scripts\Activate.ps1                        # kích hoạt (các lệnh dưới đây dùng python của .venv)
python scripts/prepare_data.py --n 50 --seed 42     # -> data/hotpot_dev_50.jsonl
python -m pytest tests -q                           # test không cần GPU/mô hình
python scripts/run_eval.py --limit 5 --run-name smoke   # chạy nhanh 5 câu
python scripts/run_eval.py                          # chạy đủ theo configs/simple.yaml
python scripts/run_eval.py --methods evi_no_nli evi_no_ground evi_no_retry --run-name simple_v0   # ablation (chạy tiếp, có resume)
```

### Giao diện web (EviRAG Lab)

React + Vite (frontend) và FastAPI (backend, nạp SLM một lần, dùng chung cho mọi yêu cầu).

Sau khi clone repo, chạy `python scripts/prepare_data.py --n 50 --seed 42` trước khi khởi động web ở cấu hình mặc định. Chạy bộ đánh giá để tạo lại biểu đồ và trace từng câu. Báo cáo pilot bằng chứng dùng dữ liệu giả lập có sẵn trong repo.

```powershell
cd web; npm install; npm run build; cd ..          # build frontend một lần
python -m uvicorn server.app:app --port 8000        # mở http://127.0.0.1:8000
# phát triển giao diện (hot reload): chạy uvicorn như trên, rồi `cd web; npm run dev` -> http://localhost:5173
```

Ba màn hình:

| Màn hình | Dùng để |
|----------|---------|
| **Thử nghiệm** | Gõ câu hỏi hoặc chọn từ HotpotQA, hoặc dán đoạn văn riêng làm kho ngữ cảnh; chọn phương pháp + tham số (top-k, hops, retries, τ, bật/tắt grounding/NLI); xem các phương pháp **cạnh nhau**: đáp án, độ tin cậy, câu bằng chứng (tô tím nếu là supporting fact gốc), và chuỗi suy luận từng bước kèm kết quả kiểm chứng |
| **Kết quả** | Bảng so sánh, biểu đồ theo chỉ số có **khoảng tin cậy bootstrap**, đường risk–coverage (di chuột để xem), so sánh cặp có kiểm tra ý nghĩa thống kê |
| **Bộ dữ liệu** | Danh mục các bộ dữ liệu (tiếng Anh và tiếng Việt: VIMQA, UIT-ViQuAD 2.0, ViHERMES, VLQA...), ma trận đáp ứng tiêu chí của đề tài, vai trò đề xuất, trạng thái có/chưa có file trên máy. Danh mục nằm ở `server/datasets.json`, sửa file này để cập nhật. Hiện chỉ HotpotQA tiếng Anh đã có dữ liệu; hỗ trợ `language: vi` chưa làm |
| **Duyệt câu hỏi** | Lọc câu (EviRAG sai, các hệ bất đồng, EviRAG hơn/kém RAG đa bước), xem trace của từng phương pháp, bấm "Chạy lại trực tiếp" để mở sang Thử nghiệm |

Kết quả: `results/<run_name>/summary.md|json` và `<method>.jsonl` (từng câu: dự đoán, điểm, **toàn bộ trace** plan/hop/verify để phân tích lỗi). Chạy lại sẽ tự bỏ qua câu đã xong (resume).

Tab **Bằng chứng** mở báo cáo pilot trên 10 cặp ngữ cảnh và 4 ca đối chứng. Dùng `python scripts/run_evidence_pilot.py` để tạo lại báo cáo và bấm **Làm mới kết quả** trên web. Xem [protocol và cách gán nhãn](docs/evidence_verification_protocol.md).

Cấu trúc:

```
configs/simple.yaml      cấu hình v0 (model, top_k, max_hops, ngưỡng kiểm chứng, ablation)
scripts/prepare_data.py  tải + lấy mẫu HotpotQA
scripts/run_eval.py      chạy pipelines, chấm điểm, tổng hợp
server/app.py            API FastAPI (ask, results, câu hỏi) + phục vụ web/dist
web/                     giao diện React + Vite (src/Playground, Results, Explorer, ui)
src/evirag/
  data.py        schema + dựng kho truy hồi
  retriever.py   BM25 mức đoạn
  llm.py         bao HF causal LM: chat(), yes_prob(), đếm chi phí
  prompts.py     prompt + bộ phân tích đầu ra (định dạng dòng)
  verifier.py    grounding + entailment P(Yes)
  pipelines.py   no_retrieval / single_rag / iter_rag / evi_rag
  metrics.py     EM/F1, SP-F1, AUROC, risk-coverage
tests/test_basic.py      test metrics, parser, pipeline với LLM giả lập
```

## 6. Kết quả v0

Cấu hình `configs/simple.yaml`: Qwen2.5-1.5B-Instruct, N=50 (41 bridge + 9 comparison), kho gộp 500 đoạn, BM25 top-4, tối đa 3 bước, τ=0.5, 1 lần retry. GPU RTX 5060 Laptop 8 GB. Thời gian chạy toàn bộ ≈ 7 phút. Bảng gốc: [results/simple_v0/summary.md](results/simple_v0/summary.md).

| Method | EM | F1 | SP-F1 | TitleRec | AnsInCtx | AUROC(conf) | AUROC(tok) | AURC(conf)↓ | AURC(tok)↓ | Calls/q | Sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| no_retrieval | 0.160 | 0.183 | - | - | n/a | 0.845 | 0.845 | 0.645 | 0.645 | 1.00 | 0.25 |
| single_rag | 0.320 | 0.408 | - | 0.740 | 0.820 | 0.748 | 0.748 | 0.388 | 0.388 | 1.00 | 0.41 |
| iter_rag | 0.300 | 0.409 | 0.466 | 0.720 | 0.700 | 0.649 | 0.649 | 0.477 | 0.477 | 4.96 | 3.24 |
| **evi_rag** | **0.340** | **0.436** | 0.408 | 0.780 | 0.780 | 0.518 | 0.699 | 0.588 | 0.417 | 7.48 | 3.81 |

F1 theo loại: bridge – single 0.384 / iter 0.373 / **evi 0.430**; comparison (n=9) – single 0.519 / iter 0.574 / evi 0.463.

**Đọc kết quả (thận trọng, N=50):**

- Truy hồi giúp rõ rệt: closed-book 0.18 → single_rag 0.41 F1. Đây là hiệu ứng đủ lớn để tin.
- `evi_rag` cao hơn `iter_rag` +2.7 F1 / +4 EM và cao hơn ở TitleRecall, AnsInCtx (0.70 → 0.78) – **cùng chiều với H1**, nhưng khoảng chênh nằm trong sai số của N=50, **chưa kết luận được**.
- **Kiểm chứng chưa mang lại độ tin cậy tốt hơn** (ngược H2): AUROC của `conf` dựa trên kiểm chứng (0.518) *thấp hơn* xác suất token của chính `evi_rag` (0.699). Nguyên nhân khả dĩ: SLM 1.5B tự kiểm chứng thiên về "Yes" (nhiều ca conf≈1.0 nhưng sai). Đây là động lực cho v2 (verifier độc lập).
- SP-F1 của `evi_rag` thấp hơn `iter_rag` (0.41 vs 0.47): giả thuyết: dừng chuỗi sớm nên ít câu bằng chứng được trích hơn (recall giảm) – chưa kiểm tra riêng P/R.
- Chi phí: `evi_rag` ≈ 1.5× số lời gọi của `iter_rag` (7.5 vs 5.0) – khớp ngưỡng giả thuyết H3 nhưng lợi ích chưa đủ chứng minh.
- **Ablation** (chạy lại đầy đủ vào `results/simple_v1`; bốn hệ chính cho số liệu trùng `simple_v0`, vì greedy decoding):

  | Biến thể | EM | F1 | SP-F1 | AUROC(conf) | Calls/q |
  |---|---|---|---|---|---|
  | EviRAG đầy đủ | 0.340 | 0.436 | 0.408 | 0.518 | 7.48 |
  | − NLI | 0.340 | 0.425 | 0.433 | 0.570 | 5.96 |
  | − grounding | 0.340 | 0.436 | 0.429 | 0.513 | 7.58 |
  | − retry | 0.280 | 0.363 | 0.384 | 0.562 | 6.02 |

  Bỏ **retry** làm F1 giảm nhiều nhất (−0.073) và đưa EviRAG xuống dưới cả `iter_rag`; bỏ NLI hoặc grounding gần như không đổi F1 (≤ 0.011, trong sai số). Gợi ý (chưa kiểm định): ở v0 phần lợi của EviRAG đến từ **truy hồi lại có định hướng** hơn là từ bản thân kiểm chứng; cần N lớn và nhiều seed để xác nhận. Lưu ý thêm: bỏ NLI còn giảm ~1.5 lời gọi/câu và AUROC(conf) tăng nhẹ (0.57), tức NLI tự kiểm chứng của SLM 1.5B chưa đóng góp rõ rệt.

Quan sát định tính (mới xem một số ít trace, **chưa phân loại lỗi có hệ thống**): có các ca **phân rã sai (E1)** và ca verifier quá tự tin; kiểm chứng không cứu được trường hợp bước đầu hỏi sai thứ. Việc phân loại lỗi E1–E5 trên toàn bộ trace là việc cần làm tiếp.

### 6b. Tiếng Việt (VIMQA) – hướng chính của đề tài

Đề tài hướng tới dự án thực tế bằng tiếng Việt, nên VIMQA (Wikipedia tiếng Việt, định dạng HotpotQA, có supporting facts) là benchmark chính; HotpotQA tiếng Anh chỉ để đối chiếu.

```powershell
python scripts/prepare_vimqa.py --split validation --n 100 --seed 42    # -> data/vimqa_dev_100.jsonl
python scripts/run_eval.py --config configs/vimqa.yaml                  # language: vi
$env:EVIRAG_CONFIG="configs/vimqa.yaml"; python -m uvicorn server.app:app --port 8000   # web ở hồ sơ tiếng Việt
```

`language: vi` thay đổi: tách từ (giữ dấu, thêm bigram để khớp tên riêng/cụm), bỏ stopword tiếng Việt, chuẩn hoá Unicode NFC, không coi "an" là mạo từ, đáp án có/không về dạng chuẩn (đúng/có = yes, không/sai = no), nhận diện câu "…phải không?", và prompt/gợi ý bằng tiếng Việt. Đã kiểm tra: nhận diện câu có/không 27/27 trên mẫu; truy hồi BM25 với bigram đạt title recall@4 = 0.861 (từ đơn: 0.824).

**Kết quả v0 (Qwen2.5-1.5B-Instruct, N=100: 73 câu trích đoạn + 27 câu có/không, kho 740 đoạn)** – `results/vimqa_v0`:

| Method | EM | F1 | F1 (span, n=73) | F1 (có/không, n=27) | SP-F1 | Calls/q | AUROC(conf) |
|---|---|---|---|---|---|---|---|
| no_retrieval | 0.230 | 0.289 | 0.163 | 0.630 | – | 1.0 | 0.728 |
| single_rag | 0.420 | 0.568 | 0.572 | 0.556 | – | 1.0 | 0.613 |
| iter_rag | 0.380 | 0.518 | 0.477 | 0.630 | 0.486 | 4.5 | 0.615 |
| **evi_rag** | **0.470** | **0.598** | 0.558 | 0.704 | 0.440 | 7.1 | 0.520 |

Đọc kết quả (thận trọng):

- **Có/không bị méo bởi nhãn lệch:** trong mẫu 21/27 đáp án là "đúng"; chiến lược luôn trả "đúng" đã được **F1 = 0.778 trên nhóm này, cao hơn mọi hệ thống** (0.56–0.70). Vì vậy điểm F1 tổng ở bảng trên bị nhóm có/không kéo, và chênh lệch giữa evi_rag và single_rag chủ yếu đến từ nhóm này. Nên đọc cột **span** làm chính. Closed-book dự đoán có/không gần như ngẫu nhiên (13 "có" / 14 "không").
- **Trên câu trích đoạn, `evi_rag` ≈ `single_rag`** (0.558 vs 0.572); cả hai hơn rõ `no_retrieval` (0.163). Truy hồi là yếu tố quyết định.
- **`evi_rag` hơn `iter_rag`: ΔF1 = +0.080, khoảng tin cậy 95% [+0.024, +0.142], thắng 14 / thua 6**, đây là chênh lệch có ý nghĩa đầu tiên của đề tài (bootstrap cặp, N=100): kiểm chứng giúp RAG đa bước. `evi_rag` so với `single_rag`: +0.030 [−0.048, +0.106], chưa phân biệt được.
- **Điểm nghẽn là bước grounding:** 86/178 bước truy hồi bị loại vì đáp án không nằm trong câu được trích, trong khi số bước lỗi trung bình gần như bằng nhau giữa câu trả lời đúng (0.48) và sai (0.45). Tức tín hiệu kiểm chứng hiện chưa phân biệt được đúng/sai, khớp với AUROC(conf) = 0.52. Giả thuyết (chưa kiểm định): SLM 1.5B chọn sai số câu bằng chứng ở tiếng Việt, hoặc grounding dạng chuỗi con quá chặt với biến thể hình thái/đồng nghĩa.
- **Ablation tiếng Việt (N=100):** bỏ NLI / bỏ grounding / bỏ retry cho F1 lần lượt 0.590 / 0.602 / 0.605, so với 0.598 của EviRAG đầy đủ, tức **không thành phần kiểm chứng nào có đóng góp đo được riêng lẻ** (bỏ NLI giảm 1.6 lời gọi/câu, bỏ retry giảm 1.4).
- **Phân tích phụ (gợi ý, n nhỏ):** ở 43/100 câu không bước nào qua kiểm chứng, EviRAG rơi về truy hồi bằng câu hỏi gốc (như RAG một bước) và đạt F1 0.642; ở 57 câu còn lại EviRAG 0.564, RAG một bước 0.595, RAG đa bước 0.562. Phần hơn RAG đa bước nhiều khả năng đến từ **tránh chuỗi suy luận hỏng**, chưa phải từ suy luận nhiều bước tốt hơn.
- Planner không lỗi định dạng (0/170 lần sinh kế hoạch sai dạng).
- **Kế hoạch đưa vào sản phẩm:** xem [docs/PRODUCTION_PLAN.md](docs/PRODUCTION_PLAN.md).
- **Giấy phép:** VIMQA là **CC BY-NC-SA 4.0 (phi thương mại)**. Dùng để nghiên cứu/đánh giá nội bộ; không dùng làm dữ liệu huấn luyện hay đóng gói trong sản phẩm thương mại. Dự án thực tế cần dữ liệu miền của riêng bạn (xem mục 7).

## 7. Lộ trình phát triển (từ baseline lên đóng góp nghiên cứu)

| Giai đoạn | Việc cần làm | Trả lời RQ |
|-----------|--------------|------------|
| **v1 – Đủ mạnh để so sánh** | N=500–1000; thêm 2WikiMultiHopQA, MuSiQue; 3 seed/mẫu; khoảng tin cậy bootstrap; dense retriever (bge/e5) + hybrid; reranker | nền tảng |
| **v2 – Verifier tốt hơn** | So sánh: grounding-only / self-NLI (hiện tại) / cross-encoder NLI nhỏ (DeBERTa-v3 NLI) / LLM lớn làm trần; hiệu chỉnh τ trên tập dev (không nhìn test) | RQ2 |
| **v3 – Suy luận tốt hơn** | Planner có ràng buộc (decomposition few-shot, khử trùng lặp); thay thực thể bằng đáp án bước trước (query rewriting); backtracking khi bước sau fail → quay lại sửa bước trước | RQ1, RQ4 |
| **v4 – Huấn luyện SLM** | Chưng cất (distill) hành vi plan/verify từ LLM lớn bằng LoRA; tạo dữ liệu huấn luyện từ trace đã kiểm chứng (rejection sampling); tinh chỉnh verifier | RQ1–3 |
| **v5 – Độ tin cậy** | Hiệu chỉnh (isotonic/Platt) conf; ECE; selective prediction đầy đủ; so với self-consistency (k mẫu) cùng ngân sách | RQ3 |
| **v6 – Phân tích** | Phân loại lỗi E1–E5 thủ công trên 100 câu; phân tích theo độ dài chuỗi/loại câu hỏi/kích cỡ mô hình (0.5B→7B) | tất cả |

Công việc gần nhất đề xuất: (a) chạy ablation + N lớn hơn, (b) cải thiện planner (E1 xuất hiện trong các trace đã xem; cần đo tần suất), (c) thêm verifier NLI riêng.

## 8. Hạn chế đã biết của v0

- **Mẫu nhỏ (N=50)** → sai số lớn (±~0.07 F1); chênh lệch vài điểm giữa các hệ **chưa có ý nghĩa thống kê**. v0 chỉ để kiểm tra hệ thống chạy đúng và định hướng.
- **Planner của SLM 1.5B yếu**: thường lặp lại sub-question hoặc phân rã sai (E1). Kiểm chứng *không sửa được* phân rã sai; nó chỉ phát hiện bước thiếu bằng chứng.
- **Verifier tự kiểm chứng (cùng SLM) thiên về "Yes"** (thấy rõ ở các ca conf≈1.0 nhưng đáp án sai) → cần verifier độc lập (v2).
- **Kiểm chứng "cứng" có thể làm giảm recall**: dừng chuỗi khi một bước fail khiến câu trả lời cuối thiếu bằng chứng; ngưỡng τ=0.5 chưa được tinh chỉnh.
- Đáp án dạng câu dài ("Vice-Admiral leading a flotilla") bị phạt bởi EM/F1 dù gần đúng → cần chuẩn hoá đáp án/ép định dạng chặt hơn.
- BM25 trên kho nhỏ (500 đoạn) dễ hơn thực tế; TitleRecall cao không đảm bảo giữ được khi mở rộng kho.
- Chưa dùng few-shot; chưa tối ưu prompt.
