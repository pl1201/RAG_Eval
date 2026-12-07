// Màu theo thực thể (phương pháp), không theo thứ hạng: dùng slot 1-4 của bảng màu categorical, theo thứ tự cố định.
export const METHODS = {
  evi_rag: { label: 'EviRAG', sub: 'đề xuất: kiểm chứng + thử lại', slot: 1 },
  iter_rag: { label: 'RAG đa bước', sub: 'không kiểm chứng', slot: 2 },
  single_rag: { label: 'RAG 1 bước', sub: 'truy hồi một lần', slot: 3 },
  no_retrieval: { label: 'Không truy hồi', sub: 'closed-book', slot: 4 },
  evi_no_nli: { label: 'EviRAG − NLI', sub: 'ablation', slot: 5 },
  evi_no_ground: { label: 'EviRAG − grounding', sub: 'ablation', slot: 6 },
  evi_no_retry: { label: 'EviRAG − retry', sub: 'ablation', slot: 7 },
}
export const ORDER = Object.keys(METHODS)
export const meta = (id) => METHODS[id] || { label: id, sub: '', slot: 8 }
export const mcolor = (id) => `var(--s${meta(id).slot})`
export const sortMethods = (ids) => [...ids].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b))

export const pct = (x, d = 0) => (x == null ? '–' : `${(x * 100).toFixed(d)}%`)
export const f3 = (x) => (x == null ? '–' : x.toFixed(3))
