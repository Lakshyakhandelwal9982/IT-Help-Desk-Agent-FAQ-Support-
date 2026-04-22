import { useState, useEffect } from 'react'
import {
  Plus, Wrench, Play, Send, X, CheckCircle,
  BarChart2, ChevronDown, ChevronUp, Loader2, AlertCircle,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const STATUS_BADGE = {
  draft:          'bg-slate-100 text-slate-600 border-slate-200',
  pending_review: 'bg-amber-50 text-amber-700 border-amber-200',
  published:      'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected:       'bg-red-50 text-red-700 border-red-200',
  deprecated:     'bg-slate-50 text-slate-400 border-slate-200',
}

const EMPTY_TOOL = {
  name: '', description: '', category: '', endpoint: '', http_method: 'POST',
  auth_type: 'api_key', params: [], eligibility_rules: [],
  approval_required: true, approval_level: 'manager',
  sla_hours: 4, success_message: '', failure_message: '', fallback_action: 'escalate',
}

function ParamRow({ param, onChange, onRemove }) {
  return (
    <div className="grid grid-cols-[1fr_120px_1fr_auto] gap-2 items-start">
      <input
        value={param.name}
        onChange={e => onChange({ ...param, name: e.target.value })}
        placeholder="param_name" className="input text-xs py-1.5"
      />
      <select
        value={param.type}
        onChange={e => onChange({ ...param, type: e.target.value })}
        className="input text-xs py-1.5 bg-white"
      >
        {['string', 'integer', 'boolean', 'datetime'].map(t => <option key={t}>{t}</option>)}
      </select>
      <input
        value={param.description}
        onChange={e => onChange({ ...param, description: e.target.value })}
        placeholder="Description" className="input text-xs py-1.5"
      />
      <div className="flex items-center gap-2 pt-1.5">
        <label className="flex items-center gap-1 text-xs text-slate-600 cursor-pointer whitespace-nowrap">
          <input
            type="checkbox" checked={param.required}
            onChange={e => onChange({ ...param, required: e.target.checked })}
            className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          Required
        </label>
        <button onClick={onRemove} className="text-slate-400 hover:text-red-500 transition-colors">
          <X size={13} />
        </button>
      </div>
    </div>
  )
}

function ToolForm({ initial, onSave, onCancel }) {
  const [form, setForm]           = useState(initial || EMPTY_TOOL)
  const [authKey, setAuthKey]     = useState('')
  const [loading, setLoading]     = useState(false)
  const [testResult, setTestResult] = useState(null)
  const [error, setError]         = useState('')

  const addParam    = () => setForm(f => ({ ...f, params: [...f.params, { name: '', type: 'string', description: '', required: false }] }))
  const updateParam = (i, p) => setForm(f => ({ ...f, params: f.params.map((x, idx) => idx === i ? p : x) }))
  const removeParam = (i) => setForm(f => ({ ...f, params: f.params.filter((_, idx) => idx !== i) }))

  const handleSave = async () => {
    if (!form.name || !form.endpoint) { setError('Name and endpoint are required.'); return }
    setLoading(true)
    setError('')
    try {
      const payload = { ...form }
      if (authKey) payload.auth_config = { api_key: authKey, header_name: 'X-API-Key' }
      await api.post('/tools/', payload)
      onSave()
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally { setLoading(false) }
  }

  const testTool = () => {
    const testInputs = {}
    form.params.filter(p => p.required).forEach(p => { testInputs[p.name] = `test_${p.name}` })
    setTestResult({
      success: true,
      message: `Would call ${form.http_method} ${form.endpoint || '(no endpoint)'} with ${JSON.stringify(testInputs)}`,
    })
  }

  const set = (key, val) => setForm(f => ({ ...f, [key]: val }))

  return (
    <div className="card p-6 space-y-5 animate-slide-up">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-slate-900">{initial?.id ? 'Edit Tool' : 'New Tool'}</h3>
        <button onClick={onCancel} className="text-slate-400 hover:text-slate-600 transition-colors">
          <X size={18} />
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Tool Name (snake_case) *</label>
          <input value={form.name} onChange={e => set('name', e.target.value)}
            placeholder="provision_vpn_access" className="input font-mono text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Category *</label>
          <input value={form.category} onChange={e => set('category', e.target.value)}
            placeholder="Access Management" className="input" />
        </div>
      </div>

      <div>
        <label className="block text-xs font-medium text-slate-600 mb-1.5">
          Description
          <span className="font-normal text-slate-400 ml-1">(Claude reads this to decide when to use the tool)</span>
        </label>
        <textarea value={form.description} onChange={e => set('description', e.target.value)} rows={2}
          placeholder="Grants VPN access to a user. Use when user requests VPN or remote access."
          className="input resize-none" />
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="col-span-1 lg:col-span-1">
          <label className="block text-xs font-medium text-slate-600 mb-1.5">API Endpoint *</label>
          <input value={form.endpoint} onChange={e => set('endpoint', e.target.value)}
            placeholder="https://api.internal/endpoint" className="input text-sm font-mono" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">HTTP Method</label>
          <select value={form.http_method} onChange={e => set('http_method', e.target.value)}
            className="input bg-white">
            {['POST', 'GET', 'PUT', 'PATCH'].map(m => <option key={m}>{m}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Auth Type</label>
          <select value={form.auth_type} onChange={e => set('auth_type', e.target.value)}
            className="input bg-white">
            {['api_key', 'bearer_token', 'oauth2', 'none'].map(a => <option key={a}>{a}</option>)}
          </select>
        </div>
      </div>

      {form.auth_type !== 'none' && (
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">API Key / Token</label>
          <input type="password" value={authKey} onChange={e => setAuthKey(e.target.value)}
            placeholder="Stored encrypted — leave blank to keep existing"
            className="input font-mono text-sm" />
        </div>
      )}

      {/* Parameters */}
      <div>
        <div className="flex justify-between items-center mb-2">
          <label className="text-xs font-medium text-slate-600">Input Parameters</label>
          <button onClick={addParam} className="text-xs text-brand-600 hover:text-brand-700 flex items-center gap-1 font-medium transition-colors">
            <Plus size={12} /> Add Parameter
          </button>
        </div>
        {form.params.length > 0 && (
          <div className="space-y-2">
            <div className="grid grid-cols-[1fr_120px_1fr_auto] gap-2 text-xs font-semibold text-slate-400 uppercase tracking-wide">
              <span>Name</span><span>Type</span><span>Description</span><span>Req</span>
            </div>
            {form.params.map((p, i) => (
              <ParamRow key={i} param={p} onChange={np => updateParam(i, np)} onRemove={() => removeParam(i)} />
            ))}
          </div>
        )}
        {form.params.length === 0 && (
          <p className="text-xs text-slate-400 text-center py-3 bg-slate-50 rounded-lg border border-dashed border-slate-200">
            No parameters yet. Click "Add Parameter" to define inputs.
          </p>
        )}
      </div>

      {/* Approval settings */}
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Approval Required</label>
          <select value={form.approval_required ? 'yes' : 'no'} onChange={e => set('approval_required', e.target.value === 'yes')}
            className="input bg-white">
            <option value="yes">Yes — requires approval</option>
            <option value="no">No — auto execute</option>
          </select>
        </div>
        {form.approval_required && (
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1.5">Approval From</label>
            <select value={form.approval_level} onChange={e => set('approval_level', e.target.value)}
              className="input bg-white">
              {['manager', 'it_ops_lead', 'manager_and_lead'].map(a => (
                <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">SLA (hours)</label>
          <input type="number" value={form.sla_hours} onChange={e => set('sla_hours', +e.target.value)}
            min={1} max={168} className="input" />
        </div>
      </div>

      {/* Messages */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">On Success Message</label>
          <input value={form.success_message} onChange={e => set('success_message', e.target.value)}
            placeholder="Access granted successfully." className="input" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">On Failure Message</label>
          <input value={form.failure_message} onChange={e => set('failure_message', e.target.value)}
            placeholder="Provisioning failed. Escalating to IT." className="input" />
        </div>
      </div>

      {/* Test result */}
      {testResult && (
        <div className={`rounded-lg px-4 py-3 text-sm flex items-start gap-2 border ${
          testResult.loading
            ? 'bg-slate-50 border-slate-200 text-slate-500'
            : testResult.success
              ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
              : 'bg-red-50 border-red-200 text-red-700'
        }`}>
          {testResult.loading
            ? <Loader2 size={14} className="animate-spin mt-0.5 flex-shrink-0" />
            : testResult.success
              ? <CheckCircle size={14} className="mt-0.5 flex-shrink-0" />
              : <AlertCircle size={14} className="mt-0.5 flex-shrink-0" />
          }
          <span className="break-all font-mono text-xs">{testResult.loading ? 'Testing…' : testResult.message}</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 px-3 py-2.5 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      <div className="flex gap-2 justify-end pt-1 border-t border-slate-100">
        <button onClick={onCancel} className="btn-secondary">Cancel</button>
        <button onClick={testTool} className="btn-secondary">
          <Play size={13} /> Test
        </button>
        <button onClick={handleSave} disabled={loading} className="btn-primary">
          {loading ? <><Loader2 size={14} className="animate-spin" /> Saving…</> : 'Save as Draft'}
        </button>
      </div>
    </div>
  )
}

function ToolCard({ tool, onSubmit, onReview }) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="card overflow-hidden hover:shadow-card transition-shadow">
      <div className="px-5 py-4 flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="font-mono font-semibold text-sm text-slate-900">{tool.name}</span>
            <span className={`badge border ${STATUS_BADGE[tool.status] || STATUS_BADGE.draft}`}>{tool.status}</span>
            <span className="badge bg-violet-50 text-violet-700 border border-violet-200">{tool.category}</span>
          </div>
          <p className="text-xs text-slate-500 line-clamp-1 mb-1.5">{tool.description}</p>
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span className="font-mono">{tool.http_method} {tool.endpoint}</span>
            <span className="flex items-center gap-1"><BarChart2 size={10} /> {tool.call_count ?? 0} calls</span>
            {tool.failure_count > 0 && (
              <span className="text-red-500">{tool.failure_count} failures</span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          {tool.status === 'draft' && (
            <button
              onClick={() => onSubmit(tool.id)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-700 text-xs font-medium rounded-lg border border-amber-200 transition-colors"
            >
              <Send size={11} /> Submit
            </button>
          )}
          {tool.status === 'pending_review' && (
            <>
              <button
                onClick={() => onReview(tool.id, true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 text-xs font-medium rounded-lg border border-emerald-200 transition-colors"
              >
                <CheckCircle size={11} /> Approve
              </button>
              <button
                onClick={() => onReview(tool.id, false)}
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-red-50 hover:bg-red-100 text-red-700 text-xs font-medium rounded-lg border border-red-200 transition-colors"
              >
                <X size={11} /> Reject
              </button>
            </>
          )}
          <button
            onClick={() => setExpanded(e => !e)}
            className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-all"
          >
            {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
        </div>
      </div>

      {expanded && tool.params?.length > 0 && (
        <div className="border-t border-slate-100 px-5 py-3 bg-slate-50 animate-fade-in">
          <p className="text-xs font-semibold text-slate-400 uppercase tracking-wide mb-2">Parameters</p>
          <div className="space-y-1">
            {tool.params.map((p, i) => (
              <div key={i} className="flex items-center gap-2 text-xs">
                <span className="font-mono text-brand-600 w-28 flex-shrink-0">{p.name}</span>
                <span className="badge bg-slate-100 text-slate-500 border-0">{p.type}</span>
                {p.required && <span className="badge bg-red-50 text-red-500 border-0">required</span>}
                <span className="text-slate-400">{p.description}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default function ToolBuilder() {
  const [tools, setTools]     = useState([])
  const [showForm, setShowForm] = useState(false)
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    api.get('/tools/')
      .then(r => setTools(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleSubmit = async (id) => {
    await api.post(`/tools/${id}/submit`)
    load()
  }

  const handleReview = async (id, approve) => {
    await api.post(`/tools/${id}/review`, { approve })
    load()
  }

  return (
    <Layout>
      <div className="max-w-5xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <Wrench size={20} className="text-violet-600" />
              Tool Builder
            </h1>
            <p className="page-subtitle">Define tools for the IT agent — no code required</p>
          </div>
          <button
            onClick={() => setShowForm(true)}
            disabled={showForm}
            className="btn-primary"
          >
            <Plus size={14} /> New Tool
          </button>
        </div>

        {/* How it works strip */}
        <div className="bg-brand-50 border border-brand-200 rounded-xl px-5 py-4 mb-6">
          <p className="text-sm font-medium text-brand-800 mb-1">How Tool Builder works</p>
          <div className="flex items-center gap-2 text-xs text-brand-600 flex-wrap">
            <span className="bg-white px-2 py-1 rounded-lg border border-brand-200">1. Define endpoint + params</span>
            <span className="text-brand-400">→</span>
            <span className="bg-white px-2 py-1 rounded-lg border border-brand-200">2. Submit for review</span>
            <span className="text-brand-400">→</span>
            <span className="bg-white px-2 py-1 rounded-lg border border-brand-200">3. Ops Lead approves</span>
            <span className="text-brand-400">→</span>
            <span className="bg-white px-2 py-1 rounded-lg border border-brand-200">4. Claude uses tool automatically</span>
          </div>
        </div>

        {/* Form */}
        {showForm && (
          <div className="mb-6">
            <ToolForm
              onSave={() => { setShowForm(false); load() }}
              onCancel={() => setShowForm(false)}
            />
          </div>
        )}

        {/* Tool list */}
        <div className="space-y-3">
          {loading ? (
            Array(3).fill(0).map((_, i) => (
              <div key={i} className="card px-5 py-4">
                <div className="flex items-center gap-3">
                  <div className="flex-1 space-y-2">
                    <div className="flex gap-2">
                      <div className="skeleton h-4 w-32 rounded font-mono" />
                      <div className="skeleton h-4 w-16 rounded-full" />
                    </div>
                    <div className="skeleton h-3 w-4/5 rounded" />
                    <div className="skeleton h-3 w-2/5 rounded" />
                  </div>
                </div>
              </div>
            ))
          ) : tools.length === 0 && !showForm ? (
            <div className="text-center py-16 text-slate-400">
              <Wrench size={32} className="mx-auto mb-3 opacity-20" />
              <p className="font-medium text-slate-600 mb-1">No tools yet</p>
              <p className="text-sm">Create your first tool to extend the agent's capabilities.</p>
            </div>
          ) : (
            tools.map(t => (
              <ToolCard
                key={t.id}
                tool={t}
                onSubmit={handleSubmit}
                onReview={handleReview}
              />
            ))
          )}
        </div>
      </div>
    </Layout>
  )
}
