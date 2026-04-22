import { useState, useEffect } from 'react'
import {
  AlertTriangle, Clock, ChevronDown, ChevronUp,
  UserCheck, CheckCircle, Loader2, Timer,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const PRIORITY_BADGE = {
  low:    'bg-slate-100 text-slate-600 border-slate-200',
  medium: 'bg-sky-50 text-sky-700 border-sky-200',
  high:   'bg-orange-50 text-orange-700 border-orange-200',
  urgent: 'bg-red-50 text-red-700 border-red-200',
}

const STATUS_BADGE = {
  pending:     'bg-amber-50 text-amber-700 border-amber-200',
  assigned:    'bg-sky-50 text-sky-700 border-sky-200',
  in_progress: 'bg-violet-50 text-violet-700 border-violet-200',
  resolved:    'bg-emerald-50 text-emerald-700 border-emerald-200',
  sla_breached:'bg-red-50 text-red-700 border-red-200',
}

function timeAgo(ts) {
  const mins = Math.floor((Date.now() - new Date(ts)) / 60000)
  if (mins < 1)   return 'just now'
  if (mins < 60)  return `${mins}m ago`
  if (mins < 1440)return `${Math.floor(mins / 60)}h ago`
  return `${Math.floor(mins / 1440)}d ago`
}

function EscalationCard({ esc, onUpdate }) {
  const [expanded, setExpanded] = useState(false)
  const [notes, setNotes]       = useState('')
  const [loading, setLoading]   = useState(false)
  const isSlaBreached = esc.status === 'sla_breached'

  const assign = async () => {
    setLoading(true)
    try { await api.post(`/escalations/${esc.id}/assign`); onUpdate() }
    finally { setLoading(false) }
  }

  const resolve = async () => {
    if (!notes.trim()) return
    setLoading(true)
    try { await api.post(`/escalations/${esc.id}/resolve`, { resolution_notes: notes }); onUpdate() }
    finally { setLoading(false) }
  }

  return (
    <div className={`card overflow-hidden transition-all duration-200 ${
      isSlaBreached ? 'border-red-300 bg-red-50/30' : ''
    } animate-slide-up`}>
      <div className="px-5 py-4 flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <span className={`badge border ${STATUS_BADGE[esc.status] || STATUS_BADGE.pending}`}>
              {esc.status.replace(/_/g, ' ')}
            </span>
            <span className={`badge border ${PRIORITY_BADGE[esc.priority] || ''}`}>
              {esc.priority}
            </span>
            <span className="text-xs text-slate-400 flex items-center gap-1">
              <Clock size={10} /> {timeAgo(esc.created_at)}
            </span>
            {isSlaBreached && (
              <span className="badge bg-red-100 text-red-700 border border-red-300 font-semibold">
                ⚠ SLA Breached
              </span>
            )}
          </div>
          <p className="text-sm font-semibold text-slate-900 leading-snug line-clamp-2 mb-1">{esc.query_text}</p>
          <p className="text-xs text-slate-500">Reason: {esc.escalation_reason}</p>
        </div>
        <button
          onClick={() => setExpanded(e => !e)}
          className="flex-shrink-0 p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-all"
        >
          {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </button>
      </div>

      {expanded && (
        <div className="border-t border-slate-100 px-5 py-4 bg-slate-50 space-y-4 animate-fade-in">
          {esc.articles_tried?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">Articles Tried</p>
              <ul className="space-y-1">
                {esc.articles_tried.map((a, i) => (
                  <li key={i} className="text-xs text-slate-600 flex items-start gap-1.5">
                    <span className="text-slate-400 mt-0.5">•</span> {a}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {esc.steps_tried?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">Steps Attempted</p>
              <ol className="space-y-1">
                {esc.steps_tried.map((s, i) => (
                  <li key={i} className="flex gap-2 text-xs text-slate-600">
                    <span className="text-slate-400 flex-shrink-0">{i + 1}.</span>
                    <span>{s}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}

          {esc.failure_point && (
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1">Failure Point</p>
              <p className="text-xs text-slate-600 bg-white border border-slate-200 rounded-lg px-3 py-2">{esc.failure_point}</p>
            </div>
          )}

          {esc.status === 'pending' && (
            <button onClick={assign} disabled={loading} className="btn-primary text-sm">
              {loading ? <Loader2 size={14} className="animate-spin" /> : <UserCheck size={14} />}
              Assign to Me
            </button>
          )}

          {['assigned', 'in_progress'].includes(esc.status) && (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1.5">Resolution Notes</label>
                <textarea
                  value={notes} onChange={e => setNotes(e.target.value)} rows={3}
                  placeholder="Describe how this was resolved…"
                  className="input resize-none text-sm"
                />
              </div>
              <button onClick={resolve} disabled={loading || !notes.trim()} className="btn-success">
                {loading ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle size={14} />}
                Mark Resolved
              </button>
            </div>
          )}

          {esc.status === 'resolved' && esc.resolution_notes && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-3">
              <p className="text-xs font-semibold text-emerald-700 mb-1">Resolution Notes</p>
              <p className="text-sm text-emerald-700">{esc.resolution_notes}</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

const STATUSES = ['pending', 'assigned', 'in_progress', 'resolved', 'sla_breached']

export default function EscalationQueue() {
  const [escalations, setEscalations] = useState([])
  const [statusFilter, setStatusFilter] = useState('pending')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    api.get(`/escalations/?status=${statusFilter}`)
      .then(r => setEscalations(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [statusFilter])

  return (
    <Layout>
      <div className="max-w-4xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <AlertTriangle size={20} className="text-rose-500" />
              Escalation Queue
            </h1>
            <p className="page-subtitle">Review and resolve escalated IT queries</p>
          </div>
          {!loading && escalations.length > 0 && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 bg-rose-50 border border-rose-200 rounded-lg text-sm text-rose-700 font-medium">
              <Timer size={14} />
              {escalations.length} escalation{escalations.length !== 1 ? 's' : ''}
            </div>
          )}
        </div>

        {/* Status filter */}
        <div className="flex gap-2 mb-6 flex-wrap">
          {STATUSES.map(s => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition-all border ${
                statusFilter === s
                  ? s === 'sla_breached'
                    ? 'bg-red-600 text-white border-red-600'
                    : 'bg-brand-600 text-white border-brand-600 shadow-soft'
                  : 'bg-white text-slate-600 border-slate-200 hover:border-brand-300 hover:text-brand-600'
              }`}
            >
              {s.replace(/_/g, ' ')}
            </button>
          ))}
        </div>

        {/* Escalation cards */}
        <div className="space-y-3">
          {loading ? (
            Array(3).fill(0).map((_, i) => (
              <div key={i} className="card px-5 py-4">
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <div className="skeleton h-5 w-20 rounded-full" />
                    <div className="skeleton h-5 w-16 rounded-full" />
                  </div>
                  <div className="skeleton h-4 w-4/5 rounded" />
                  <div className="skeleton h-3 w-2/5 rounded" />
                </div>
              </div>
            ))
          ) : escalations.length === 0 ? (
            <div className="text-center py-16 text-slate-400">
              <CheckCircle size={28} className="mx-auto mb-3 opacity-30" />
              <p className="text-sm font-medium text-slate-600">No escalations with status "{statusFilter.replace(/_/g, ' ')}"</p>
              <p className="text-xs mt-1">Great job staying on top of tickets!</p>
            </div>
          ) : (
            escalations.map(e => <EscalationCard key={e.id} esc={e} onUpdate={load} />)
          )}
        </div>
      </div>
    </Layout>
  )
}
