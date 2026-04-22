import { useState, useEffect } from 'react'
import {
  Plus, ShieldCheck, X, CheckCircle, XCircle, Send,
  AlertCircle, Loader2, Users, Lock,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const STATUS_BADGE = {
  draft:          'bg-slate-100 text-slate-600 border-slate-200',
  pending_review: 'bg-amber-50 text-amber-700 border-amber-200',
  published:      'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected:       'bg-red-50 text-red-700 border-red-200',
  archived:       'bg-slate-50 text-slate-400 border-slate-200',
}

const RISK_BADGE = {
  low:    'bg-emerald-50 text-emerald-700',
  medium: 'bg-amber-50 text-amber-700',
  high:   'bg-red-50 text-red-700',
}

const RESOURCE_TYPES = [
  { value: 'repo', label: 'Code Repository' },
  { value: 'aws_account', label: 'AWS Account' },
  { value: 'azure_rg', label: 'Azure Resource Group' },
  { value: 'drive', label: 'Shared Drive' },
  { value: 'db', label: 'Database' },
  { value: 'vpn', label: 'VPN' },
  { value: 'software', label: 'Software / License' },
  { value: 'other', label: 'Other' },
]

const EMPTY_RESOURCE = {
  resource_key: '',
  resource_name: '',
  resource_type: 'repo',
  description: '',
  owner_ids: [],
  approval_mode: 'any_owner',
  require_manager: false,
  require_ops_lead: false,
  risk_level: 'medium',
  default_scope: 'permanent',
  default_duration_days: null,
}

function ResourceCard({ resource, onSubmit, onReview, currentUserId, currentUserRole }) {
  const [showReview, setShowReview] = useState(false)
  const [comment, setComment] = useState('')

  const isCreator = resource.created_by === currentUserId
  const canReview = ['it_operations_lead', 'it_platform_engineer'].includes(currentUserRole)
                    && !isCreator
                    && resource.status === 'pending_review'

  const typeLabel = RESOURCE_TYPES.find(t => t.value === resource.resource_type)?.label || resource.resource_type
  return (
    <div className="card">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="font-semibold text-slate-900">{resource.resource_name}</h3>
            <span className="badge bg-slate-100 text-slate-600 border border-slate-200">{typeLabel}</span>
            <span className={`badge border ${STATUS_BADGE[resource.status]}`}>
              {resource.status.replace('_', ' ')}
            </span>
            <span className={`badge ${RISK_BADGE[resource.risk_level]}`}>
              {resource.risk_level} risk
            </span>
          </div>
          <div className="text-xs text-slate-500 font-mono mt-1 break-all">{resource.resource_key}</div>
          <p className="text-sm text-slate-700 mt-2 leading-relaxed">{resource.description}</p>
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-4 mt-4 pt-4 border-t border-slate-100">
        <div>
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
            <Users size={12} className="inline mr-1" />
            Owners ({resource.owners?.length || 0}) · {resource.approval_mode === 'all_owners' ? 'all must approve' : 'any one approves'}
          </div>
          <div className="flex flex-wrap gap-1">
            {resource.owners?.map(o => (
              <span key={o.id} className="text-xs bg-indigo-50 text-indigo-700 px-2 py-0.5 rounded">
                {o.name}
              </span>
            ))}
          </div>
        </div>
        <div>
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
            <Lock size={12} className="inline mr-1" />
            Additional approvals
          </div>
          <div className="space-y-1 text-xs">
            {resource.require_manager && (
              <div className="text-slate-700">• Requester's manager must approve</div>
            )}
            {resource.require_ops_lead && (
              <div className="text-slate-700">• IT Ops Lead must approve</div>
            )}
            {!resource.require_manager && !resource.require_ops_lead && (
              <div className="text-slate-400 italic">None — just owner approval</div>
            )}
          </div>
        </div>
      </div>

      {resource.reviewer_comment && (
        <div className="mt-3 p-2 bg-slate-50 rounded text-xs text-slate-600">
          <span className="font-semibold">Reviewer note:</span> {resource.reviewer_comment}
        </div>
      )}

      <div className="mt-4 flex gap-2 flex-wrap">
        {isCreator && resource.status === 'draft' && (
          <button onClick={() => onSubmit(resource.id)} className="btn-primary text-xs py-1.5 px-3">
            <Send size={14} /> Submit for review
          </button>
        )}
        {isCreator && resource.status === 'rejected' && (
          <button onClick={() => onSubmit(resource.id)} className="btn-primary text-xs py-1.5 px-3">
            <Send size={14} /> Resubmit
          </button>
        )}
        {canReview && !showReview && (
          <button onClick={() => setShowReview(true)} className="btn-secondary text-xs py-1.5 px-3">
            Review
          </button>
        )}
        {canReview && showReview && (
          <div className="flex items-center gap-2 w-full">
            <input
              value={comment} onChange={e => setComment(e.target.value)}
              placeholder="Optional comment..." className="input text-xs py-1.5 flex-1"
            />
            <button onClick={() => { onReview(resource.id, true, comment); setShowReview(false); setComment('') }}
                    className="btn-success text-xs py-1.5 px-3">
              <CheckCircle size={14} /> Approve
            </button>
            <button onClick={() => { onReview(resource.id, false, comment); setShowReview(false); setComment('') }}
                    className="btn-danger text-xs py-1.5 px-3">
              <XCircle size={14} /> Reject
            </button>
            <button onClick={() => setShowReview(false)} className="text-slate-400 hover:text-slate-600">
              <X size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function CreateResourceModal({ onClose, onCreated }) {
  const [form, setForm] = useState(EMPTY_RESOURCE)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  const save = async () => {
    setSaving(true); setError(null)
    try {
      const body = { ...form }
      if (body.default_duration_days === '' || body.default_duration_days === null) {
        delete body.default_duration_days
      }
      await api.post('/resource-approvers/', body)
      onCreated()
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-50 flex items-start justify-center overflow-y-auto p-4">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl my-8">
        <div className="flex items-center justify-between p-5 border-b border-slate-200">
          <h2 className="text-lg font-semibold">Register a Resource You Own</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            <X size={20} />
          </button>
        </div>

        <div className="p-5 space-y-4">
          <p className="text-sm text-slate-600 -mt-1">
            Register a resource so that when someone asks the bot for access, it knows you're the approver.
            An IT Ops Lead must approve this entry before it goes live.
          </p>

          {error && (
            <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded text-sm text-red-700">
              <AlertCircle size={16} className="flex-shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600 block mb-1">Resource Key (unique)</label>
              <input
                value={form.resource_key} className="input"
                placeholder="github:acme/backend"
                onChange={e => setForm({ ...form, resource_key: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600 block mb-1">Type</label>
              <select
                value={form.resource_type} className="input bg-white"
                onChange={e => setForm({ ...form, resource_type: e.target.value })}
              >
                {RESOURCE_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-600 block mb-1">Display Name</label>
            <input
              value={form.resource_name} className="input"
              placeholder="Backend Monorepo"
              onChange={e => setForm({ ...form, resource_name: e.target.value })}
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-600 block mb-1">
              Description <span className="text-slate-400 font-normal">— the agent reads this to match user queries</span>
            </label>
            <textarea
              value={form.description} className="input min-h-[80px]"
              placeholder="Main backend repository. Access needed for contributing to core services..."
              onChange={e => setForm({ ...form, description: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600 block mb-1">Risk Level</label>
              <select
                value={form.risk_level} className="input bg-white"
                onChange={e => setForm({ ...form, risk_level: e.target.value })}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600 block mb-1">If multiple owners, require...</label>
              <select
                value={form.approval_mode} className="input bg-white"
                onChange={e => setForm({ ...form, approval_mode: e.target.value })}
              >
                <option value="any_owner">Any one owner's approval</option>
                <option value="all_owners">All owners must approve</option>
              </select>
            </div>
          </div>

          <div className="p-3 bg-slate-50 rounded border border-slate-200 space-y-2">
            <div className="text-xs font-semibold text-slate-600">Additional Approvals Required</div>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox" checked={form.require_manager}
                onChange={e => setForm({ ...form, require_manager: e.target.checked })}
                className="rounded border-slate-300 text-brand-600"
              />
              <span>Requester's manager must also approve</span>
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox" checked={form.require_ops_lead}
                onChange={e => setForm({ ...form, require_ops_lead: e.target.checked })}
                className="rounded border-slate-300 text-brand-600"
              />
              <span>IT Ops Lead must also approve (high-risk / regulated)</span>
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600 block mb-1">Default Scope</label>
              <select
                value={form.default_scope} className="input bg-white"
                onChange={e => setForm({ ...form, default_scope: e.target.value })}
              >
                <option value="permanent">Permanent</option>
                <option value="temporary">Temporary</option>
                <option value="event_scoped">Event-scoped</option>
              </select>
            </div>
            {form.default_scope !== 'permanent' && (
              <div>
                <label className="text-xs font-semibold text-slate-600 block mb-1">Duration (days)</label>
                <input
                  type="number" value={form.default_duration_days ?? ''} className="input"
                  placeholder="30"
                  onChange={e => setForm({ ...form, default_duration_days: e.target.value ? parseInt(e.target.value) : null })}
                />
              </div>
            )}
          </div>
        </div>

        <div className="p-5 border-t border-slate-200 flex justify-end gap-2 bg-slate-50 rounded-b-xl">
          <button onClick={onClose} className="btn-secondary">Cancel</button>
          <button
            onClick={save} disabled={saving || !form.resource_key || !form.resource_name || !form.description}
            className="btn-primary"
          >
            {saving ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}
            Register
          </button>
        </div>
      </div>
    </div>
  )
}

export default function ResourceRegistry() {
  const [resources, setResources] = useState([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [me, setMe] = useState(null)

  const load = async () => {
    setLoading(true)
    try {
      const [resourcesRes, meRes] = await Promise.all([
        api.get('/resource-approvers/'),
        api.get('/auth/me'),
      ])
      setResources(resourcesRes.data)
      setMe(meRes.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleSubmit = async (id) => {
    await api.post(`/resource-approvers/${id}/submit`)
    load()
  }
  const handleReview = async (id, approve, comment) => {
    await api.post(`/resource-approvers/${id}/review`, { approve, comment })
    load()
  }
  const handleCreated = () => {
    setShowModal(false)
    load()
  }

  return (
    <Layout>
      <div className="max-w-5xl mx-auto px-6 py-8">
        <div className="flex items-start justify-between gap-4 mb-6">
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <ShieldCheck size={20} className="text-indigo-600" />
              Resource Registry
            </h1>
            <p className="text-sm text-slate-500 mt-1 max-w-2xl">
              Resources you own and who approves access to them. The agent uses this to route access requests.
            </p>
          </div>
          <button onClick={() => setShowModal(true)} className="btn-primary flex-shrink-0">
            <Plus size={16} /> Register resource
          </button>
        </div>

        {loading ? (
          <div className="space-y-3">
            {[1,2,3].map(i => <div key={i} className="skeleton h-36 rounded-xl" />)}
          </div>
        ) : resources.length === 0 ? (
          <div className="card text-center py-12">
            <ShieldCheck className="mx-auto text-slate-300 mb-3" size={48} />
            <h3 className="text-lg font-semibold text-slate-700">No resources registered yet</h3>
            <p className="text-sm text-slate-500 mt-1">
              Resource owners register what they own here. Click "Register resource" to add one.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {resources.map(r => (
              <ResourceCard
                key={r.id} resource={r}
                onSubmit={handleSubmit} onReview={handleReview}
                currentUserId={me?.id} currentUserRole={me?.role}
              />
            ))}
          </div>
        )}

        {showModal && <CreateResourceModal onClose={() => setShowModal(false)} onCreated={handleCreated} />}
      </div>
    </Layout>
  )
}
