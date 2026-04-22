import { useState, useEffect } from 'react'
import {
  Inbox, CheckCircle, XCircle, AlertCircle, Loader2,
  User as UserIcon, Clock, ShieldAlert,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const RISK_BADGE = {
  low:    'bg-emerald-50 text-emerald-700',
  medium: 'bg-amber-50 text-amber-700',
  high:   'bg-red-50 text-red-700',
}

const ROLE_LABEL = {
  owner:    { label: 'As resource owner', color: 'bg-indigo-50 text-indigo-700' },
  manager:  { label: 'As requester\'s manager', color: 'bg-sky-50 text-sky-700' },
  ops_lead: { label: 'As IT Ops Lead', color: 'bg-amber-50 text-amber-700' },
}

function ApprovalCard({ item, onDecide }) {
  const [comment, setComment] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const decide = async (approve) => {
    setSubmitting(true)
    try {
      await api.post(`/access-requests/approvals/${item.approval_id}/decide`, {
        approve, comment: comment || null,
      })
      onDecide()
    } catch (e) {
      alert(e.response?.data?.detail || e.message)
    } finally {
      setSubmitting(false)
    }
  }

  const role = ROLE_LABEL[item.approver_role] || { label: item.approver_role, color: 'bg-slate-50 text-slate-600' }
  const createdAgo = item.created_at ? new Date(item.created_at).toLocaleString() : '-'

  return (
    <div className="card">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1.5">
            <span className={`badge ${role.color}`}>{role.label}</span>
            <span className={`badge ${RISK_BADGE[item.risk_level]}`}>{item.risk_level} risk</span>
          </div>
          <div className="font-mono font-semibold text-sm text-slate-900 mb-1">{item.resource}</div>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="flex items-center gap-1">
              <UserIcon size={12} />
              {item.requested_by?.name} ({item.requested_by?.email})
            </span>
            <span className="flex items-center gap-1">
              <Clock size={12} />
              {createdAgo}
            </span>
          </div>
        </div>
      </div>

      <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 mb-3">
        <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1">Reason</div>
        <p className="text-sm text-slate-700">{item.reason}</p>
      </div>

      <div className="flex items-center gap-2">
        <input
          value={comment} onChange={e => setComment(e.target.value)}
          placeholder="Optional comment..."
          className="input text-sm flex-1"
        />
        <button
          onClick={() => decide(true)} disabled={submitting}
          className="btn-success text-sm py-2 px-4"
        >
          {submitting ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle size={14} />}
          Approve
        </button>
        <button
          onClick={() => decide(false)} disabled={submitting}
          className="btn-danger text-sm py-2 px-4"
        >
          <XCircle size={14} /> Reject
        </button>
      </div>
    </div>
  )
}

export default function PendingApprovals() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await api.get('/access-requests/pending-for-me')
      setItems(res.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  return (
    <Layout>
      <div className="max-w-5xl mx-auto px-6 py-8">
        <div className="flex items-start justify-between gap-4 mb-6">
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Inbox size={20} className="text-amber-600" />
              Pending My Approval
            </h1>
            <p className="text-sm text-slate-500 mt-1 max-w-2xl">
              Access requests waiting for your decision — as a resource owner, someone's manager, or Ops Lead.
            </p>
          </div>
          <button onClick={load} className="btn-secondary flex-shrink-0">
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="space-y-3">
            {[1,2].map(i => <div key={i} className="skeleton h-40 rounded-xl" />)}
          </div>
        ) : items.length === 0 ? (
          <div className="card text-center py-12">
            <Inbox className="mx-auto text-slate-300 mb-3" size={48} />
            <h3 className="text-lg font-semibold text-slate-700">All caught up</h3>
            <p className="text-sm text-slate-500 mt-1">
              No access requests waiting for your decision. They'll show up here automatically.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {items.map(item => (
              <ApprovalCard key={item.approval_id} item={item} onDecide={load} />
            ))}
          </div>
        )}
      </div>
    </Layout>
  )
}
