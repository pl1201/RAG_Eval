import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Playground from './Playground.jsx'
import Results from './Results.jsx'
import Explorer from './Explorer.jsx'
import Datasets from './Datasets.jsx'
import EvidencePilot from './EvidencePilot.jsx'

const TABS = [['play', 'Thử nghiệm'], ['results', 'Kết quả'], ['evidence', 'Bằng chứng'], ['explore', 'Duyệt câu hỏi'], ['data', 'Bộ dữ liệu']]

function useTheme() {
  const [t, setT] = useState(() => { try { return localStorage.getItem('theme') } catch { return null } })
  useEffect(() => {
    const el = document.documentElement
    if (t) el.setAttribute('data-theme', t); else el.removeAttribute('data-theme')
    try { t ? localStorage.setItem('theme', t) : localStorage.removeItem('theme') } catch { /* ignore */ }
  }, [t])
  const dark = t ? t === 'dark' : window.matchMedia?.('(prefers-color-scheme: dark)').matches
  return [dark, () => setT(dark ? 'light' : 'dark')]
}

export default function App() {
  const [tab, setTab] = useState(() => (location.hash.slice(1) || 'play'))
  const [status, setStatus] = useState(null)
  const [questions, setQuestions] = useState([])
  const [runs, setRuns] = useState([])
  const [corpus, setCorpus] = useState(null)
  const [preset, setPreset] = useState(null)
  const [dark, toggleTheme] = useTheme()

  useEffect(() => { location.hash = tab }, [tab])
  useEffect(() => {
    const h = () => { const v = location.hash.slice(1); if (TABS.some(([k]) => k === v)) setTab(v) }
    window.addEventListener('hashchange', h)
    return () => window.removeEventListener('hashchange', h)
  }, [])
  useEffect(() => {
    api('/api/questions').then(setQuestions).catch(() => {})
    api('/api/runs').then(setRuns).catch(() => {})
    api('/api/corpus').then(setCorpus).catch(() => {})
  }, [])
  useEffect(() => {
    let stop = false
    const tick = () => api('/api/status').then((s) => { if (!stop) { setStatus(s); if (!s.ready && !s.error) setTimeout(tick, 2000) } }).catch(() => { if (!stop) setTimeout(tick, 3000) })
    tick()
    return () => { stop = true }
  }, [])

  const replay = useCallback((qid) => { setPreset(qid); setTab('play') }, [])
  // chỉ hiện các lần chạy khớp bộ dữ liệu đang nạp (câu hỏi của bộ khác sẽ không ghép được)
  const activeRuns = status ? runs.filter((r) => r.data === status.data) : []
  const st = !status ? 'load' : status.error ? 'err' : status.ready ? 'ok' : 'load'
  const stText = !status ? 'đang kết nối API…' : status.error ? 'lỗi nạp mô hình' : status.ready ? `${status.model.split('/')[1]} · ${status.device}` : 'đang nạp mô hình…'

  return (
    <>
      <header className="topbar">
        <div className="topbar-in">
          <div className="brand"><b>EviRAG Lab</b><span>multi-hop RAG · SLM{status?.language ? ` · ${status.language}` : ''}</span></div>
          <nav className="tabs" role="tablist">
            {TABS.map(([k, l]) => <button key={k} role="tab" className="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}
          </nav>
          <span className="spacer" />
          <span className="pill" title={status?.error || ''}><span className={`dot ${st}`} />{stText}</span>
          <button className="icon-btn" onClick={toggleTheme} aria-label="Đổi giao diện sáng/tối" title="Sáng / tối">{dark ? '☀' : '☾'}</button>
        </div>
      </header>
      <div className="page">
        {tab === 'play' && <Playground status={status} questions={questions} preset={preset} onPresetUsed={() => setPreset(null)} />}
        {tab === 'results' && <Results runs={activeRuns} />}
        {tab === 'evidence' && <EvidencePilot />}
        {tab === 'data' && <Datasets status={status} questions={questions} onReplay={replay} />}
        {tab === 'explore' && <Explorer questions={questions} runs={activeRuns} corpus={corpus} onReplay={replay} />}
      </div>
    </>
  )
}
