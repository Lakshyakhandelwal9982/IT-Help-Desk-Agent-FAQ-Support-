import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import {
  MessageSquare, BookOpen, CheckSquare, AlertTriangle,
  BarChart2, FileText, Wrench, LogOut, Home, Zap,
  Shield, ChevronRight, ShieldCheck, Inbox,
} from 'lucide-react'

const NAV = [
  { to: '/',             icon: MessageSquare, label: 'Chat',             roles: ['all'],       color: 'text-violet-400' },
  { to: '/portal',       icon: Home,          label: 'IT Portal',        roles: ['all'],       color: 'text-sky-400' },
  { to: '/resources',    icon: ShieldCheck,   label: 'Resource Registry',roles: ['all'],       color: 'text-indigo-400' },
  { to: '/my-approvals', icon: Inbox,         label: 'My Approvals',     roles: ['all'],       color: 'text-amber-400' },
  { to: '/admin',      icon: BookOpen,      label: 'Knowledge Base',   roles: ['it_content_owner', 'it_operations_lead', 'it_platform_engineer'], color: 'text-emerald-400' },
  { to: '/approvals',  icon: CheckSquare,   label: 'Approvals',        roles: ['it_operations_lead', 'it_platform_engineer'], color: 'text-amber-400' },
  { to: '/escalations',icon: AlertTriangle, label: 'Escalations',      roles: ['it_support_agent', 'it_operations_lead', 'it_operations_manager', 'it_platform_engineer'], color: 'text-rose-400' },
  { to: '/analytics',  icon: BarChart2,     label: 'Analytics',        roles: ['it_operations_manager', 'it_operations_lead', 'it_platform_engineer', 'it_content_owner'], color: 'text-brand-400' },
  { to: '/audit',      icon: Shield,        label: 'Audit Log',        roles: ['it_operations_manager', 'it_platform_engineer'], color: 'text-slate-400' },
  { to: '/tools',      icon: Wrench,        label: 'Tool Builder',     roles: ['it_platform_engineer'], color: 'text-purple-400' },
]

const ROLE_LABELS = {
  user:                   'Employee',
  it_content_owner:       'Content Owner',
  it_operations_lead:     'Ops Lead',
  it_support_agent:       'Support Agent',
  it_operations_manager:  'Ops Manager',
  it_platform_engineer:   'Platform Engineer',
}

function Avatar({ name, size = 'md' }) {
  const initials = name?.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase() || 'IT'
  const sz = size === 'sm' ? 'w-7 h-7 text-xs' : 'w-9 h-9 text-sm'
  return (
    <div className={`${sz} rounded-full bg-gradient-to-br from-brand-500 to-violet-600 flex items-center justify-center text-white font-bold flex-shrink-0 ring-2 ring-white/10`}>
      {initials}
    </div>
  )
}

export default function Layout({ children }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const visible = NAV.filter(n => n.roles.includes('all') || n.roles.includes(user?.role))

  const handleLogout = () => { logout(); navigate('/login') }

  return (
    <div className="flex h-screen bg-slate-50 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 flex flex-col border-r border-slate-800 flex-shrink-0">
        {/* Brand */}
        <div className="px-5 py-5 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl gradient-brand flex items-center justify-center shadow-lg flex-shrink-0">
              <Zap size={16} className="text-white" />
            </div>
            <div className="min-w-0">
              <h1 className="font-bold text-white text-sm leading-tight truncate">IT Help Desk</h1>
              <p className="text-xs text-slate-500 mt-0.5 font-mono">AG-IT-0426-001</p>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto scrollbar-thin">
          {visible.map(({ to, icon: Icon, label, color }) => (
            <NavLink
              key={to} to={to} end={to === '/'}
              className={({ isActive }) =>
                `group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all duration-150 ${
                  isActive
                    ? 'bg-white/10 text-white font-medium'
                    : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon size={16} className={`flex-shrink-0 ${isActive ? color : 'text-slate-500 group-hover:text-slate-400'} transition-colors`} />
                  <span className="flex-1">{label}</span>
                  {isActive && <ChevronRight size={12} className="text-slate-500 opacity-0 group-hover:opacity-100 transition-opacity" />}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        {/* User footer */}
        <div className="px-3 py-4 border-t border-slate-800">
          <div className="flex items-center gap-3 px-2 mb-3">
            <Avatar name={user?.name} />
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium text-slate-200 truncate">{user?.name}</div>
              <div className="text-xs text-slate-500 truncate">{ROLE_LABELS[user?.role] || user?.role}</div>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 w-full px-3 py-2 text-xs text-slate-500 hover:text-rose-400 hover:bg-white/5 rounded-lg transition-all duration-150"
          >
            <LogOut size={13} />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto scrollbar-thin bg-slate-50">
        {children}
      </main>
    </div>
  )
}
