import { useState, useEffect } from 'react'
import {
  BarChart2, TrendingUp, AlertTriangle, Star,
  BookOpen, Search, Activity, RefreshCw,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

function StatCard({ icon: Icon, label, value, sub, color = 'brand', loading }) {
  const variants = {
    brand:  { bg: 'bg-brand-50',   icon: 'text-brand-600',   val: 'text-brand-700' },
    green:  { bg: 'bg-emerald-50', icon: 'text-emerald-600', val: 'text-emerald-700' },
    orange: { bg: 'bg-amber-50',   icon: 'text-amber-600',   val: 'text-amber-700' },
    yellow: { bg: 'bg-yellow-50',  icon: 'text-yellow-600',  val: 'text-yellow-700' },
    red:    { bg: 'bg-red-50',     icon: 'text-red-600',     val: 'text-red-700' },
  }
  const v = variants[color] || variants.brand

  if (loading) {
    return (
      <div className="card p-5">
        <div className="skeleton w-9 h-9 rounded-lg mb-3" />
        <div className="skeleton h-7 w-16 rounded mb-1.5" />
        <div className="skeleton h-4 w-24 rounded" />
      </div>
    )
  }

  return (
    <div className="card p-5 hover:shadow-panel transition-shadow">
      <div className={`w-9 h-9 rounded-lg ${v.bg} flex items-center justify-center mb-3`}>
        <Icon size={17} className={v.icon} />
      </div>
      <div className={`text-2xl font-bold ${v.val} mb-0.5`}>{value ?? '—'}</div>
      <div className="text-sm text-slate-600">{label}</div>
      {sub && <div className="text-xs text-slate-400 mt-0.5">{sub}</div>}
    </div>
  )
}

function HorizontalBar({ label, count, max, rank }) {
  const pct = max > 0 ? Math.max((count / max) * 100, 3) : 0
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-slate-400 w-4 text-right flex-shrink-0">{rank}</span>
      <div className="w-28 text-xs text-slate-700 truncate flex-shrink-0">{label}</div>
      <div className="flex-1 bg-slate-100 rounded-full h-2 overflow-hidden">
        <div
          className="bg-brand-500 h-2 rounded-full transition-all duration-700 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs font-medium text-slate-600 w-6 text-right flex-shrink-0">{count}</span>
    </div>
  )
}

function GapRow({ query, frequency, rank }) {
  const danger = frequency >= 5
  return (
    <div className="flex items-center gap-3 py-2.5 border-b border-slate-100 last:border-0">
      <span className="text-xs text-slate-400 w-5 text-right flex-shrink-0">{rank}</span>
      <p className="flex-1 text-sm text-slate-700 truncate">{query}</p>
      <span className={`badge flex-shrink-0 ${
        danger
          ? 'bg-red-50 text-red-700 border border-red-200'
          : 'bg-amber-50 text-amber-700 border border-amber-200'
      }`}>
        {frequency}×
      </span>
    </div>
  )
}

export default function Analytics() {
  const [period, setPeriod] = useState(7)
  const [summary, setSummary] = useState(null)
  const [gaps, setGaps] = useState(null)
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)

  const load = async (showRefresh = false) => {
    if (showRefresh) setRefreshing(true)
    else setLoading(true)
    try {
      const [s, g, h] = await Promise.all([
        api.get(`/analytics/summary?days=${period}`),
        api.get(`/analytics/gaps?days=${period}`),
        api.get('/analytics/content-health'),
      ])
      setSummary(s.data)
      setGaps(g.data)
      setHealth(h.data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => { load() }, [period])

  return (
    <Layout>
      <div className="max-w-5xl mx-auto p-6">
        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">
              <BarChart2 size={20} className="text-brand-600" />
              Analytics
            </h1>
            <p className="page-subtitle">Helpdesk performance and knowledge gap insights</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => load(true)}
              disabled={refreshing}
              className="btn-secondary p-2"
              title="Refresh"
            >
              <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} />
            </button>
            <div className="flex bg-white border border-slate-200 rounded-lg p-0.5 gap-0.5 shadow-soft">
              {[7, 14, 30].map(d => (
                <button
                  key={d}
                  onClick={() => setPeriod(d)}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all ${
                    period === d
                      ? 'bg-brand-600 text-white shadow-soft'
                      : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {d}d
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-5">
          {/* KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              loading={loading}
              icon={Activity}
              label="Total Queries"
              value={summary?.total_queries}
              sub={`Last ${period} days`}
              color="brand"
            />
            <StatCard
              loading={loading}
              icon={TrendingUp}
              label="Resolution Rate"
              value={summary?.resolution_rate != null ? `${summary.resolution_rate}%` : null}
              sub={summary ? `${summary.resolved} resolved` : null}
              color="green"
            />
            <StatCard
              loading={loading}
              icon={AlertTriangle}
              label="Escalation Rate"
              value={summary?.escalation_rate != null ? `${summary.escalation_rate}%` : null}
              sub={summary ? `${summary.escalated} escalated` : null}
              color="orange"
            />
            <StatCard
              loading={loading}
              icon={Star}
              label="Avg Satisfaction"
              value={summary?.avg_satisfaction ? `${summary.avg_satisfaction}/5` : null}
              sub="Based on ratings"
              color="yellow"
            />
          </div>

          {/* Two-column row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Top Categories */}
            <div className="card p-5">
              <h3 className="font-semibold text-slate-900 mb-4 flex items-center gap-2">
                <BookOpen size={15} className="text-brand-500" />
                Top Query Categories
              </h3>
              {loading ? (
                <div className="space-y-3">
                  {Array(5).fill(0).map((_, i) => (
                    <div key={i} className="flex items-center gap-3">
                      <div className="skeleton h-3 w-8 rounded" />
                      <div className="skeleton h-3 w-24 rounded" />
                      <div className="flex-1 skeleton h-2 rounded-full" />
                      <div className="skeleton h-3 w-5 rounded" />
                    </div>
                  ))}
                </div>
              ) : summary?.by_category?.length > 0 ? (
                <div className="space-y-3">
                  {summary.by_category.map((c, i) => (
                    <HorizontalBar
                      key={i}
                      label={c.category}
                      count={c.count}
                      max={summary.by_category[0].count}
                      rank={i + 1}
                    />
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-400 py-6 text-center">No query data yet.</p>
              )}
            </div>

            {/* Content Health */}
            <div className="card p-5">
              <h3 className="font-semibold text-slate-900 mb-4 flex items-center gap-2">
                <Activity size={15} className="text-emerald-500" />
                Content Health
              </h3>
              {loading ? (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    {Array(4).fill(0).map((_, i) => (
                      <div key={i} className="skeleton h-16 rounded-lg" />
                    ))}
                  </div>
                </div>
              ) : health ? (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-2.5">
                    {Object.entries(health.status_counts || {}).map(([status, count]) => {
                      const colors = {
                        published: 'bg-emerald-50 text-emerald-700 border-emerald-200',
                        draft:     'bg-slate-50 text-slate-600 border-slate-200',
                        rejected:  'bg-red-50 text-red-700 border-red-200',
                        pending_review: 'bg-amber-50 text-amber-700 border-amber-200',
                      }
                      return (
                        <div key={status} className={`border rounded-lg p-3 text-center ${colors[status] || 'bg-slate-50 border-slate-200'}`}>
                          <div className="text-xl font-bold">{count}</div>
                          <div className="text-xs capitalize mt-0.5">{status.replace(/_/g, ' ')}</div>
                        </div>
                      )
                    })}
                  </div>
                  {health.overdue_for_review > 0 && (
                    <div className="flex items-start gap-2 bg-orange-50 border border-orange-200 rounded-lg px-3 py-2.5 text-sm text-orange-700">
                      <AlertTriangle size={14} className="flex-shrink-0 mt-0.5" />
                      <span>
                        <strong>{health.overdue_for_review}</strong> article{health.overdue_for_review !== 1 ? 's' : ''} overdue for review
                      </span>
                    </div>
                  )}
                  {health.low_satisfaction_articles?.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">Low Satisfaction</p>
                      {health.low_satisfaction_articles.map(a => (
                        <div key={a.id} className="flex justify-between items-center text-sm py-1.5 border-b border-slate-100 last:border-0">
                          <span className="truncate flex-1 text-slate-700 mr-2">{a.title}</span>
                          <span className="text-amber-500 font-medium flex-shrink-0">★ {a.avg_rating}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-slate-400 py-6 text-center">No content data.</p>
              )}
            </div>
          </div>

          {/* Knowledge Gap Log */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-1">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <Search size={15} className="text-rose-500" />
                Knowledge Gap Log
              </h3>
              {!loading && gaps && (
                <span className="badge bg-rose-50 text-rose-700 border border-rose-200">
                  {gaps.total_unmatched ?? 0} unmatched
                </span>
              )}
            </div>
            <p className="text-xs text-slate-400 mb-4">Queries the agent couldn't answer in the last {period} days</p>

            {loading ? (
              <div className="space-y-1">
                {Array(6).fill(0).map((_, i) => (
                  <div key={i} className="flex items-center gap-3 py-2.5">
                    <div className="skeleton h-3 w-5 rounded" />
                    <div className="skeleton h-4 flex-1 rounded" style={{ width: `${60 + Math.random() * 30}%` }} />
                    <div className="skeleton h-5 w-10 rounded-full" />
                  </div>
                ))}
              </div>
            ) : gaps?.top_gaps?.length > 0 ? (
              <div>
                {gaps.top_gaps.slice(0, 15).map((g, i) => (
                  <GapRow key={i} query={g.query} frequency={g.frequency} rank={i + 1} />
                ))}
                {gaps.total_unmatched > 15 && (
                  <p className="text-xs text-slate-400 mt-3 text-center">
                    +{gaps.total_unmatched - 15} more unmatched queries
                  </p>
                )}
              </div>
            ) : (
              <div className="text-center py-8">
                <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center mx-auto mb-2">
                  <TrendingUp size={18} className="text-emerald-600" />
                </div>
                <p className="text-sm font-medium text-slate-700">No knowledge gaps!</p>
                <p className="text-xs text-slate-400 mt-0.5">Great knowledge base coverage for this period.</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  )
}
