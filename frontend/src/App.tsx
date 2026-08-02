import React from 'react'
import { Routes, Route, Navigate, NavLink, useNavigate } from 'react-router-dom'
import {
    MessageSquare, FileText, Activity, Settings,
    Shield, LogOut, Heart, ChevronRight, BarChart3, Menu,
} from 'lucide-react'
import { useAuthStore, useUIStore } from './store'
import LoginPage from './pages/LoginPage'
import ChatPage from './pages/ChatPage'
import DashboardPage from './pages/DashboardPage'
import ReportsPage from './pages/ReportsPage'
import AdminPage from './pages/AdminPage'

// ── Protected Route ─────────────────────────────────────────
const ProtectedRoute: React.FC<{ children: React.ReactNode; adminOnly?: boolean }> = ({
    children, adminOnly = false
}) => {
    const { isAuthenticated, user } = useAuthStore()
    if (!isAuthenticated) return <Navigate to="/login" replace />
    if (adminOnly && user?.role !== 'admin') return <Navigate to="/chat" replace />
    return <>{children}</>
}

// ── Sidebar ──────────────────────────────────────────────────
const NAV_ITEMS = [
    { to: '/chat', icon: MessageSquare, label: 'AI Chat' },
    { to: '/dashboard', icon: Activity, label: 'Health Dashboard' },
    { to: '/reports', icon: FileText, label: 'Medical Reports' },
]

const Sidebar: React.FC = () => {
    const { user, logout } = useAuthStore()
    const navigate = useNavigate()

    const handleLogout = () => {
        logout()
        navigate('/login')
    }

    return (
        <aside className="sidebar">
            {/* Logo */}
            <div style={{ padding: '24px 16px 16px', borderBottom: '1px solid var(--c-border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <div style={{
                        width: 40, height: 40, borderRadius: '50%',
                        background: 'linear-gradient(135deg, #14b8a6, #0ea5e9)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        flexShrink: 0,
                        boxShadow: '0 0 20px rgba(20,184,166,0.4)',
                    }}>
                        <Heart size={18} color="#fff" />
                    </div>
                    <div>
                        <div style={{ fontWeight: 800, letterSpacing: '-0.02em' }}>Health O.K.</div>
                        <div style={{ fontSize: '0.7rem', color: 'var(--c-teal-400)', fontWeight: 500 }}>
                            AI Healthcare Platform
                        </div>
                    </div>
                </div>
            </div>

            {/* Navigation */}
            <nav style={{ flex: 1, padding: '16px 12px', display: 'flex', flexDirection: 'column', gap: 4 }}>
                {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
                    <NavLink
                        key={to}
                        to={to}
                        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                    >
                        <Icon size={18} />
                        {label}
                    </NavLink>
                ))}

                {user?.role === 'admin' && (
                    <>
                        <div className="divider" style={{ margin: '8px 0' }} />
                        <NavLink
                            to="/admin"
                            className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                        >
                            <BarChart3 size={18} />
                            Admin Dashboard
                        </NavLink>
                    </>
                )}
            </nav>

            {/* Safety Status */}
            <div style={{ padding: '12px', borderTop: '1px solid var(--c-border)', borderBottom: '1px solid var(--c-border)' }}>
                <div style={{
                    background: 'rgba(20,184,166,0.08)',
                    border: '1px solid rgba(20,184,166,0.2)',
                    borderRadius: 'var(--r-md)',
                    padding: '10px 12px',
                }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                        <Shield size={14} style={{ color: 'var(--c-teal-400)' }} />
                        <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--c-teal-400)' }}>
                            Safety Systems Active
                        </span>
                    </div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--c-text-muted)', lineHeight: 1.5 }}>
                        10+ guardrails · RAG grounded · HITL enabled
                    </div>
                </div>
            </div>

            {/* User Profile */}
            <div style={{ padding: '12px' }}>
                <div style={{
                    display: 'flex', alignItems: 'center', gap: 10,
                    padding: '10px 8px', borderRadius: 'var(--r-md)',
                }}>
                    <div style={{
                        width: 36, height: 36, borderRadius: '50%', flexShrink: 0,
                        background: 'linear-gradient(135deg, #a855f7, #ec4899)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        fontSize: '0.9rem', fontWeight: 700, color: '#fff',
                    }}>
                        {user?.username?.charAt(0).toUpperCase() || '?'}
                    </div>
                    <div style={{ flex: 1, overflow: 'hidden' }}>
                        <div style={{ fontWeight: 600, fontSize: '0.85rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {user?.full_name || user?.username}
                        </div>
                        <div style={{ fontSize: '0.72rem', color: 'var(--c-text-muted)', textTransform: 'capitalize' }}>
                            {user?.role}
                        </div>
                    </div>
                    <button
                        onClick={handleLogout}
                        style={{
                            background: 'none', border: 'none', cursor: 'pointer',
                            color: 'var(--c-text-muted)', padding: 4, borderRadius: 6,
                            transition: 'color 0.2s',
                        }}
                        onMouseEnter={e => (e.currentTarget.style.color = 'var(--c-red-400)')}
                        onMouseLeave={e => (e.currentTarget.style.color = 'var(--c-text-muted)')}
                        title="Logout"
                    >
                        <LogOut size={16} />
                    </button>
                </div>
            </div>
        </aside>
    )
}

// ── App Layout ───────────────────────────────────────────────
const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>
        <Sidebar />
        <main style={{ flex: 1, overflow: 'auto', background: 'var(--c-bg-base)' }}>
            {children}
        </main>
    </div>
)

// ── App Root ─────────────────────────────────────────────────
const App: React.FC = () => {
    return (
        <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<Navigate to="/chat" replace />} />

            <Route
                path="/chat"
                element={
                    <ProtectedRoute>
                        <AppLayout>
                            <ChatPage />
                        </AppLayout>
                    </ProtectedRoute>
                }
            />
            <Route
                path="/dashboard"
                element={
                    <ProtectedRoute>
                        <AppLayout>
                            <DashboardPage />
                        </AppLayout>
                    </ProtectedRoute>
                }
            />
            <Route
                path="/reports"
                element={
                    <ProtectedRoute>
                        <AppLayout>
                            <ReportsPage />
                        </AppLayout>
                    </ProtectedRoute>
                }
            />
            <Route
                path="/admin"
                element={
                    <ProtectedRoute adminOnly>
                        <AppLayout>
                            <AdminPage />
                        </AppLayout>
                    </ProtectedRoute>
                }
            />

            {/* 404 */}
            <Route path="*" element={<Navigate to="/chat" replace />} />
        </Routes>
    )
}

export default App
