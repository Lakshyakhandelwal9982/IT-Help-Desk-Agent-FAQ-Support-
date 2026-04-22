import { useState, useEffect } from 'react'
import { Search, MapPin, Clock, MessageSquare, ChevronDown, BookOpen, ArrowRight, Zap } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import api from '../lib/api'
import Layout from '../components/Layout'

const CATEGORY_ICONS = {
  'Location':         '📍',
  'Asset Management': '💻',
  'Network':          '🌐',
  'Troubleshooting':  '🔧',
  'Policy':           '📋',
  'System Setup':     '⚙️',
  'Support Hours':    '🕐',
  'Onboarding':       '🚀',
  'Hardware':         '🖥️',
  'Access':           '🔑',
  'General':          '📄',
}

const CATEGORY_COLORS = {
  'Network':         'bg-sky-50 text-sky-700 border-sky-200',
  'Troubleshooting': 'bg-amber-50 text-amber-700 border-amber-200',
  'Policy':          'bg-violet-50 text-violet-700 border-violet-200',
  'Asset Management':'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Onboarding':      'bg-rose-50 text-rose-700 border-rose-200',
  'System Setup':    'bg-brand-50 text-brand-700 border-brand-200',
}

function InfoCard({ icon, title, children, color = 'blue' }) {
  const colors = {
    blue:   'bg-brand-50 border-brand-200',
    green:  'bg-emerald-50 border-emerald-200',
    orange: 'bg-amber-50 border-amber-200',
  }
  return (
    <div className={`${colors[color]} border rounded-xl p-4`}>
      <div className="flex items-center gap-2 font-semibold text-sm text-slate-800 mb-1.5">{icon} {title}</div>
      {children}
    </div>
  )
}

function ArticleCard({ article }) {
  const [open, setOpen] = useState(false)
  const colorClass = CATEGORY_COLORS[article.category] || 'bg-slate-50 text-slate-600 border-slate-200'

  return (
    <div className={`card overflow-hidden transition-all duration-200 ${open ? 'shadow-panel' : 'hover:shadow-card'}`}>
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-5 py-4 text-left group"
      >
        <div className="flex items-start gap-3 flex-1 min-w-0">
          <span className="text-lg mt-0.5 flex-shrink-0">
            {CATEGORY_ICONS[article.category] || '📄'}
          </span>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-sm text-slate-900">{article.title}</span>
              {article.is_troubleshooting && (
                <span className="badge bg-amber-100 text-amber-700 border border-amber-200">
                  Step-by-step
                </span>
              )}
            </div>
            <span className={`badge mt-1 border ${colorClass}`}>{article.category}</span>
          </div>
        </div>
        <div className={`flex-shrink-0 ml-3 text-slate-400 transition-transform duration-200 ${open ? 'rotate-180' : ''}`}>
          <ChevronDown size={16} />
        </div>
      </button>

      {open && (
        <div className="px-5 pb-5 border-t border-slate-100 animate-fade-in">
          <p className="text-sm text-slate-600 leading-relaxed mt-3">{article.content}</p>
          {article.steps?.length > 0 && (
            <div className="mt-4">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2.5">Troubleshooting Steps</p>
              <ol className="space-y-2">
                {article.steps.map((s, i) => (
                  <li key={i} className="flex gap-3 text-sm">
                    <span className="flex-shrink-0 w-6 h-6 rounded-full bg-brand-100 text-brand-700 text-xs font-bold flex items-center justify-center">
                      {i + 1}
                    </span>
                    <span className="text-slate-600 pt-0.5">{s}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
          {article.context_tags?.length > 0 && (
            <div className="flex gap-1.5 flex-wrap mt-3 pt-3 border-t border-slate-100">
              {article.context_tags.map((t, i) => (
                <span key={i} className="badge bg-slate-100 text-slate-500">#{t}</span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function SkeletonCard() {
  return (
    <div className="card px-5 py-4">
      <div className="flex items-center gap-3">
        <div className="skeleton w-7 h-7 rounded" />
        <div className="flex-1 space-y-2">
          <div className="skeleton h-4 w-3/5 rounded" />
          <div className="skeleton h-3 w-1/4 rounded" />
        </div>
      </div>
    </div>
  )
}

export default function Portal() {
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [activeCategory, setActiveCategory] = useState('All')
  const navigate = useNavigate()

  useEffect(() => {
    api.get('/articles/')
      .then(r => setArticles(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const categories = ['All', ...new Set(articles.map(a => a.category))]

  const filtered = articles.filter(a => {
    const matchCat = activeCategory === 'All' || a.category === activeCategory
    const q = search.toLowerCase()
    const matchSearch = !q || a.title.toLowerCase().includes(q) || a.content.toLowerCase().includes(q)
    return matchCat && matchSearch
  })

  return (
    <Layout>
      <div className="max-w-4xl mx-auto p-6">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-slate-900 mb-1 flex items-center gap-2">
            <BookOpen size={22} className="text-brand-600" />
            IT Support Portal
          </h1>
          <p className="text-slate-500">Browse FAQs, policies, and guides. Can't find the answer? Chat with the agent.</p>
        </div>

        {/* Info cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-8">
          <InfoCard icon={<MapPin size={15} />} title="Helpdesk Location" color="blue">
            <p className="text-sm text-slate-600">Indira Nooyi Cabin — first cabin on the left, right wing</p>
          </InfoCard>
          <InfoCard icon={<Clock size={15} />} title="Support Hours" color="green">
            <p className="text-sm text-slate-600">8 AM – 8 PM, Mon–Sat (hackathon period)</p>
          </InfoCard>
          <InfoCard icon={<Zap size={15} />} title="Need Instant Help?" color="orange">
            <button
              onClick={() => navigate('/')}
              className="flex items-center gap-1.5 text-sm font-medium text-amber-700 hover:text-amber-800 transition-colors mt-0.5"
            >
              Chat with IT Agent <ArrowRight size={13} />
            </button>
          </InfoCard>
        </div>

        {/* Search */}
        <div className="relative mb-4">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search FAQs, policies, guides…"
            className="input pl-10 py-3 text-sm"
          />
          {search && (
            <button
              onClick={() => setSearch('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 text-xs"
            >
              Clear
            </button>
          )}
        </div>

        {/* Category pills */}
        <div className="flex gap-2 flex-wrap mb-6">
          {categories.map(c => (
            <button
              key={c}
              onClick={() => setActiveCategory(c)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition-all border ${
                activeCategory === c
                  ? 'bg-brand-600 text-white border-brand-600 shadow-soft'
                  : 'bg-white text-slate-600 border-slate-200 hover:border-brand-300 hover:text-brand-600'
              }`}
            >
              {CATEGORY_ICONS[c] && c !== 'All' ? `${CATEGORY_ICONS[c]} ` : ''}{c}
              {c === activeCategory && articles.length > 0 && (
                <span className="ml-1.5 opacity-70">
                  {c === 'All' ? articles.length : articles.filter(a => a.category === c).length}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Results count */}
        {!loading && search && (
          <p className="text-sm text-slate-500 mb-4 animate-fade-in">
            {filtered.length} result{filtered.length !== 1 ? 's' : ''} for "{search}"
          </p>
        )}

        {/* Article list */}
        <div className="space-y-2">
          {loading ? (
            Array(5).fill(0).map((_, i) => <SkeletonCard key={i} />)
          ) : filtered.length === 0 ? (
            <div className="text-center py-16 animate-fade-in">
              <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mx-auto mb-3">
                <Search size={20} className="text-slate-400" />
              </div>
              <p className="font-medium text-slate-700 mb-1">No articles found</p>
              <p className="text-sm text-slate-400 mb-4">Try a different search or browse all categories</p>
              <button
                onClick={() => navigate('/')}
                className="btn-primary"
              >
                <MessageSquare size={14} /> Ask the IT Agent
              </button>
            </div>
          ) : (
            filtered.map(a => <ArticleCard key={a.id} article={a} />)
          )}
        </div>
      </div>
    </Layout>
  )
}
