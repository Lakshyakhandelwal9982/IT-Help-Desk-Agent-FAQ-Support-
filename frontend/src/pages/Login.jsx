import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { Zap, Eye, EyeOff, ArrowRight, Loader2 } from 'lucide-react'

const DEMO_ACCOUNTS = [
  { label: 'Employee',         email: 'user@example.com',      password: 'user123',      color: 'bg-slate-100 text-slate-700' },
  { label: 'Content Owner',    email: 'content@example.com',   password: 'content123',   color: 'bg-emerald-50 text-emerald-700' },
  { label: 'Ops Lead',         email: 'opslead@example.com',   password: 'opslead123',   color: 'bg-amber-50 text-amber-700' },
  { label: 'Support Agent',    email: 'agent@example.com',     password: 'agent123',     color: 'bg-sky-50 text-sky-700' },
  { label: 'Ops Manager',      email: 'manager@example.com',   password: 'manager123',   color: 'bg-violet-50 text-violet-700' },
  { label: 'Platform Engineer',email: 'engineer@example.com',  password: 'engineer123',  color: 'bg-rose-50 text-rose-700' },
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      navigate('/')
    } catch {
      setError('Invalid email or password. Try a demo account below.')
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = (acc) => {
    setEmail(acc.email)
    setPassword(acc.password)
    setError('')
  }

  return (
    <div className="min-h-screen flex">
      {/* Left panel — branding */}
      <div className="hidden lg:flex w-1/2 bg-slate-900 flex-col justify-between p-12 relative overflow-hidden">
        {/* Background decoration */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute -top-40 -right-40 w-96 h-96 rounded-full bg-brand-600/10 blur-3xl" />
          <div className="absolute -bottom-40 -left-40 w-96 h-96 rounded-full bg-violet-600/10 blur-3xl" />
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-80 h-80 rounded-full bg-sky-600/5 blur-3xl" />
        </div>

        <div className="relative z-10">
          <div className="flex items-center gap-3 mb-12">
            <div className="w-10 h-10 rounded-xl gradient-brand flex items-center justify-center shadow-lg">
              <Zap size={18} className="text-white" />
            </div>
            <span className="font-bold text-white text-lg">IT Help Desk Agent</span>
          </div>
          <h2 className="text-4xl font-bold text-white leading-tight mb-4">
            Your AI-powered<br />
            <span className="gradient-text">IT support</span><br />
            is here.
          </h2>
          <p className="text-slate-400 text-lg leading-relaxed max-w-sm">
            Instant answers, guided troubleshooting, and smart escalation — all in one place.
          </p>
        </div>

        <div className="relative z-10 space-y-4">
          {[
            { icon: '⚡', title: 'Instant RAG answers', sub: 'Finds the right article in milliseconds' },
            { icon: '🔧', title: 'Step-by-step guidance', sub: 'Walk through fixes one step at a time' },
            { icon: '🛡️', title: 'Role-based access',    sub: '6 roles — full audit trail on every action' },
          ].map(f => (
            <div key={f.title} className="flex items-start gap-3">
              <span className="text-xl mt-0.5">{f.icon}</span>
              <div>
                <p className="text-sm font-medium text-white">{f.title}</p>
                <p className="text-xs text-slate-500">{f.sub}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Right panel — login form */}
      <div className="flex-1 flex items-center justify-center p-8 bg-slate-50">
        <div className="w-full max-w-md animate-fade-in">
          {/* Mobile logo */}
          <div className="flex lg:hidden items-center gap-2 mb-8">
            <div className="w-8 h-8 rounded-lg gradient-brand flex items-center justify-center">
              <Zap size={14} className="text-white" />
            </div>
            <span className="font-bold text-slate-800">IT Help Desk Agent</span>
          </div>

          <h1 className="text-2xl font-bold text-slate-900 mb-1">Sign in</h1>
          <p className="text-sm text-slate-500 mb-8">Enter your credentials to continue</p>

          <form onSubmit={handleSubmit} className="space-y-4 mb-6">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Email address</label>
              <input
                type="email" value={email} onChange={e => setEmail(e.target.value)} required
                className="input"
                placeholder="you@company.com"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <input
                  type={showPass ? 'text' : 'password'}
                  value={password} onChange={e => setPassword(e.target.value)} required
                  className="input pr-10"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowPass(s => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
                >
                  {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2 px-3 py-2.5 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700 animate-fade-in">
                <span className="mt-0.5">⚠</span>
                <span>{error}</span>
              </div>
            )}

            <button
              type="submit" disabled={loading}
              className="btn-primary w-full justify-center py-2.5 text-base"
            >
              {loading
                ? <><Loader2 size={16} className="animate-spin" /> Signing in…</>
                : <><span>Sign In</span><ArrowRight size={16} /></>
              }
            </button>
          </form>

          {/* Demo accounts */}
          <div className="border border-slate-200 rounded-xl p-4 bg-white shadow-soft">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">Demo Accounts</p>
            <div className="grid grid-cols-2 gap-1.5">
              {DEMO_ACCOUNTS.map(acc => (
                <button
                  key={acc.email}
                  onClick={() => fillDemo(acc)}
                  className={`${acc.color} text-left px-2.5 py-2 rounded-lg text-xs font-medium hover:opacity-80 transition-opacity`}
                >
                  <div className="font-semibold">{acc.label}</div>
                  <div className="opacity-70 mt-0.5 font-normal truncate">{acc.email}</div>
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-400 mt-2.5 text-center">Click any role to fill credentials, then sign in</p>
          </div>
        </div>
      </div>
    </div>
  )
}
