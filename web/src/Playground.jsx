import React, { useEffect, useMemo, useState } from 'react'
import { post } from './api.js'
import { meta, mcolor, ORDER } from './meta.js'
import { ResultCard } from './ui.jsx'

const SAMPLE_CTX = `Film X
Film X is a 2010 drama directed by Maria Lopez. It premiered in Lisbon.

Maria Lopez
Maria Lopez is a Portuguese film director born in 1975 in Porto. She studied at the University of Lisbon.

Porto
Porto is a coastal city in northern Portugal. It is known for its port wine.

Lisbon
Lisbon is the capital of Portugal. It lies on the Tagus river.`

const SAMPLE_CTX_VI = `Phim X
Phim X là một bộ phim chính kịch năm 2010 do Maria Lopez đạo diễn. Phim ra mắt tại Lisbon.

Maria Lopez
Maria Lopez là một đạo diễn người Bồ Đào Nha, sinh năm 1975 tại Porto. Bà từng học tại Đại học Lisbon.

Porto
Porto là một thành phố ven biển ở miền bắc Bồ Đào Nha. Thành phố nổi tiếng với rượu vang Porto.

Lisbon
Lisbon là thủ đô của Bồ Đào Nha. Thành phố nằm bên sông Tagus.`

const MAIN = ['no_retrieval', 'single_rag', 'iter_rag', 'evi_rag']
const ABL = ['evi_no_nli', 'evi_no_ground', 'evi_no_retry']

function parseCustom(text) {
  return text
    .split(/\n\s*\n/)
    .map((b) => b.trim())
    .filter(Boolean)
    .map((b) => {
      const [title, ...rest] = b.split('\n')
      return { title: title.trim(), text: rest.join(' ').trim() }
    })
    .filter((p) => p.text)
}

export default function Playground({ status, questions, preset, onPresetUsed }) {
  const [qid, setQid] = useState(null)
  const [question, setQuestion] = useState('')
  const [source, setSource] = useState('pool')
  const [customEdit, setCustom] = useState(null)
  const custom = customEdit ?? (status?.language === 'vi' ? SAMPLE_CTX_VI : SAMPLE_CTX)
  const [methods, setMethods] = useState(new Set(['single_rag', 'iter_rag', 'evi_rag']))
  const [p, setP] = useState({ top_k: 4, max_hops: 3, retries: 1, tau: 0.5, grounding: true, nli: true, final_check: true })
  const [out, setOut] = useState({})
  const [running, setRunning] = useState(false)
  const [ranFor, setRanFor] = useState(null)

  const q = useMemo(() => questions.find((x) => x.id === qid), [questions, qid])
  const goldSet = useMemo(() => (q && source === 'pool' ? new Set(q.supporting_facts.map(([t, i]) => `${t}#${i}`)) : null), [q, source])

  useEffect(() => {
    if (preset && questions.length) {
      const x = questions.find((z) => z.id === preset)
      if (x) { setQid(x.id); setQuestion(x.question); setSource('pool'); setOut({}) }
      onPresetUsed()
    }
  }, [preset, questions]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!question && questions.length && !preset) { setQid(questions[0].id); setQuestion(questions[0].question) }
  }, [questions]) // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = (m) => setMethods((s) => { const n = new Set(s); n.has(m) ? n.delete(m) : n.add(m); return n })
  const set = (k, v) => setP((o) => ({ ...o, [k]: v }))

  function pick(id) {
    const x = questions.find((z) => z.id === id)
    setQid(id)
    setQuestion(x.question)
  }

  async function run() {
    const list = ORDER.filter((m) => methods.has(m))
    if (!list.length || !question.trim()) return
    setRunning(true)
    setRanFor({ tau: p.tau, goldSet, usedGold: !!goldSet })
    setOut(Object.fromEntries(list.map((m) => [m, { loading: true }])))
    const paras = source === 'custom' ? parseCustom(custom) : null
    for (const m of list) {
      try {
        const res = await post('/api/ask', {
          question, method: m, qid: source === 'pool' ? qid : null, custom_paragraphs: paras, ...p,
        })
        setOut((o) => ({ ...o, [m]: { res } }))
      } catch (e) {
        setOut((o) => ({ ...o, [m]: { error: e.message } }))
      }
    }
    setRunning(false)
  }

  const ready = status?.ready
  const shown = ORDER.filter((m) => out[m])

  return (
    <div className="pg">
      <aside className="pg-side">
        <div className="panel">
          <div className="panel-h"><h3>Câu hỏi</h3></div>
          <div className="panel-b">
            <div className="field">
              <label htmlFor="qsel">Chọn từ bộ câu hỏi ({questions.length} câu)</label>
              <select id="qsel" value={qid ?? ''} onChange={(e) => pick(e.target.value)} disabled={source === 'custom'}>
                <option value="" disabled>– chọn –</option>
                {questions.map((x, i) => (
                  <option key={x.id} value={x.id}>{`${i + 1}. [${x.type}] ${x.question.slice(0, 70)}`}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="q">Nội dung câu hỏi</label>
              <textarea id="q" value={question} onChange={(e) => { setQuestion(e.target.value); if (q && e.target.value !== q.question) setQid(null) }} />
            </div>
            <div className="field">
              <label>Kho ngữ cảnh</label>
              <div className="seg">
                <button aria-pressed={source === 'pool'} onClick={() => setSource('pool')}>Kho của bộ dữ liệu ({status?.n_paragraphs ?? '…'} đoạn)</button>
                <button aria-pressed={source === 'custom'} onClick={() => setSource('custom')}>Tự nhập đoạn văn</button>
              </div>
            </div>
            {source === 'custom' && (
              <div className="field">
                <label htmlFor="ctx">Đoạn văn (cách nhau bằng dòng trống; dòng đầu là tiêu đề)</label>
                <textarea id="ctx" className="mono" style={{ minHeight: 200, fontSize: 12.5 }} value={custom} onChange={(e) => setCustom(e.target.value)} />
              </div>
            )}
            {q && source === 'pool' && (
              <div className="row" style={{ fontSize: 12.5, color: 'var(--ink-2)' }}>
                <span className="tag gold">đáp án gốc</span> <b>{q.answer}</b>
                <span className="tag">{q.type}</span>
              </div>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-h"><h3>Phương pháp</h3><span className="muted" style={{ fontSize: 12 }}>chạy lần lượt trên cùng GPU</span></div>
          <div className="panel-b">
            <div className="row" role="group" aria-label="Phương pháp chính">
              {MAIN.map((m) => (
                <button key={m} className="chip" aria-pressed={methods.has(m)} style={{ '--mc': mcolor(m) }} onClick={() => toggle(m)}>
                  <i /> {meta(m).label}
                </button>
              ))}
            </div>
            <details>
              <summary style={{ marginTop: 0 }}>ablation</summary>
              <div className="row" style={{ marginTop: 8 }}>
                {ABL.map((m) => (
                  <button key={m} className="chip" aria-pressed={methods.has(m)} style={{ '--mc': mcolor(m) }} onClick={() => toggle(m)}>
                    <i /> {meta(m).label}
                  </button>
                ))}
              </div>
            </details>
            <div className="params">
              <div className="field"><label htmlFor="tk">top-k</label><input id="tk" type="number" min="1" max="10" value={p.top_k} onChange={(e) => set('top_k', +e.target.value)} /></div>
              <div className="field"><label htmlFor="mh">max hops</label><input id="mh" type="number" min="1" max="5" value={p.max_hops} onChange={(e) => set('max_hops', +e.target.value)} /></div>
              <div className="field"><label htmlFor="rt">retries</label><input id="rt" type="number" min="0" max="3" value={p.retries} onChange={(e) => set('retries', +e.target.value)} /></div>
              <div className="field">
                <label htmlFor="tau">ngưỡng τ = {p.tau.toFixed(2)}</label>
                <div className="range"><input id="tau" type="range" min="0" max="1" step="0.05" value={p.tau} onChange={(e) => set('tau', +e.target.value)} /></div>
              </div>
            </div>
            <div className="row" style={{ gap: 16 }}>
              <label className="toggle"><input type="checkbox" checked={p.grounding} onChange={(e) => set('grounding', e.target.checked)} /> grounding</label>
              <label className="toggle"><input type="checkbox" checked={p.nli} onChange={(e) => set('nli', e.target.checked)} /> NLI (P(Yes))</label>
              <label className="toggle"><input type="checkbox" checked={p.final_check} onChange={(e) => set('final_check', e.target.checked)} /> kiểm chứng chuỗi</label>
            </div>
            <p className="muted" style={{ fontSize: 12 }}>Tuỳ chọn kiểm chứng chỉ ảnh hưởng nhóm EviRAG.</p>
            <button className="btn" disabled={!ready || running || !methods.size || !question.trim()} onClick={run}>
              {running ? 'Đang chạy…' : ready ? `Chạy ${methods.size} phương pháp` : 'Đang nạp mô hình…'}
            </button>
          </div>
        </div>
      </aside>

      <main style={{ minWidth: 0 }}>
        {!shown.length ? (
          <div className="panel empty">
            <p style={{ fontWeight: 500, color: 'var(--ink)' }}>Chọn câu hỏi, chọn phương pháp rồi bấm Chạy.</p>
            <p style={{ marginTop: 6 }}>Mỗi phương pháp hiện đáp án, độ tin cậy, câu bằng chứng và toàn bộ chuỗi suy luận từng bước (plan → truy hồi → kiểm chứng → trả lời).</p>
          </div>
        ) : (
          <div className="cols">
            {shown.map((m) => (
              <ResultCard key={m} id={m} {...out[m]} tau={ranFor?.tau} goldSet={ranFor?.usedGold ? goldSet : null} />
            ))}
          </div>
        )}
      </main>
    </div>
  )
}
