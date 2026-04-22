import { useState, useEffect } from 'react'
import { Plus, Upload, Edit2, Send, X, FileText, BookOpen, Loader2, AlertCircle } from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

const STATUS_BADGE = {
  draft:          'bg-slate-100 text-slate-600 border-slate-200',
  pending_review: 'bg-amber-50 text-amber-700 border-amber-200',
  published:      'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected:       'bg-red-50 text-red-700 border-red-200',
  inactive:       'bg-slate-100 text-slate-400 border-slate-200',
}

function ArticleForm({ initial, onSave, onCancel }) {
  const [form, setForm] = useState(initial || {
    title: '', category: '', content: '', steps: [], is_troubleshooting: false, context_tags: [],
  })
  const [stepInput, setStepInput] = useState('')
  const [tagInput, setTagInput]   = useState('')
  const [saving, setSaving]       = useState(false)
  const [error, setError]         = useState('')

  const addStep = () => {
    if (stepInput.trim()) {
      setForm(f => ({ ...f, steps: [...f.steps, stepInput.trim()] }))
      setStepInput('')
    }
  }
  const addTag = () => {
    if (tagInput.trim()) {
      setForm(f => ({ ...f, context_tags: [...(f.context_tags || []), tagInput.trim()] }))
      setTagInput('')
    }
  }

  const handleSave = async () => {
    if (!form.title.trim() || !form.category.trim() || !form.content.trim()) {
      setError('Title, category, and content are required.')
      return
    }
    setSaving(true)
    setError('')
    try {
      if (initial?.id) {
        await api.put(`/articles/${initial.id}`, form)
      } else {
        await api.post('/articles/', form)
      }
      onSave()
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to save article.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card p-6 space-y-5 animate-slide-up">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-slate-900">{initial?.id ? 'Edit Article' : 'New Article'}</h3>
        <button onClick={onCancel} className="text-slate-400 hover:text-slate-600 transition-colors">
          <X size={18} />
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Title *</label>
          <input value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))}
            placeholder="Wi-Fi Connection Guide" className="input" />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Category *</label>
          <input value={form.category} onChange={e => setForm(f => ({ ...f, category: e.target.value }))}
            placeholder="Network" className="input" />
        </div>
      </div>

      <div>
        <label className="block text-xs font-medium text-slate-600 mb-1.5">Content *</label>
        <textarea
          value={form.content}
          onChange={e => setForm(f => ({ ...f, content: e.target.value }))}
          rows={4} placeholder="Detailed description of this FAQ article…"
          className="input resize-none"
        />
      </div>

      <label className="flex items-center gap-2.5 cursor-pointer">
        <div className={`w-9 h-5 rounded-full transition-colors relative ${form.is_troubleshooting ? 'bg-brand-600' : 'bg-slate-200'}`}
          onClick={() => setForm(f => ({ ...f, is_troubleshooting: !f.is_troubleshooting }))}>
          <div className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${form.is_troubleshooting ? 'translate-x-4' : 'translate-x-0.5'}`} />
        </div>
        <span className="text-sm text-slate-700">Troubleshooting article (has numbered steps)</span>
      </label>

      {form.is_troubleshooting && (
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-2">Steps</label>
          {form.steps.length > 0 && (
            <div className="space-y-1.5 mb-2.5">
              {form.steps.map((s, i) => (
                <div key={i} className="flex items-start gap-2.5 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                  <span className="w-5 h-5 rounded-full bg-brand-100 text-brand-700 text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">{i + 1}</span>
                  <span className="flex-1 text-sm text-slate-700">{s}</span>
                  <button onClick={() => setForm(f => ({ ...f, steps: f.steps.filter((_, idx) => idx !== i) }))}
                    className="text-slate-400 hover:text-red-500 transition-colors flex-shrink-0">
                    <X size={13} />
                  </button>
                </div>
              ))}
            </div>
          )}
          <div className="flex gap-2">
            <input value={stepInput} onChange={e => setStepInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && addStep()}
              placeholder="Type a step and press Enter…"
              className="input flex-1 text-sm" />
            <button onClick={addStep} className="btn-secondary px-3">Add</button>
          </div>
        </div>
      )}

      <div>
        <label className="block text-xs font-medium text-slate-600 mb-2">Context Tags</label>
        <div className="flex gap-1.5 flex-wrap mb-2">
          {(form.context_tags || []).map((t, i) => (
            <span key={i} className="badge bg-brand-50 text-brand-700 border border-brand-200 gap-1">
              #{t}
              <button onClick={() => setForm(f => ({ ...f, context_tags: f.context_tags.filter((_, idx) => idx !== i) }))}>
                <X size={10} />
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input value={tagInput} onChange={e => setTagInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && addTag()}
            placeholder="e.g. hackathon, onboarding…" className="input flex-1 text-sm" />
          <button onClick={addTag} className="btn-secondary px-3">Add</button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 px-3 py-2.5 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      <div className="flex gap-2 justify-end pt-1">
        <button onClick={onCancel} className="btn-secondary">Cancel</button>
        <button onClick={handleSave} disabled={saving} className="btn-primary">
          {saving ? <><Loader2 size={14} className="animate-spin" /> Saving…</> : 'Save Draft'}
        </button>
      </div>
    </div>
  )
}

function ArticleRow({ article, onEdit, onSubmit }) {
  return (
    <div className="card px-5 py-4 flex items-center justify-between hover:shadow-card transition-shadow">
      <div className="flex items-start gap-3 min-w-0 flex-1">
        <div className="w-8 h-8 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0 mt-0.5">
          <BookOpen size={14} className="text-brand-600" />
        </div>
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium text-sm text-slate-900 truncate">{article.title}</span>
            <span className={`badge border ${STATUS_BADGE[article.status] || STATUS_BADGE.draft}`}>
              {article.status}
            </span>
            {article.is_troubleshooting && (
              <span className="badge bg-amber-50 text-amber-700 border border-amber-200">troubleshooting</span>
            )}
          </div>
          <p className="text-xs text-slate-400 mt-0.5">{article.category}</p>
        </div>
      </div>
      <div className="flex gap-2 ml-4 flex-shrink-0">
        {article.status === 'draft' && (
          <>
            <button
              onClick={onEdit}
              className="btn-secondary text-xs py-1.5 px-3"
            >
              <Edit2 size={12} /> Edit
            </button>
            <button
              onClick={onSubmit}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 hover:bg-amber-100 text-amber-700 text-xs font-medium rounded-lg border border-amber-200 transition-colors"
            >
              <Send size={11} /> Submit for Review
            </button>
          </>
        )}
        {article.status === 'rejected' && (
          <button onClick={onEdit} className="btn-secondary text-xs py-1.5 px-3">
            <Edit2 size={12} /> Revise
          </button>
        )}
      </div>
    </div>
  )
}

export default function AdminConsole() {
  const [articles, setArticles]     = useState([])
  const [docs, setDocs]             = useState([])
  const [showForm, setShowForm]     = useState(false)
  const [editArticle, setEditArticle] = useState(null)
  const [tab, setTab]               = useState('articles')
  const [uploading, setUploading]   = useState(false)
  const [loading, setLoading]       = useState(true)

  const load = () => {
    Promise.all([
      api.get('/articles/'),
      api.get('/documents/'),
    ]).then(([a, d]) => {
      setArticles(a.data)
      setDocs(d.data)
    }).catch(() => {}).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleUpload = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    setUploading(true)
    const fd = new FormData()
    fd.append('file', file)
    fd.append('context_tags', JSON.stringify(['office']))
    fd.append('category', 'General')
    try {
      await api.post('/documents/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      load()
    } catch (err) {
      alert('Upload failed: ' + (err.response?.data?.detail || err.message))
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  return (
    <Layout>
      <div className="max-w-5xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <BookOpen size={20} className="text-brand-600" />
              Knowledge Base
            </h1>
            <p className="page-subtitle">Create and manage FAQ articles for the IT agent</p>
          </div>
          <div className="flex gap-2">
            <label className={`btn-secondary cursor-pointer ${uploading ? 'opacity-60 pointer-events-none' : ''}`}>
              {uploading
                ? <><Loader2 size={14} className="animate-spin" /> Uploading…</>
                : <><Upload size={14} /> Upload Document</>
              }
              <input type="file" className="hidden" accept=".pdf,.docx,.xlsx,.pptx,.txt" onChange={handleUpload} disabled={uploading} />
            </label>
            <button
              onClick={() => { setEditArticle(null); setShowForm(true) }}
              className="btn-primary"
            >
              <Plus size={14} /> New Article
            </button>
          </div>
        </div>

        {/* Form */}
        {showForm && (
          <div className="mb-6">
            <ArticleForm
              initial={editArticle}
              onSave={() => { setShowForm(false); setEditArticle(null); load() }}
              onCancel={() => { setShowForm(false); setEditArticle(null) }}
            />
          </div>
        )}

        {/* Tabs */}
        <div className="tab-bar">
          {[
            ['articles', `FAQ Articles`, articles.length],
            ['documents', 'Documents', docs.length],
          ].map(([t, label, count]) => (
            <button
              key={t} onClick={() => setTab(t)}
              className={`tab ${tab === t ? 'tab-active' : 'tab-inactive'}`}
            >
              {label}
              <span className={`ml-1.5 text-xs px-1.5 py-0.5 rounded-full ${tab === t ? 'bg-brand-100 text-brand-700' : 'bg-slate-100 text-slate-500'}`}>
                {count}
              </span>
            </button>
          ))}
        </div>

        {/* Articles tab */}
        {tab === 'articles' && (
          <div className="space-y-2 animate-fade-in">
            {loading ? (
              Array(4).fill(0).map((_, i) => (
                <div key={i} className="card px-5 py-4">
                  <div className="flex items-center gap-3">
                    <div className="skeleton w-8 h-8 rounded-lg" />
                    <div className="flex-1 space-y-2">
                      <div className="skeleton h-4 w-2/5 rounded" />
                      <div className="skeleton h-3 w-1/5 rounded" />
                    </div>
                  </div>
                </div>
              ))
            ) : articles.length === 0 ? (
              <div className="text-center py-16 text-slate-400">
                <BookOpen size={28} className="mx-auto mb-3 opacity-30" />
                <p className="text-sm">No articles yet. Create your first FAQ article.</p>
              </div>
            ) : (
              articles.map(a => (
                <ArticleRow
                  key={a.id}
                  article={a}
                  onEdit={() => { setEditArticle(a); setShowForm(true) }}
                  onSubmit={async () => { await api.post(`/articles/${a.id}/submit`); load() }}
                />
              ))
            )}
          </div>
        )}

        {/* Documents tab */}
        {tab === 'documents' && (
          <div className="space-y-2 animate-fade-in">
            {docs.length === 0 ? (
              <div className="text-center py-16 text-slate-400">
                <FileText size={28} className="mx-auto mb-3 opacity-30" />
                <p className="text-sm">No documents uploaded yet.</p>
                <p className="text-xs mt-1">Supports PDF, DOCX, XLSX, PPTX, TXT</p>
              </div>
            ) : docs.map(d => (
              <div key={d.id} className="card px-5 py-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center flex-shrink-0">
                    <FileText size={16} className="text-slate-500" />
                  </div>
                  <div>
                    <p className="font-medium text-sm text-slate-900">{d.filename}</p>
                    <p className="text-xs text-slate-400 mt-0.5">{d.total_chunks} chunks · {d.category}</p>
                  </div>
                </div>
                <span className={`badge border ${STATUS_BADGE[d.status] || STATUS_BADGE.draft}`}>
                  {d.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </Layout>
  )
}
