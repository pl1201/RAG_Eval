import React, { useEffect, useMemo, useState } from 'react'
import { api } from './api.js'

const CELL = {
  yes: { sym: '✓', txt: 'có', cls: 'good' },
  no: { sym: '✗', txt: 'không', cls: 'bad' },
  partial: { sym: '~', txt: 'một phần', cls: 'warn' },
  unknown: { sym: '?', txt: 'chưa rõ', cls: '' },
}
const TIER = { 0: 'Đối chiếu', 1: 'Ưu tiên 1', 2: 'Ưu tiên 2', 3: 'Ưu tiên 3', 4: 'Tuỳ chọn', 5: 'Chỉ truy hồi' }

function Status({ d }) {
  if (d.in_use) return <span className="tag good">đang dùng</span>
  if (d.local_files.length) return <span className="tag good">đã có file</span>
  return <span className="tag warn">chưa có file</span>
}

function QuestionSet({ status, questions, onReplay }) {
  const [text, setText] = useState('')
  const [type, setType] = useState('all')
  const types = useMemo(() => {
    const m = {}
    questions.forEach((q) => { m[q.type] = (m[q.type] || 0) + 1 })
    return m
  }, [questions])
  const list = useMemo(() => {
    const t = text.trim().toLowerCase()
    return questions.filter((q) => (type === 'all' || q.type === type) && (!t || q.question.toLowerCase().includes(t) || q.answer.toLowerCase().includes(t)))
  }, [questions, text, type])
  return (
    <div className="panel">
      <div className="panel-h">
        <h3>Bộ câu hỏi đang nạp</h3>
        {status && <span className="tag mono">{status.data}</span>}
        {status && <span className="tag">{status.language === 'vi' ? 'tiếng Việt' : 'English'}</span>}
        <span className="muted" style={{ fontSize: 12 }}>{questions.length} câu · {status?.n_paragraphs ?? '…'} đoạn trong kho</span>
      </div>
      <div className="panel-b" style={{ display: 'grid', gap: 12 }}>
        <div className="row">
          <input type="text" aria-label="Tìm câu hỏi" placeholder="Tìm câu hỏi hoặc đáp án…" value={text} onChange={(e) => setText(e.target.value)} style={{ maxWidth: 360 }} />
          <div className="seg">
            <button aria-pressed={type === 'all'} onClick={() => setType('all')}>Tất cả ({questions.length})</button>
            {Object.entries(types).map(([k, n]) => <button key={k} aria-pressed={type === k} onClick={() => setType(k)}>{k} ({n})</button>)}
          </div>
          <span className="muted mono" style={{ fontSize: 12 }}>{list.length} hiển thị</span>
        </div>
        <div className="tbl-wrap" style={{ maxHeight: 420, overflow: 'auto' }}>
          <table className="tbl">
            <thead><tr><th>#</th><th style={{ textAlign: 'left' }}>Câu hỏi</th><th style={{ textAlign: 'left' }}>Đáp án</th><th>Loại</th><th>Đoạn gold</th><th /></tr></thead>
            <tbody>
              {list.map((q) => (
                <tr key={q.id}>
                  <td className="muted">{questions.indexOf(q) + 1}</td>
                  <td style={{ textAlign: 'left', whiteSpace: 'normal', minWidth: 280 }}>{q.question}</td>
                  <td style={{ textAlign: 'left', whiteSpace: 'normal', fontWeight: 500 }}>{q.answer}</td>
                  <td><span className="tag">{q.type}</span></td>
                  <td style={{ whiteSpace: 'normal', textAlign: 'left', minWidth: 160 }}>{q.gold_titles.join(' · ')}</td>
                  <td><button className="btn ghost sm" onClick={() => onReplay(q.id)}>Thử →</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

export default function Datasets({ status, questions = [], onReplay }) {
  const [cat, setCat] = useState(null)
  const [err, setErr] = useState(null)
  useEffect(() => { api('/api/datasets').then(setCat).catch((e) => setErr(e.message)) }, [])
  if (err) return <div className="err">{err}</div>
  if (!cat) return <div className="skeleton" style={{ height: 240 }} />
  const ds = [...cat.datasets].sort((a, b) => a.tier - b.tier)

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div className="panel">
        <div className="panel-h"><h3>Bộ dữ liệu nào hợp với bài toán</h3></div>
        <div className="panel-b" style={{ display: 'grid', gap: 6, fontSize: 13.5 }}>
          <p>Đề tài đo việc <b>kiểm chứng bằng chứng</b> trong RAG đa bước, nên một bộ dữ liệu chỉ hợp khi có đủ: câu hỏi <b>nhiều bước</b>, <b>nhãn bằng chứng</b> để chấm việc trích dẫn, <b>kho văn bản</b> để truy hồi, và tốt nhất có <b>câu không có đáp án</b> để thử việc từ chối trả lời.</p>
          <p className="muted">Các ô "chưa rõ" nghĩa là tôi chưa xác nhận được từ tài liệu; hãy kiểm tra trước khi dùng. Giấy phép cũng chưa được xác nhận.</p>
        </div>
      </div>

      <QuestionSet status={status} questions={questions} onReplay={onReplay} />

      <div className="panel">
        <div className="panel-h"><h3>Ma trận đáp ứng tiêu chí</h3></div>
        <div className="tbl-wrap">
          <table className="tbl">
            <thead>
              <tr><th>Bộ dữ liệu</th><th style={{ textAlign: 'left' }}>Vai trò</th>{cat.criteria.map((c) => <th key={c.key}>{c.label}</th>)}<th>Trạng thái</th></tr>
            </thead>
            <tbody>
              {ds.map((d) => (
                <tr key={d.id}>
                  <td><b>{d.name}</b> <span className="tag">{d.lang}</span></td>
                  <td style={{ textAlign: 'left', whiteSpace: 'normal', minWidth: 190 }}>{d.role}</td>
                  {cat.criteria.map((c) => {
                    const v = CELL[d.fit[c.key]] || CELL.unknown
                    return <td key={c.key}><span className={`tag ${v.cls}`}>{v.sym} {v.txt}</span></td>
                  })}
                  <td><Status d={d} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="cols" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))' }}>
        {ds.map((d) => (
          <section key={d.id} className="rcard" style={{ '--mc': d.tier === 0 ? 'var(--line-2)' : d.tier <= 3 ? 'var(--ink)' : 'var(--line-2)' }}>
            <div className="rcard-h">
              <b>{d.name}</b>
              <span className="row" style={{ gap: 6 }}>
                <span className="tag">{TIER[d.tier]}</span><Status d={d} />
              </span>
            </div>
            <div className="answer" style={{ paddingBottom: 8 }}>
              <div style={{ fontWeight: 500 }}>{d.role}</div>
              <div className="g">{d.why}</div>
            </div>
            <div className="kv">
              <div><span>Quy mô</span><b style={{ fontVariantNumeric: 'normal' }}>{d.size}</b></div>
              <div><span>Truy cập</span><b style={{ fontVariantNumeric: 'normal' }}>{d.access}</b></div>
            </div>
            <div className="sect">
              <span className="lab">Lưu ý</span>
              <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 4, fontSize: 13 }}>
                {d.caveats.map((c, i) => <li key={i}>{c}</li>)}
              </ul>
            </div>
            <div className="sect row" style={{ gap: 8 }}>
              {d.links.map(([l, u]) => <a key={u} className="tag" href={u} target="_blank" rel="noreferrer" style={{ textDecoration: 'underline' }}>{l} ↗</a>)}
              {d.local_files.map((f) => <span key={f} className="tag good mono">{f}</span>)}
            </div>
          </section>
        ))}
      </div>

      <div className="panel">
        <div className="panel-h"><h3>Cách thêm một bộ dữ liệu mới</h3></div>
        <div className="panel-b" style={{ display: 'grid', gap: 10, fontSize: 13.5 }}>
          <p>Đặt file vào <span className="mono">data/</span> đúng tên mẫu của bộ đó (ví dụ <span className="mono">data/vimqa_dev_200.jsonl</span>); trạng thái trên trang này sẽ đổi sang "đã có file". Mỗi dòng là một câu hỏi theo schema chung của dự án:</p>
          <pre className="raw">{`{"id": "...", "question": "...", "answer": "...", "type": "bridge|comparison", "level": "...",
 "paragraphs": [{"title": "...", "sentences": ["câu 1", "câu 2"]}],
 "supporting_facts": [["tiêu đề đoạn", chỉ_số_câu]]}`}</pre>
          <p className="muted">Bộ thiếu nhãn <span className="mono">supporting_facts</span> (như UIT-ViQuAD) vẫn dùng được cho phần từ chối trả lời nhưng không đo được điểm bằng chứng. Đặt <span className="mono">language: vi</span> trong file cấu hình để dùng tách từ, chấm điểm và prompt tiếng Việt.</p>
        </div>
      </div>
    </div>
  )
}
