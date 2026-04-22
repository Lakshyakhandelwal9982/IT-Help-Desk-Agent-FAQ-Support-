import { useState, useEffect } from 'react'
import {
  CheckCircle, XCircle, FileText, ChevronDown, ChevronUp,
  CheckSquare, Clock, Loader2,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

function ArticleCard({ article, onDecision }) {
  const [expanded, setExpanded] = useState(false)
  const [comment, setComment]   = useState('')
  const [loading, setLoading]   = useState(false)

  const decide = async (approve) => {
    setLoading(true)
    try {
      await api.post(`/articles/${article.id}/review`, { approve, comment })
      onDecision()
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="card overflow-hidden animate-slide-up">
      <div className="px-5 py-4 flex items-start justify-between">
        <div className="flex items-start gap-3 flex-1 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-amber-50 flex items-center justify-center flex-shrink-0 mt-0.5">
            <FileText size={14} className="text-amber-600" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="font-semibold text-sm text-slate-900">{article.title}</span>
              <span className="badge bg-amber-50 text-amber-700 border border-amber-200">Pending Review</span>
              {article.is_troubleshooting && (
                <span className="badge bg-violet-50 text-violet-700 border border-violet-200">Troubleshooting</span>
              )}
            </div>
            <p className="text-xs text-slate-400">{article.category}</p>
          </div>
        </div>
        <button
          onClick={() => setExpanded(e => !e)}
          className="ml-3 p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg transition-all flex-shrink-0"
        >
          {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </button>
      </div>

      {expanded && (
        <div className="border-t border-slate-100 px-5 py-4 bg-slate-50 space-y-4 animate-fade-in">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">Content</p>
            <p className="text-sm text-slate-700 leading-relaxed bg-white border border-slate-200 rounded-lg p-3">
              {article.content}
            </p>
          </div>

          {article.steps?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5">Steps</p>
              <ol className="space-y-1.5">
                {article.steps.map((s, i) => (
                  <li key={i} className="flex gap-2.5 text-sm">
                    <span className="w-5 h-5 rounded-full bg-brand-100 text-brand-700 text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">{i + 1}</span>
                    <span className="text-slate-600">{s}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}

          {article.context_tags?.length > 0 && (
            <div className="flex gap-1.5 flex-wrap">
              {article.context_tags.map((t, i) => (
                <span key={i} className="badge bg-brand-50 text-brand-700 border border-brand-200">#{t}</span>
              ))}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1.5">Review Comment (optional)</label>
            <textarea
              value={comment} onChange={e => setComment(e.target.value)} rows={2}
              className="input resize-none text-sm"
              placeholder="Add feedback for the content author…"
            />
          </div>

          <div className="flex gap-2 pt-1">
            <button onClick={() => decide(true)} disabled={loading} className="btn-success">
              {loading ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle size={14} />}
              Approve & Publish
            </button>
            <button onClick={() => decide(false)} disabled={loading} className="btn-danger">
              <XCircle size={14} /> Reject
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function DocCard({ doc, onDecision }) {
  const [loading, setLoading] = useState(false)
  const decide = async (approve) => {
    setLoading(true)
    try {
      await api.post(`/documents/${doc.id}/${approve ? 'approve' : 'reject'}`)
      onDecision()
    } finally { setLoading(false) }
  }

  return (
    <div className="card px-5 py-4 flex items-center justify-between animate-slide-up">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-lg bg-slate-100 flex items-center justify-center flex-shrink-0">
          <FileText size={16} className="text-slate-500" />
        </div>
        <div>
          <p className="font-medium text-sm text-slate-900">{doc.filename}</p>
          <p className="text-xs text-slate-400 mt-0.5">{doc.total_chunks} chunks · {doc.category}</p>
        </div>
        <span className="badge bg-amber-50 text-amber-700 border border-amber-200">Pending Review</span>
      </div>
      <div className="flex gap-2">
        <button onClick={() => decide(true)} disabled={loading} className="btn-success text-xs py-1.5 px-3">
          {loading ? <Loader2 size={12} className="animate-spin" /> : <CheckCircle size={12} />}
          Approve
        </button>
        <button onClick={() => decide(false)} disabled={loading} className="btn-danger text-xs py-1.5 px-3">
          <XCircle size={12} /> Reject
        </button>
      </div>
    </div>
  )
}

export default function ApprovalQueue() {
  const [articles, setArticles] = useState([])
  const [docs, setDocs]         = useState([])
  const [tab, setTab]           = useState('articles')
  const [loading, setLoading]   = useState(true)

  const load = () => {
    Promise.all([
      api.get('/articles/?status=pending_review'),
      api.get('/documents/?status=pending_review'),
    ]).then(([a, d]) => {
      setArticles(a.data)
      setDocs(d.data)
    }).catch(() => {}).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const total = articles.length + docs.length

  return (
    <Layout>
      <div className="max-w-4xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <CheckSquare size={20} className="text-amber-500" />
              Approval Queue
            </h1>
            <p className="page-subtitle">
              {loading
                ? 'Loading…'
                : total === 0
                  ? 'No items pending review — all clear!'
                  : `${total} item${total !== 1 ? 's' : ''} awaiting your review`
              }
            </p>
          </div>
          {total > 0 && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-700 font-medium">
              <Clock size={14} />
              {total} pending
            </div>
          )}
        </div>

        {/* Tabs */}
        <div className="tab-bar">
          {[
            ['articles', 'Articles', articles.length],
            ['docs',     'Documents', docs.length],
          ].map(([t, label, count]) => (
            <button key={t} onClick={() => setTab(t)}
              className={`tab ${tab === t ? 'tab-active' : 'tab-inactive'}`}>
              {label}
              <span className={`ml-1.5 text-xs px-1.5 py-0.5 rounded-full ${tab === t ? 'bg-brand-100 text-brand-700' : 'bg-slate-100 text-slate-500'}`}>
                {count}
              </span>
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="space-y-3">
          {loading ? (
            Array(3).fill(0).map((_, i) => (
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
          ) : tab === 'articles' ? (
            articles.length === 0
              ? (
                <div className="text-center py-16 text-slate-400">
                  <CheckCircle size={28} className="mx-auto mb-3 opacity-30" />
                  <p className="text-sm">No articles pending review.</p>
                </div>
              )
              : articles.map(a => <ArticleCard key={a.id} article={a} onDecision={load} />)
          ) : (
            docs.length === 0
              ? (
                <div className="text-center py-16 text-slate-400">
                  <FileText size={28} className="mx-auto mb-3 opacity-30" />
                  <p className="text-sm">No documents pending review.</p>
                </div>
              )
              : docs.map(d => <DocCard key={d.id} doc={d} onDecision={load} />)
          )}
        </div>
      </div>
    </Layout>
  )
}
