import React, { useEffect, useMemo, useState } from 'react'
import { api } from './api.js'
import { meta, mcolor, sortMethods } from './meta.js'
import { ResultCard } from './ui.jsx'

const FILTERS = [
  ['all', 'Tất cả'],
  ['evi_wrong', 'EviRAG sai'],
  ['disagree', 'Các hệ bất đồng'],
  ['evi_better', 'EviRAG hơn RAG đa bước'],
  ['evi_worse', 'EviRAG kém RAG đa bước'],
]

const mark = (f1) => (f1 >= 0.5 ? 'on' : f1 > 0 ? 'half' : '')

export default function Explorer({ questions, runs, corpus, onReplay }) {
  const [run, setRun] = useState(null)
  const [rows, setRows] = useState(null)
  const [sel, setSel] = useState(null)
  const [filter, setFilter] = useState('all')
  const [text, setText] = useState('')
  const [err, setErr] = useState(null)

  useEffect(() => { if (!run && runs.length) setRun(runs.find((r) => r.name === 'simple_v0')?.name || runs[0].name) }, [runs, run])
  useEffect(() => {
    if (!run) return
    setRows(null); setErr(null)
    api(`/api/runs/${run}/rows`).then(setRows).catch((e) => setErr(e.message))
  }, [run])

  const methods = rows ? sortMethods(Object.keys(rows)) : []
  const byQ = useMemo(() => {
    const m = {}
    if (rows) for (const id of Object.keys(rows)) for (const r of rows[id]) (m[r.qid] ||= {})[id] = r
    return m
  }, [rows])
  const qmap = useMemo(() => Object.fromEntries(questions.map((q) => [q.id, q])), [questions])

  const list = useMemo(() => {
    const t = text.trim().toLowerCase()
    return Object.keys(byQ).filter((qid) => {
      const q = qmap[qid]; const r = byQ[qid]
      if (t && !(q?.question.toLowerCase().includes(t) || q?.answer.toLowerCase().includes(t))) return false
      const f = (id) => r[id]?.f1
      if (filter === 'evi_wrong') return f('evi_rag') != null && f('evi_rag') < 0.5
      if (filter === 'disagree') { const v = Object.values(r).map((x) => x.f1 >= 0.5); return v.some(Boolean) && !v.every(Boolean) }
      if (filter === 'evi_better') return f('evi_rag') != null && f('iter_rag') != null && f('evi_rag') > f('iter_rag')
      if (filter === 'evi_worse') return f('evi_rag') != null && f('iter_rag') != null && f('evi_rag') < f('iter_rag')
      return true
    })
  }, [byQ, qmap, filter, text])

  useEffect(() => { if (list.length && !list.includes(sel)) setSel(list[0]) }, [list]) // eslint-disable-line

  const q = qmap[sel]
  const goldSet = useMemo(() => (q ? new Set(q.supporting_facts.map(([t, i]) => `${t}#${i}`)) : null), [q])

  function toRes(r) {
    const evidence_text = (r.res.evidence || []).map(([title, idx]) => ({ title, idx, text: corpus?.[title]?.[idx] ?? '' }))
    return { ...r.res, evidence_text, gold: r.gold, f1: r.f1, em: r.em, sp: r.sp_f1 != null ? { f1: r.sp_f1 } : null }
  }

  if (!runs.length) return <div className="panel empty">Chưa có kết quả để duyệt.</div>
  return (
    <div className="ex">
      <aside className="panel" style={{ position: 'sticky', top: 70 }}>
        <div className="panel-h" style={{ flexDirection: 'column', alignItems: 'stretch', gap: 10 }}>
          <div className="row">
            <select aria-label="Lần chạy" value={run ?? ''} onChange={(e) => setRun(e.target.value)} style={{ width: 'auto', flex: 1 }}>
              {runs.map((r) => <option key={r.name} value={r.name}>{r.name}</option>)}
            </select>
            <span className="muted mono" style={{ fontSize: 12 }}>{list.length}/{Object.keys(byQ).length}</span>
          </div>
          <input type="text" aria-label="Tìm câu hỏi" placeholder="Tìm câu hỏi hoặc đáp án…" value={text} onChange={(e) => setText(e.target.value)} />
          <select aria-label="Bộ lọc" value={filter} onChange={(e) => setFilter(e.target.value)}>
            {FILTERS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
          <div className="legend" style={{ fontSize: 11.5 }}>
            <span><span className="sq on" style={{ '--mc': 'var(--ink-2)' }} /> F1 ≥ 0.5</span>
            <span><span className="sq half" style={{ '--mc': 'var(--ink-2)' }} /> 0 &lt; F1 &lt; 0.5</span>
            <span><span className="sq" style={{ '--mc': 'var(--ink-2)' }} /> F1 = 0</span>
          </div>
        </div>
        <div className="qlist">
          {list.map((qid) => (
            <button key={qid} className="qi" aria-current={qid === sel} onClick={() => setSel(qid)}>
              <div className="q">{qmap[qid]?.question}</div>
              <div className="m">
                {methods.filter((m) => byQ[qid][m]).map((m) => (
                  <span key={m} className={`sq ${mark(byQ[qid][m].f1)}`} style={{ '--mc': mcolor(m) }} title={`${meta(m).label}: F1 ${byQ[qid][m].f1.toFixed(2)} → ${byQ[qid][m].pred}`} />
                ))}
                <span className="tag" style={{ marginLeft: 'auto' }}>{qmap[qid]?.type}</span>
              </div>
            </button>
          ))}
          {!list.length && <div className="empty">Không có câu nào khớp bộ lọc.</div>}
        </div>
      </aside>

      <main style={{ minWidth: 0, display: 'grid', gap: 14 }}>
        {err && <div className="err">{err}</div>}
        {q && byQ[sel] && (
          <>
            <div className="panel qhead">
              <div className="row">
                <span className="eyebrow">{q.type} · {q.level}</span><span className="spacer" />
                <button className="btn ghost sm" onClick={() => onReplay(q.id)}>Chạy lại trực tiếp →</button>
              </div>
              <h2>{q.question}</h2>
              <div className="row"><span className="tag gold">đáp án gốc</span><b style={{ fontSize: 16 }}>{q.answer}</b></div>
              <div className="goldsf">
                <span className="lab" style={{ alignSelf: 'center' }}>supporting facts</span>
                {q.supporting_facts.map(([t, i]) => <span key={`${t}${i}`} className="tag gold">{t} #{i}</span>)}
              </div>
            </div>
            <div className="cols">
              {methods.filter((m) => byQ[sel][m]).map((m) => (
                <ResultCard key={m} id={m} res={toRes(byQ[sel][m])} tau={0.5} goldSet={goldSet} />
              ))}
            </div>
          </>
        )}
        {!rows && !err && <div className="skeleton" style={{ height: 240 }} />}
      </main>
    </div>
  )
}
