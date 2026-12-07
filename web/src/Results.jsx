import React, { useEffect, useMemo, useRef, useState } from 'react'
import { api } from './api.js'
import { meta, mcolor, sortMethods, f3 } from './meta.js'
import { MethodLabel } from './ui.jsx'

const COLS = [
  ['EM', 'EM', 1], ['F1', 'F1', 1], ['SP_F1', 'SP-F1', 1], ['title_recall', 'Title recall', 1], ['ans_in_ctx', 'Ans∈ctx', 1],
  ['AUROC_conf', 'AUROC conf', 1], ['AUROC_conf_tok', 'AUROC token', 1], ['aurc_conf', 'AURC conf ↓', -1], ['aurc_conf_tok', 'AURC token ↓', -1],
  ['avg_calls', 'Lời gọi/câu', 0], ['avg_latency_s', 'Giây/câu', 0],
]
const BAR_METRICS = [['F1', 'f1', 'F1'], ['EM', 'em', 'EM'], ['SP_F1', 'sp_f1', 'SP-F1'], ['title_recall', 'title_recall', 'Title recall'], ['ans_in_ctx', 'ans_in_ctx', 'Ans∈ctx']]

/* ---- thống kê: bootstrap có seed để khoảng tin cậy ổn định giữa các lần render ---- */
function rng(seed) {
  let a = seed >>> 0
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}
function bootCI(vals, B = 1000) {
  const n = vals.length
  if (n < 2) return null
  const r = rng(7)
  const ms = []
  for (let b = 0; b < B; b++) { let s = 0; for (let i = 0; i < n; i++) s += vals[Math.floor(r() * n)]; ms.push(s / n) }
  ms.sort((a, b) => a - b)
  return [ms[Math.floor(0.025 * B)], ms[Math.floor(0.975 * B)]]
}
const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null)

function BarChart({ rows, metric }) {
  const [, key, label] = BAR_METRICS.find((m) => m[0] === metric)
  const ids = sortMethods(Object.keys(rows))
  const data = ids.map((id) => {
    const v = rows[id].map((r) => r[key]).filter((x) => x != null).map(Number)
    return { id, v: mean(v), ci: bootCI(v), n: v.length }
  })
  const W = 640, L = 150, R = 56, rh = 38, H = data.length * rh + 28
  const x = (v) => L + v * (W - L - R)
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${label} theo phương pháp`}>
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <g key={t}>
          <line x1={x(t)} x2={x(t)} y1={0} y2={H - 22} stroke="var(--line)" strokeWidth="1" />
          <text x={x(t)} y={H - 6} textAnchor="middle">{t}</text>
        </g>
      ))}
      {data.map((d, i) => {
        const y = i * rh + 6
        return (
          <g key={d.id}>
            <text className="lbl" x={L - 12} y={y + 14} textAnchor="end">{meta(d.id).label}</text>
            {d.v != null ? (
              <>
                <rect x={L} y={y} width={Math.max(2, x(d.v) - L)} height={22} rx="4" fill={mcolor(d.id)} />
                {d.ci && (
                  <g stroke="var(--ink)" strokeWidth="1.25" opacity="0.7">
                    <line x1={x(d.ci[0])} x2={x(d.ci[1])} y1={y + 11} y2={y + 11} />
                    <line x1={x(d.ci[0])} x2={x(d.ci[0])} y1={y + 6} y2={y + 16} />
                    <line x1={x(d.ci[1])} x2={x(d.ci[1])} y1={y + 6} y2={y + 16} />
                  </g>
                )}
                <text className="val" x={x(d.ci ? d.ci[1] : d.v) + 8} y={y + 15}>{d.v.toFixed(3)}</text>
              </>
            ) : (
              <text x={L + 4} y={y + 15}>không áp dụng</text>
            )}
          </g>
        )
      })}
    </svg>
  )
}

function RiskCoverage({ rows, keyName }) {
  const ids = sortMethods(Object.keys(rows))
  const wrap = useRef(null)
  const [hover, setHover] = useState(null)
  const W = 640, H = 320, M = { l: 44, r: 16, t: 12, b: 36 }
  const iw = W - M.l - M.r, ih = H - M.t - M.b
  const curves = useMemo(() => ids.map((id) => {
    const r = [...rows[id]].sort((a, b) => b[keyName] - a[keyName])
    const n = r.length
    let s = 0
    const ys = r.map((x, i) => (s += x.f1) / (i + 1))
    return { id, n, ys }
  }), [rows, keyName]) // eslint-disable-line
  const n = curves[0]?.n || 1
  const kmin = Math.max(2, Math.ceil(0.1 * n))
  const X = (c) => M.l + c * iw
  const Y = (v) => M.t + (1 - v) * ih
  const path = (c) => c.ys.map((y, i) => (i + 1 < kmin ? null : `${X((i + 1) / c.n)},${Y(y)}`)).filter(Boolean).map((p, i) => (i ? 'L' : 'M') + p).join(' ')
  function onMove(e) {
    const box = e.currentTarget.getBoundingClientRect()
    const px = ((e.clientX - box.left) / box.width) * W
    const k = Math.min(n, Math.max(kmin, Math.round(((px - M.l) / iw) * n)))
    setHover({ k, left: (X(k / n) / W) * box.width })
  }
  return (
    <div ref={wrap} style={{ position: 'relative' }}>
      <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Đường risk-coverage" onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <line x1={M.l} x2={W - M.r} y1={Y(t)} y2={Y(t)} stroke="var(--line)" />
            <text x={M.l - 8} y={Y(t) + 4} textAnchor="end">{t}</text>
          </g>
        ))}
        {[0.2, 0.4, 0.6, 0.8, 1].map((t) => (
          <text key={t} x={X(t)} y={H - 16} textAnchor="middle">{Math.round(t * 100)}%</text>
        ))}
        <text x={M.l + iw / 2} y={H - 1} textAnchor="middle">coverage: giữ lại bao nhiêu % câu tự tin nhất</text>
        {curves.map((c) => (
          <path key={c.id} d={path(c)} fill="none" stroke={mcolor(c.id)} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {hover && (
          <g>
            <line x1={X(hover.k / n)} x2={X(hover.k / n)} y1={M.t} y2={M.t + ih} stroke="var(--ink-2)" strokeDasharray="3 3" />
            {curves.map((c) => (
              <circle key={c.id} cx={X(hover.k / n)} cy={Y(c.ys[hover.k - 1])} r="4" fill={mcolor(c.id)} stroke="var(--surface)" strokeWidth="2" />
            ))}
          </g>
        )}
      </svg>
      {hover && (
        <div className="tip" style={{ left: Math.min(hover.left + 12, 420), top: 8 }}>
          <div style={{ fontWeight: 600, marginBottom: 4 }}>giữ {hover.k}/{n} câu ({Math.round((hover.k / n) * 100)}%)</div>
          {curves.map((c) => (
            <div key={c.id} style={{ '--mc': mcolor(c.id) }}><span><i />{meta(c.id).label}</span><b className="num">F1 {c.ys[hover.k - 1].toFixed(3)}</b></div>
          ))}
        </div>
      )}
    </div>
  )
}

function Paired({ rows }) {
  const ids = sortMethods(Object.keys(rows))
  const [a, setA] = useState('evi_rag')
  const [b, setB] = useState('iter_rag')
  const diff = useMemo(() => {
    if (!rows[a] || !rows[b]) return null
    const mb = new Map(rows[b].map((r) => [r.qid, r.f1]))
    const d = rows[a].filter((r) => mb.has(r.qid)).map((r) => r.f1 - mb.get(r.qid))
    const wins = d.filter((x) => x > 1e-9).length, losses = d.filter((x) => x < -1e-9).length
    return { m: mean(d), ci: bootCI(d, 2000), n: d.length, wins, losses }
  }, [rows, a, b])
  const sig = diff?.ci && (diff.ci[0] > 0 || diff.ci[1] < 0)
  return (
    <div className="panel-b" style={{ display: 'grid', gap: 14 }}>
      <div className="row">
        <select aria-label="Phương pháp A" value={a} onChange={(e) => setA(e.target.value)} style={{ width: 'auto' }}>{ids.map((i) => <option key={i} value={i}>{meta(i).label}</option>)}</select>
        <span className="muted">so với</span>
        <select aria-label="Phương pháp B" value={b} onChange={(e) => setB(e.target.value)} style={{ width: 'auto' }}>{ids.map((i) => <option key={i} value={i}>{meta(i).label}</option>)}</select>
      </div>
      {diff && (
        <>
          <div className="row" style={{ gap: 20 }}>
            <div><div className="lab">Δ F1 trung bình</div><div style={{ fontSize: 26, fontWeight: 600 }} className="num">{diff.m >= 0 ? '+' : ''}{diff.m.toFixed(3)}</div></div>
            <div><div className="lab">Khoảng tin cậy 95%</div><div style={{ fontSize: 18, marginTop: 6 }} className="num mono">[{diff.ci[0].toFixed(3)}, {diff.ci[1].toFixed(3)}]</div></div>
            <div><div className="lab">A thắng / thua</div><div style={{ fontSize: 18, marginTop: 6 }} className="num">{diff.wins} / {diff.losses} <span className="muted">trên {diff.n}</span></div></div>
          </div>
          <div className={sig ? 'tag good' : 'tag warn'} style={{ whiteSpace: 'normal' }}>
            {sig ? 'Khoảng tin cậy không chứa 0: chênh lệch có ý nghĩa ở mẫu này.' : 'Khoảng tin cậy chứa 0: chưa đủ bằng chứng để kết luận hai phương pháp khác nhau (bootstrap cặp theo câu hỏi).'}
          </div>
        </>
      )}
    </div>
  )
}

export default function Results({ runs }) {
  const [run, setRun] = useState(null)
  const [summary, setSummary] = useState(null)
  const [rows, setRows] = useState(null)
  const [metric, setMetric] = useState('F1')
  const [ck, setCk] = useState('conf')
  const [err, setErr] = useState(null)

  useEffect(() => { if (!run && runs.length) setRun(runs.find((r) => r.name === 'simple_v0')?.name || runs[0].name) }, [runs, run])
  useEffect(() => {
    if (!run) return
    setSummary(null); setRows(null); setErr(null)
    Promise.all([api(`/api/runs/${run}/summary`), api(`/api/runs/${run}/rows`)]).then(([s, r]) => { setSummary(s); setRows(r) }).catch((e) => setErr(e.message))
  }, [run])

  if (!runs.length) return <div className="panel empty">Chưa có kết quả. Chạy <span className="mono">python scripts/run_eval.py</span> trước.</div>
  const ids = summary ? sortMethods(Object.keys(summary)) : []
  const best = (k, dir) => {
    if (!dir) return null
    const vals = ids.map((i) => summary[i][k]).filter((v) => v != null)
    return vals.length ? (dir > 0 ? Math.max(...vals) : Math.min(...vals)) : null
  }

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div className="row">
        <label className="lab" htmlFor="run">Lần chạy</label>
        <select id="run" value={run ?? ''} onChange={(e) => setRun(e.target.value)} style={{ width: 'auto' }}>
          {runs.map((r) => <option key={r.name} value={r.name}>{r.name}</option>)}
        </select>
        {summary && <span className="muted mono" style={{ fontSize: 12 }}>N = {summary[ids[0]].n} câu · {ids.length} phương pháp</span>}
      </div>
      {err && <div className="err">{err}</div>}
      {summary && rows && (
        <>
          <div className="panel">
            <div className="panel-h"><h3>Bảng so sánh</h3><span className="muted" style={{ fontSize: 12 }}>● = tốt nhất theo cột (trừ cột chi phí)</span></div>
            <div className="tbl-wrap">
              <table className="tbl">
                <thead><tr><th>Phương pháp</th>{COLS.map(([, l]) => <th key={l}>{l}</th>)}</tr></thead>
                <tbody>
                  {ids.map((id) => (
                    <tr key={id}>
                      <td><MethodLabel id={id} /></td>
                      {COLS.map(([k, , dir]) => {
                        const v = summary[id][k]
                        const isBest = dir && v != null && Math.abs(v - best(k, dir)) < 1e-9
                        return <td key={k} className={isBest ? 'best' : ''}>{k.startsWith('avg') ? (v == null ? '–' : v.toFixed(2)) : f3(v)}</td>
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid2">
            <div className="panel">
              <div className="panel-h">
                <h3>So sánh theo chỉ số</h3><span className="spacer" />
                <div className="seg">{BAR_METRICS.map(([k, , l]) => <button key={k} aria-pressed={metric === k} onClick={() => setMetric(k)}>{l}</button>)}</div>
              </div>
              <div className="panel-b">
                <BarChart rows={rows} metric={metric} />
                <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>Thanh sai số = khoảng tin cậy bootstrap 95% theo câu hỏi. Khoảng chồng lấn nghĩa là chưa phân biệt được.</p>
              </div>
            </div>
            <div className="panel">
              <div className="panel-h">
                <h3>Từ chối trả lời có chọn lọc</h3><span className="spacer" />
                <div className="seg">
                  <button aria-pressed={ck === 'conf'} onClick={() => setCk('conf')}>conf (kiểm chứng)</button>
                  <button aria-pressed={ck === 'conf_tok'} onClick={() => setCk('conf_tok')}>xác suất token</button>
                </div>
              </div>
              <div className="panel-b">
                <div className="legend" style={{ marginBottom: 10 }}>
                  {sortMethods(Object.keys(rows)).map((id) => <span key={id} style={{ '--mc': mcolor(id) }}><i />{meta(id).label}</span>)}
                </div>
                <RiskCoverage rows={rows} keyName={ck} />
                <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>Đường dốc xuống chậm khi giảm coverage = độ tin cậy phân biệt tốt đúng/sai. Đường phẳng = độ tin cậy vô dụng.</p>
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-h"><h3>So sánh cặp (F1, bootstrap)</h3></div>
            <Paired rows={rows} />
          </div>

          <div className="panel">
            <div className="panel-h"><h3>F1 theo loại câu hỏi</h3></div>
            <div className="tbl-wrap">
              <table className="tbl">
                <thead><tr><th>Phương pháp</th>{Object.keys(summary[ids[0]].by_type).map((t) => <th key={t}>{t} (n={summary[ids[0]].by_type[t].n})</th>)}</tr></thead>
                <tbody>
                  {ids.map((id) => (
                    <tr key={id}><td><MethodLabel id={id} /></td>{Object.keys(summary[ids[0]].by_type).map((t) => <td key={t}>{f3(summary[id].by_type[t]?.F1)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
      {!summary && !err && <div className="skeleton" style={{ height: 220 }} />}
    </div>
  )
}
