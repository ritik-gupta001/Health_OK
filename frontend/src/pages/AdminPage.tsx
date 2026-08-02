import React, { useEffect, useState } from 'react'
import {
    Users, MessageSquare, Shield, AlertTriangle,
    TrendingUp, Activity, Server, Loader2, RefreshCw,
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import toast from 'react-hot-toast'
import { adminAPI } from '../lib/api'

interface Stats {
    total_users: number
    total_messages: number
    guardrail_triggers: number
}

interface GuardrailEvent {
    id: string
    trigger_name: string
    severity: string
    action_taken?: string
    created_at: string
}

const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
    const cls: Record<string, string> = {
        critical: 'badge--danger',
        high: 'badge--warning',
        medium: 'badge--info',
        low: 'badge--success',
    }
    return <span className={`badge ${cls[severity] || 'badge--info'}`}>{severity}</span>
}

const AdminPage: React.FC = () => {
    const [stats, setStats] = useState<Stats | null>(null)
    const [events, setEvents] = useState<GuardrailEvent[]>([])
    const [loading, setLoading] = useState(true)

    const load = async () => {
        setLoading(true)
        try {
            const [{ data: s }, { data: e }] = await Promise.all([
                adminAPI.getStats(),
                adminAPI.getGuardrailEvents(),
            ])
            setStats(s)
            setEvents(e)
        } catch {
            toast.error('Failed to load admin data')
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => { load() }, [])

    // Group events by guardrail name for chart
    const chartData = events.reduce<Record<string, number>>((acc, e) => {
        acc[e.trigger_name] = (acc[e.trigger_name] || 0) + 1
        return acc
    }, {})
    const barData = Object.entries(chartData).map(([name, count]) => ({ name, count }))

    if (loading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
                <Loader2 size={32} className="animate-spin" style={{ color: 'var(--c-teal-400)' }} />
            </div>
        )
    }

    return (
        <div style={{ padding: 24, maxWidth: 1100, margin: '0 auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 32 }}>
                <div>
                    <h1 style={{ marginBottom: 4 }}>
                        <span className="gradient-text">Admin</span> Dashboard
                    </h1>
                    <p style={{ color: 'var(--c-text-secondary)' }}>Platform analytics, guardrail events, and system health</p>
                </div>
                <button className="btn btn--ghost btn--sm" onClick={load}>
                    <RefreshCw size={14} />
                    Refresh
                </button>
            </div>

            {/* Stats */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 16, marginBottom: 32 }} className="stagger-children">
                {[
                    { label: 'Total Users', value: stats?.total_users ?? 0, icon: <Users size={20} style={{ color: '#14b8a6' }} />, color: '#14b8a6' },
                    { label: 'Total Messages', value: stats?.total_messages ?? 0, icon: <MessageSquare size={20} style={{ color: '#38bdf8' }} />, color: '#38bdf8' },
                    { label: 'Guardrail Triggers', value: stats?.guardrail_triggers ?? 0, icon: <Shield size={20} style={{ color: '#a855f7' }} />, color: '#a855f7' },
                    { label: 'System Status', value: 'Healthy', icon: <Server size={20} style={{ color: '#22c55e' }} />, color: '#22c55e' },
                ].map(({ label, value, icon, color }) => (
                    <div key={label} className="stat-card">
                        <div style={{
                            width: 44, height: 44, borderRadius: 'var(--r-md)',
                            background: `${color}20`, border: `1px solid ${color}40`,
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            marginBottom: 16,
                        }}>
                            {icon}
                        </div>
                        <div style={{ fontSize: '2rem', fontWeight: 800, color, letterSpacing: '-0.03em' }}>{value}</div>
                        <div style={{ color: 'var(--c-text-secondary)', fontWeight: 600, fontSize: '0.85rem', marginTop: 4 }}>{label}</div>
                    </div>
                ))}
            </div>

            {/* Guardrail Chart */}
            {barData.length > 0 && (
                <div className="card animate-fade-in" style={{ marginBottom: 24 }}>
                    <h3 style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
                        <Shield size={18} style={{ color: 'var(--c-teal-400)' }} />
                        Guardrail Triggers by Type
                    </h3>
                    <ResponsiveContainer width="100%" height={220}>
                        <BarChart data={barData} margin={{ left: -20 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                            <XAxis dataKey="name" stroke="var(--c-text-muted)" fontSize={11} tick={{ fill: 'var(--c-text-muted)' }} />
                            <YAxis stroke="var(--c-text-muted)" fontSize={11} tick={{ fill: 'var(--c-text-muted)' }} />
                            <Tooltip
                                contentStyle={{
                                    background: 'var(--c-bg-card)',
                                    border: '1px solid var(--c-border)',
                                    borderRadius: 'var(--r-md)',
                                    color: 'var(--c-text-primary)',
                                }}
                            />
                            <Bar dataKey="count" fill="url(#barGrad)" radius={[4, 4, 0, 0]} />
                            <defs>
                                <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
                                    <stop offset="0%" stopColor="#14b8a6" />
                                    <stop offset="100%" stopColor="#0ea5e9" />
                                </linearGradient>
                            </defs>
                        </BarChart>
                    </ResponsiveContainer>
                </div>
            )}

            {/* Events Table */}
            <div className="card animate-fade-in">
                <h3 style={{ marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                    <AlertTriangle size={18} style={{ color: 'var(--c-amber-400)' }} />
                    Recent Guardrail Events
                    <span className="badge badge--info" style={{ marginLeft: 4 }}>{events.length}</span>
                </h3>
                {events.length === 0 ? (
                    <div style={{ textAlign: 'center', padding: 32, color: 'var(--c-text-muted)' }}>
                        <Shield size={32} style={{ margin: '0 auto 8px' }} />
                        <p>No guardrail events recorded yet</p>
                    </div>
                ) : (
                    <div style={{ overflowX: 'auto' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
                            <thead>
                                <tr style={{ borderBottom: '1px solid var(--c-border)' }}>
                                    {['Trigger', 'Severity', 'Action', 'Time'].map(h => (
                                        <th key={h} style={{ padding: '10px 12px', textAlign: 'left', color: 'var(--c-text-muted)', fontWeight: 600, fontSize: '0.78rem' }}>
                                            {h}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {events.slice(0, 20).map((e, i) => (
                                    <tr key={e.id} style={{ borderBottom: '1px solid var(--c-border)', transition: 'background 0.15s' }}
                                        onMouseEnter={ev => (ev.currentTarget.style.background = 'var(--c-bg-hover)')}
                                        onMouseLeave={ev => (ev.currentTarget.style.background = 'transparent')}
                                    >
                                        <td style={{ padding: '10px 12px', fontWeight: 600, fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}>
                                            {e.trigger_name}
                                        </td>
                                        <td style={{ padding: '10px 12px' }}>
                                            <SeverityBadge severity={e.severity} />
                                        </td>
                                        <td style={{ padding: '10px 12px', color: 'var(--c-text-secondary)' }}>
                                            {e.action_taken || '—'}
                                        </td>
                                        <td style={{ padding: '10px 12px', color: 'var(--c-text-muted)', fontSize: '0.78rem' }}>
                                            {new Date(e.created_at).toLocaleString()}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    )
}

export default AdminPage
