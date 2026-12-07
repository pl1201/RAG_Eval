import React, { useEffect, useState } from 'react'
import { api } from './api.js'

const METHODS = [['final', 'Cuối chuỗi'], ['stepwise', 'Từng bước']]
const score = (value) => value.toFixed(3)
const seconds = (value) => `${value.toFixed(2)} giây`

function matches(variant, filter) {
  const { final, stepwise } = variant.verdicts
  if (filter === 'disagreement') return final.accepted !== stepwise.accepted
  if (filter === 'mismatch') return [final, stepwise].some((verdict) => verdict.accepted !== variant.expected_supported)
  return true
}

function MethodSummary({ name, stats, controls }) {
  return (
    <section className="panel evidence-summary">
      <div className="panel-h"><h3>{name}</h3></div>
      <dl className="evidence-metrics">
        <div><dt>Thiếu vẫn chấp nhận</dt><dd>{stats.false_accepts}/{stats.missing_total}</dd></div>
        <div><dt>Đủ nhưng bị bác</dt><dd>{stats.false_rejects}/{stats.supported_total}</dd></div>
        <div><dt>Đối chứng bị bác</dt><dd>{stats.control_rejects}/{controls}</dd></div>
      </dl>
      <div className="evidence-cost">{stats.calls} lượt gọi mô hình · {seconds(stats.seconds)}</div>
    </section>
  )
}

function Verdict({ name, result, steps, expected }) {
  return (
    <section className="evidence-verdict">
      <div className="row">
        <h3>{name}</h3>
        <span className={`tag ${result.accepted === expected ? 'good' : 'bad'}`}>
          {result.accepted ? 'Chấp nhận' : 'Bác đáp án'}
        </span>
      </div>
      <p>Điểm {score(result.score)} · {result.calls} lượt gọi · {seconds(result.seconds)}</p>
      {steps && (
        <ol className="evidence-steps">
          {result.checks.map((check) => (
            <li key={check.step_id}>
              <span className={`tag ${check.accepted ? 'good' : 'warn'}`}>{check.accepted ? 'Qua ngưỡng' : 'Dưới ngưỡng'}</span>
              <span>{steps.find((step) => step.id === check.step_id)?.claim}</span>
              <span className="mono">{score(check.score)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

export default function EvidencePilot() {
  const [report, setReport] = useState(null)
  const [error, setError] = useState(null)
  const [revision, setRevision] = useState(0)
  const [filter, setFilter] = useState('all')
  const [caseId, setCaseId] = useState(null)
  const [variantId, setVariantId] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    api('/api/evidence-pilot', { signal: controller.signal }).then(setReport).catch((err) => {
      if (!controller.signal.aborted) setError(err.message)
    })
    return () => controller.abort()
  }, [revision])

  function reload() {
    setError(null)
    setReport(null)
    setRevision((value) => value + 1)
  }

  const cases = report?.examples.filter((example) => example.variants.some((variant) => matches(variant, filter))) ?? []
  const example = cases.find((item) => item.id === caseId) ?? cases[0]
  const variant = example?.variants.find((item) => item.id === variantId)
    ?? example?.variants.find((item) => matches(item, filter))
  const context = example?.evidence.filter((item) => variant?.evidence_ids.includes(item.id)) ?? []
  const missing = example?.steps.filter((step) => variant?.expected_missing_step_ids.includes(step.id)) ?? []

  return (
    <main className="evidence-page" aria-labelledby="evidence-title">
      <header className="evidence-heading">
        <div>
          <h1 id="evidence-title">Kiểm chứng bằng chứng</h1>
          {report && <p>{report.model.split('/').at(-1)} · {report.n_examples} cặp · {report.n_controls} đối chứng · Ngưỡng {report.threshold}</p>}
        </div>
        <button className="btn ghost" onClick={reload} disabled={!report && !error}>Làm mới kết quả</button>
      </header>
      {error && <p className="err" role="alert">{error}</p>}
      {!report && !error && <p className="empty" role="status">Đang tải kết quả pilot…</p>}
      {report && (
        <>
          <p className="evidence-note">
            {report.label_status === 'provisional'
              ? 'Tình huống giả lập. Các số lỗi dùng nhãn dự kiến, đang chờ xác nhận bằng chấm tay.'
              : 'Tình huống giả lập. Các số lỗi dùng nhãn từ bộ dữ liệu của lần chạy này.'}
          </p>
          <div className="evidence-comparison" aria-label="Kết quả tổng hợp">
            {METHODS.map(([id, name]) => <MethodSummary key={id} name={name} stats={report.summary[id]} controls={report.n_controls} />)}
          </div>
          <div className="evidence-browser">
            <aside className="panel" aria-label="Danh sách ca">
              <div className="panel-h"><h3>Ca kiểm tra</h3><span className="tag">{cases.length}/{report.n_examples}</span></div>
              <label className="evidence-filter">
                <span>Lọc ca</span>
                <select value={filter} onChange={(event) => { setFilter(event.target.value); setCaseId(null); setVariantId(null) }}>
                  <option value="all">Tất cả</option>
                  <option value="disagreement">Hai cách bất đồng</option>
                  <option value="mismatch">Có verdict lệch nhãn</option>
                </select>
              </label>
              {cases.map((item) => (
                <button key={item.id} className="qi evidence-case" aria-current={example.id === item.id ? 'true' : undefined}
                  onClick={() => { setCaseId(item.id); setVariantId(null) }}>
                  <span className="mono">{item.id}</span><span>{item.title}</span>
                </button>
              ))}
              {!cases.length && <p className="empty">Không có ca phù hợp.</p>}
            </aside>
            {example && variant && (
              <section className="panel evidence-detail" aria-labelledby="evidence-question">
                <div className="qhead">
                  <h2 id="evidence-question">{example.question}</h2>
                  <p>Đáp án ứng viên <strong>{example.candidate}</strong></p>
                  <div className="row" role="group" aria-label="Phiên bản ngữ cảnh">
                    {example.variants.map((item) => (
                      <button key={item.id} className="btn ghost evidence-variant" aria-pressed={item.id === variant.id}
                        onClick={() => setVariantId(item.id)}>{item.id === 'C' ? 'C · Đối chứng' : `Phiên bản ${item.id}`}</button>
                    ))}
                  </div>
                </div>
                <div className="sect evidence-context">
                  <div className="row">
                    <h3>Đoạn mô hình đọc</h3>
                    <span className={`tag ${variant.expected_supported ? 'good' : 'warn'}`}>
                      Nhãn {report.label_status === 'provisional' ? 'dự kiến' : 'bộ dữ liệu'} · {variant.expected_supported ? 'Đủ' : 'Thiếu'}
                    </span>
                  </div>
                  <ul>{context.map((item) => <li key={item.id}><span className="tag">{item.id}</span>{item.text}</li>)}</ul>
                  {!!missing.length && <p className="evidence-gap"><strong>Bước thiếu theo nhãn</strong> {missing.map((step) => step.claim).join(' ')}</p>}
                </div>
                <div className="sect evidence-comparison">
                  {METHODS.map(([id, name]) => (
                    <Verdict key={id} name={name} result={variant.verdicts[id]} expected={variant.expected_supported}
                      steps={id === 'stepwise' ? example.steps : null} />
                  ))}
                </div>
              </section>
            )}
          </div>
        </>
      )}
    </main>
  )
}
