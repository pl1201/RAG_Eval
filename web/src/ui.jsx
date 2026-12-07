import React from 'react'
import { meta, mcolor, pct } from './meta.js'

export function MethodLabel({ id, sub }) {
  return (
    <span className="mlab" style={{ '--mc': mcolor(id) }} title={meta(id).sub}>
      <i /> {meta(id).label}
      {sub && <span className="muted" style={{ fontWeight: 400 }}>{meta(id).sub}</span>}
    </span>
  )
}

export function Meter({ value, id, mark }) {
  const v = Math.max(0, Math.min(1, value ?? 0))
  return (
    <div className="meter" style={{ '--mc': id ? mcolor(id) : undefined }} role="img" aria-label={`${pct(v)}`}>
      <b style={{ width: `${v * 100}%` }} />
      {mark != null && <s style={{ left: `calc(${mark * 100}% - 1px)` }} title={`ngưỡng τ = ${mark}`} />}
    </div>
  )
}

export function Evidence({ items, goldSet }) {
  if (!items?.length) return <span className="muted">Không có câu bằng chứng được trích dẫn.</span>
  return (
    <div className="ev">
      {items.map((e, i) => {
        const hit = goldSet?.has(`${e.title}#${e.idx}`)
        return (
          <div key={i} className={`ev-i ${hit ? 'hit' : ''}`}>
            <span className={`tag t ${hit ? 'gold' : ''}`} title={`${e.title} · câu ${e.idx}`}>
              {e.title}
              <span style={{ opacity: 0.6 }}>#{e.idx}</span>
            </span>
            <span className="x">{e.text}</span>
          </div>
        )
      })}
    </div>
  )
}

function Raw({ text }) {
  if (!text) return null
  return (
    <details>
      <summary>đầu ra thô của mô hình</summary>
      <pre className="raw">{text}</pre>
    </details>
  )
}

function Step({ s, tau, gold }) {
  if (s.step === 'plan') {
    return (
      <div className="step">
        <div className="node">P</div>
        <div>
          <div className="step-h"><span className="k">Lập kế hoạch</span></div>
          <div className="step-b">
            {s.subq ? <>Câu hỏi con: <q>{s.subq}</q></> : <span className="tag good">FINAL · đủ thông tin để trả lời</span>}
          </div>
          <Raw text={s.raw} />
        </div>
      </div>
    )
  }
  if (s.step === 'hop') {
    const verified = s.p_support != null || s.grounded != null
    // kết quả chạy cũ chưa lưu s.answer: lấy lại từ đầu ra thô
    const rawAns = /Answer:\s*(.*)/i.exec(s.raw || '')?.[1]?.trim()
    const answer = s.answer !== undefined ? s.answer : rawAns && !/^(none|unanswerable|n\/?a)\.?$/i.test(rawAns) ? rawAns : null
    const cls = !verified ? '' : s.ok ? 'ok' : 'fail'
    return (
      <div className="step">
        <div className={`node ${cls}`}>{!verified ? 'R' : s.ok ? '✓' : '✗'}</div>
        <div>
          <div className="step-h">
            <span className="k">Truy hồi + trích bằng chứng</span>
            {s.attempt > 0 && <span className="tag warn">thử lại #{s.attempt}</span>}
            {!verified ? <span className="tag">chưa kiểm chứng</span> : s.ok ? <span className="tag good">đạt kiểm chứng</span> : <span className="tag bad">không đạt</span>}
          </div>
          <div className="step-b">
            <q>{s.subq}</q> <span className="arrow">→</span>{' '}
            {answer ? <b>{answer}</b> : <span className="tag bad">không trả lời được</span>}
          </div>
          {(s.cited?.length > 0 || verified) && (
            <div className="step-detail">
              {s.cited?.length > 0 && <Evidence items={s.cited} goldSet={gold} />}
              {verified && (
                <div className="row" style={{ gap: 14 }}>
                  {s.grounded != null && (
                    <span className={`tag ${s.grounded ? 'good' : 'bad'}`}>
                      grounding {s.grounded ? '✓ đáp án nằm trong bằng chứng' : '✗ đáp án không có trong bằng chứng'}
                    </span>
                  )}
                  {s.p_support != null && (
                    <span className="pbar" title="P(Yes): SLM đánh giá bằng chứng có ủng hộ đáp án">
                      P(support) <Meter value={s.p_support} mark={tau} /> {s.p_support.toFixed(2)}
                    </span>
                  )}
                </div>
              )}
            </div>
          )}
          <Raw text={s.raw} />
        </div>
      </div>
    )
  }
  if (s.step === 'final_verify') {
    return (
      <div className="step">
        <div className="node">V</div>
        <div>
          <div className="step-h"><span className="k">Kiểm chứng chuỗi</span></div>
          <div className="step-b pbar">
            P(Q → A | toàn bộ bằng chứng) <Meter value={s.p_support} mark={tau} /> {s.p_support.toFixed(2)}
          </div>
        </div>
      </div>
    )
  }
  return (
    <div className="step">
      <div className="node">A</div>
      <div>
        <div className="step-h"><span className="k">{s.step === 'final' ? 'Trả lời cuối' : 'Trả lời'}</span></div>
        <div className="step-b"><b>{s.pred ?? s.raw}</b></div>
        {s.step === 'final' && <Raw text={s.raw} />}
      </div>
    </div>
  )
}

export function Trace({ trace, tau, goldSet }) {
  if (!trace?.length) return null
  return (
    <div className="trace">
      {trace.map((s, i) => <Step key={i} s={s} tau={tau} gold={goldSet} />)}
    </div>
  )
}

export function ResultCard({ id, res, loading, error, tau, goldSet, defaultOpen = true }) {
  const hasGold = res?.gold != null
  const correct = hasGold ? res.f1 >= 0.5 : null
  return (
    <section className="rcard" style={{ '--mc': mcolor(id) }}>
      <div className="rcard-h">
        <b>{meta(id).label}</b>
        <span className="muted" style={{ fontSize: 12 }}>{meta(id).sub}</span>
      </div>
      {loading && (
        <div className="answer" style={{ display: 'grid', gap: 10, paddingBottom: 20 }}>
          <div className="skeleton" style={{ width: '60%', height: 22 }} />
          <div className="skeleton" style={{ width: '90%' }} />
          <div className="skeleton" style={{ width: '75%' }} />
        </div>
      )}
      {error && <div className="answer"><div className="err">{error}</div></div>}
      {res && (
        <>
          <div className="answer">
            <div className="a">{res.pred || <span className="muted">(rỗng)</span>}</div>
            {hasGold && (
              <div className="g row" style={{ gap: 8 }}>
                <span className={`tag ${correct ? 'good' : 'bad'}`}>{correct ? '✓ đúng' : '✗ sai'}</span>
                đáp án gốc: <b>{res.gold}</b> · F1 {res.f1.toFixed(2)}
              </div>
            )}
          </div>
          <div className="kv">
            <div>
              <span>Độ tin cậy</span>
              <Meter value={res.conf} id={id} />
              <b>{pct(res.conf)}</b>
            </div>
            <div><span>Xác suất token</span><b>{pct(res.conf_tok)}</b></div>
            <div><span>Lời gọi SLM</span><b>{res.n_calls}</b></div>
            <div><span>Thời gian</span><b>{res.latency.toFixed(1)}s</b></div>
            {res.n_hops > 0 && <div><span>Bước / lỗi</span><b>{res.n_hops} / {res.n_failed_hops}</b></div>}
            {res.sp && <div><span>SP-F1</span><b>{res.sp.f1.toFixed(2)}</b></div>}
          </div>
          <div className="sect">
            <span className="lab">
              Bằng chứng {goldSet && <span className="tag gold" style={{ marginLeft: 6 }}>tím = supporting fact gốc</span>}
            </span>
            <Evidence items={res.evidence_text} goldSet={goldSet} />
          </div>
          <div className="sect">
            <span className="lab">Chuỗi suy luận ({res.trace.length} bước)</span>
            <Trace trace={res.trace} tau={tau} goldSet={goldSet} />
          </div>
        </>
      )}
    </section>
  )
}
