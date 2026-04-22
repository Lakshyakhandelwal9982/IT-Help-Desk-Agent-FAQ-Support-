import { useState, useEffect, useCallback } from 'react'
import { Shield, Download, ChevronLeft, ChevronRight, Filter, Loader2 } from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const EVENT_BADGE = {
  query_received:       'bg-sky-50 text-sky-700 border-sky-200',
  intent_matched:       'bg-brand-50 text-brand-700 border-brand-200',
  article_returned:     'bg-emerald-50 text-emerald-700 border-emerald-200',
  escalation_triggered: 'bg-amber-50 text-amber-700 border-amber-200',
  escalation_resolved:  'bg-emerald-50 text-emerald-700 border-emerald-200',
  content_approved:     'bg-emerald-50 text-emerald-700 border-emerald-200',
  content_rejected:     'bg-red-50 text-red-700 border-red-200',
  article_published:    'bg-brand-50 text-brand-700 border-brand-200',
  tool_called:          'bg-violet-50 text-violet-700 border-violet-200',
  access_granted:       'bg-emerald-50 text-emerald-700 border-emerald-200',
  access_revoked:       'bg-red-50 text-red-700 border-red-200',
  rating_submitted:     'bg-yellow-50 text-yellow-700 border-yellow-200',
  step_presented:       'bg-slate-50 text-slate-600 border-slate-200',
  step_confirmed:       'bg-slate-50 text-slate-600 border-slate-200',
  access_requested:     'bg-amber-50 text-amber-700 border-amber-200',
}

const EVENT_TYPES = [
  '', 'query_received', 'intent_matched', 'article_returned',
  'escalation_triggered', 'escalation_resolved', 'content_approved',
  'content_rejected', 'article_published', 'tool_called',
  'access_granted', 'access_revoked', 'access_requested', 'rating_submitted',
]

function truncate(str, len = 8) {
  if (!str) return '—'
  return str.length > len ? str.slice(0, len) + '…' : str
}

function SkeletonRow() {
  return (
    <tr>
      {Array(7).fill(0).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <div className="skeleton h-4 rounded" style={{ width: `${40 + Math.random() * 40}%` }} />
        </td>
      ))}
    </tr>
  )
}

export default function AuditLog() {
  const [logs, setLogs]       = useState([])
  const [loading, setLoading] = useState(true)
  const [eventFilter, setEventFilter] = useState('')
  const [offset, setOffset]   = useState(0)
  const [exporting, setExporting] = useState(false)
  const PAGE_SIZE = 100

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams({ limit: PAGE_SIZE, offset })
      if (eventFilter) params.set('event_type', eventFilter)
      const r = await api.get(`/audit/?${params}`)
      setLogs(r.data)
    } catch {}
    finally { setLoading(false) }
  }, [eventFilter, offset])

  useEffect(() => { load() }, [load])

  const exportCSV = async () => {
    setExporting(true)
    try {
      const r = await api.get('/audit/export', { responseType: 'blob' })
      const url = URL.createObjectURL(r.data)
      const a = document.createElement('a')
      a.href = url; a.download = `audit_log_${new Date().toISOString().slice(0,10)}.csv`; a.click()
      URL.revokeObjectURL(url)
    } finally { setExporting(false) }
  }

  return (
    <Layout>
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <Shield size={20} className="text-brand-600" />
              Audit Log
            </h1>
            <p className="page-subtitle">Append-only record of all system events</p>
          </div>
          <button
            onClick={exportCSV}
            disabled={exporting}
            className="btn-secondary"
          >
            {exporting
              ? <><Loader2 size={14} className="animate-spin" /> Exporting…</>
              : <><Download size={14} /> Export CSV</>
            }
          </button>
        </div>

        {/* Filter bar */}
        <div className="flex items-center gap-3 mb-4">
          <div className="relative">
            <Filter size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
            <select
              value={eventFilter}
              onChange={e => { setEventFilter(e.target.value); setOffset(0) }}
              className="input pl-8 pr-8 py-2 text-sm appearance-none bg-white cursor-pointer min-w-[200px]"
            >
              {EVENT_TYPES.map(t => (
                <option key={t} value={t}>{t || 'All event types'}</option>
              ))}
            </select>
          </div>
          {eventFilter && (
            <button
              onClick={() => { setEventFilter(''); setOffset(0) }}
              className="text-xs text-brand-600 hover:text-brand-700 font-medium transition-colors"
            >
              Clear filter
            </button>
          )}
        </div>

        {/* Table */}
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  {['Timestamp', 'Event', 'User', 'Session', 'Article', 'Outcome', 'Detail'].map(h => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wide whitespace-nowrap">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  Array(10).fill(0).map((_, i) => <SkeletonRow key={i} />)
                ) : logs.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-16 text-slate-400">
                      <Shield size={24} className="mx-auto mb-2 opacity-30" />
                      <p className="text-sm">No audit events found.</p>
                    </td>
                  </tr>
                ) : (
                  logs.map(log => (
                    <tr key={log.id} className="hover:bg-slate-50 transition-colors group">
                      <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap font-mono">
                        {new Date(log.timestamp).toLocaleString([], {
                          month: 'short', day: 'numeric',
                          hour: '2-digit', minute: '2-digit', second: '2-digit',
                        })}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`badge border text-xs ${EVENT_BADGE[log.event_type] || 'bg-slate-50 text-slate-600 border-slate-200'}`}>
                          {log.event_type}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 font-mono">
                        <span className="bg-slate-100 px-1.5 py-0.5 rounded" title={log.user_id}>
                          {truncate(log.user_id)}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 font-mono">
                        <span className="bg-slate-100 px-1.5 py-0.5 rounded" title={log.session_id}>
                          {truncate(log.session_id)}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 font-mono">
                        {log.article_id
                          ? <span className="bg-brand-50 text-brand-600 px-1.5 py-0.5 rounded" title={log.article_id}>{truncate(log.article_id)}</span>
                          : <span className="text-slate-300">—</span>
                        }
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 max-w-[120px] truncate">
                        {log.outcome || <span className="text-slate-300">—</span>}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 max-w-[200px] truncate" title={log.detail}>
                        {log.detail || <span className="text-slate-300">—</span>}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Pagination */}
        <div className="flex justify-between items-center mt-4">
          <p className="text-xs text-slate-400">
            {loading ? '…' : `${logs.length} entries`}
            {offset > 0 && ` · Page ${Math.floor(offset / PAGE_SIZE) + 1}`}
          </p>
          <div className="flex gap-2">
            <button
              onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
              disabled={offset === 0 || loading}
              className="btn-secondary text-xs py-1.5 px-3 disabled:opacity-40"
            >
              <ChevronLeft size={14} /> Prev
            </button>
            <button
              onClick={() => setOffset(offset + PAGE_SIZE)}
              disabled={logs.length < PAGE_SIZE || loading}
              className="btn-secondary text-xs py-1.5 px-3 disabled:opacity-40"
            >
              Next <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </div>
    </Layout>
  )
}
