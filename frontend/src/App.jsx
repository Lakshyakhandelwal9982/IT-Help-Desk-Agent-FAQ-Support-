import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './hooks/useAuth'
import Login from './pages/Login'
import Chat from './pages/Chat'
import Portal from './pages/Portal'
import AdminConsole from './pages/AdminConsole'
import ApprovalQueue from './pages/ApprovalQueue'
import EscalationQueue from './pages/EscalationQueue'
import Analytics from './pages/Analytics'
import AuditLog from './pages/AuditLog'
import ToolBuilder from './pages/ToolBuilder'
import ResourceRegistry from './pages/ResourceRegistry'
import PendingApprovals from './pages/PendingApprovals'

const ROLE_ROUTES = {
  '/admin': ['it_content_owner', 'it_operations_lead', 'it_platform_engineer'],
  '/approvals': ['it_operations_lead', 'it_platform_engineer'],
  '/escalations': ['it_support_agent', 'it_operations_lead', 'it_operations_manager', 'it_platform_engineer'],
  '/analytics': ['it_operations_manager', 'it_operations_lead', 'it_platform_engineer', 'it_content_owner'],
  '/audit': ['it_operations_manager', 'it_platform_engineer'],
  '/tools': ['it_platform_engineer'],
  // /resources is open to all authenticated users (they register things they own)
}

function PrivateRoute({ children, path }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="min-h-screen flex items-center justify-center text-gray-400 text-sm">Loading...</div>
  if (!user) return <Navigate to="/login" replace />
  const allowed = ROLE_ROUTES[path]
  if (allowed && !allowed.includes(user.role)) return <Navigate to="/" replace />
  return children
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<PrivateRoute path="/"><Chat /></PrivateRoute>} />
      <Route path="/portal" element={<PrivateRoute path="/portal"><Portal /></PrivateRoute>} />
      <Route path="/admin" element={<PrivateRoute path="/admin"><AdminConsole /></PrivateRoute>} />
      <Route path="/approvals" element={<PrivateRoute path="/approvals"><ApprovalQueue /></PrivateRoute>} />
      <Route path="/escalations" element={<PrivateRoute path="/escalations"><EscalationQueue /></PrivateRoute>} />
      <Route path="/analytics" element={<PrivateRoute path="/analytics"><Analytics /></PrivateRoute>} />
      <Route path="/audit" element={<PrivateRoute path="/audit"><AuditLog /></PrivateRoute>} />
      <Route path="/tools" element={<PrivateRoute path="/tools"><ToolBuilder /></PrivateRoute>} />
      <Route path="/resources" element={<PrivateRoute path="/resources"><ResourceRegistry /></PrivateRoute>} />
      <Route path="/my-approvals" element={<PrivateRoute path="/my-approvals"><PendingApprovals /></PrivateRoute>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
