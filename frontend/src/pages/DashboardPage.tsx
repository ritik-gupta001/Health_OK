import React, { useEffect, useState } from 'react'
import {
    LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
    ResponsiveContainer, Area, AreaChart,
} from 'recharts'
import {
    Heart, Droplets, Weight, Thermometer, Activity,
    TrendingUp, TrendingDown, Minus, Plus, Zap,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { healthAPI } from '../lib/api'

interface VitalRecord {
    id: string
    recorded_at: string
    systolic_bp?: number
    diastolic_bp?: number
    heart_rate?: number
    blood_glucose?: number
    weight_kg?: number
    temperature_c?: number
    oxygen_saturation?: number
}

const MetricCard: React.FC<{
    label: string
    value: string | number | undefined
    unit: string
    icon: React.ReactNode
    trend?: 'up' | 'down' | 'stable'
    status?: 'normal' | 'warning' | 'danger'
    color: string
}> = ({ label, value, unit, icon, trend, status, color }) => (
    <div className="stat-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16 }}>
            <div style={{
                width: 44, height: 44, borderRadius: 'var(--r-md)',
                background: `${color}20`, border: `1px solid ${color}40`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}>
                {icon}
            </div>
            {trend && (
                <span style={{ color: trend === 'up' ? 'var(--c-red-400)' : trend === 'down' ? 'var(--c-blue-400)' : 'var(--c-green-400)' }}>
                    {trend === 'up' ? <TrendingUp size={18} /> : trend === 'down' ? <TrendingDown size={18} /> : <Minus size={18} />}
                </span>
            )}
        </div>
        <div className="stat-value" style={{ background: 'none', WebkitTextFillColor: color, color }}>
            {value ?? '—'}
        </div>
        <div style={{ color: 'var(--c-text-muted)', fontSize: '0.8rem', marginTop: 2 }}>{unit}</div>
        <div style={{ color: 'var(--c-text-secondary)', fontSize: '0.85rem', marginTop: 8, fontWeight: 600 }}>{label}</div>
        {status && (
            <span
                className={`badge ${status === 'normal' ? 'badge--success' : status === 'warning' ? 'badge--warning' : 'badge--danger'}`}
                style={{ marginTop: 8 }}
            >
                {status}
            </span>
        )}
    </div>
)

const CustomTooltip: React.FC<any> = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null
    return (
        <div style={{
            background: 'var(--c-bg-card)', border: '1px solid var(--c-border)',
            borderRadius: 'var(--r-md)', padding: '10px 14px', fontSize: '0.85rem',
        }}>
            <p style={{ color: 'var(--c-text-muted)', marginBottom: 6 }}>{label}</p>
            {payload.map((p: any, i: number) => (
                <p key={i} style={{ color: p.color, fontWeight: 600 }}>{p.name}: {p.value}</p>
            ))}
        </div>
    )
}

const DashboardPage: React.FC = () => {
    const [vitals, setVitals] = useState<VitalRecord[]>([])
    const [loading, setLoading] = useState(true)
    const [showForm, setShowForm] = useState(false)
    const [form, setForm] = useState({
        systolic_bp: '', diastolic_bp: '', heart_rate: '',
        blood_glucose: '', weight_kg: '', oxygen_saturation: '',
    })

    useEffect(() => {
        healthAPI.getVitals(30)
            .then(({ data }) => setVitals(data))
            .catch(() => toast.error('Failed to load vitals'))
            .finally(() => setLoading(false))
    }, [])

    const latest = vitals[0]

    // Compute BMI
    const bmi = latest?.weight_kg ? (latest.weight_kg / Math.pow(1.70, 2)).toFixed(1) : undefined
    const bmiCategory = bmi
        ? +bmi < 18.5 ? 'Underweight' : +bmi < 25 ? 'Normal' : +bmi < 30 ? 'Overweight' : 'Obese'
        : undefined

    const chartData = vitals
        .slice()
        .reverse()
        .map((v) => ({
            date: new Date(v.recorded_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
            'Systolic BP': v.systolic_bp,
            'Diastolic BP': v.diastolic_bp,
            'Heart Rate': v.heart_rate,
            'Blood Glucose': v.blood_glucose,
            'Weight': v.weight_kg,
        }))

    const handleSubmitVital = async () => {
        const payload: Record<string, number> = {}
        Object.entries(form).forEach(([k, v]) => {
            if (v !== '') payload[k] = parseFloat(v)
        })
        try {
            const { data } = await healthAPI.recordVital(payload)
            setVitals([data, ...vitals])
            setShowForm(false)
            setForm({ systolic_bp: '', diastolic_bp: '', heart_rate: '', blood_glucose: '', weight_kg: '', oxygen_saturation: '' })
            toast.success('Vital recorded!')
        } catch (err: any) {
            toast.error(err?.response?.data?.detail || 'Failed to record vital')
        }
    }

    return (
        <div style={{ padding: 24, maxWidth: 1100, margin: '0 auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 32 }} className="animate-fade-in">
                <div>
                    <h1 style={{ marginBottom: 4 }}>
                        <span className="gradient-text">Health</span> Dashboard
                    </h1>
                    <p style={{ color: 'var(--c-text-secondary)' }}>Track your vitals and health trends over time</p>
                </div>
                <button className="btn btn--primary" onClick={() => setShowForm(!showForm)}>
                    <Plus size={16} />
                    Record Vital
                </button>
            </div>

            {/* Record Vital Form */}
            {showForm && (
                <div className="card animate-fade-in" style={{ marginBottom: 24 }}>
                    <h3 style={{ marginBottom: 16 }}>Record New Measurement</h3>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: 16 }}>
                        {[
                            { key: 'systolic_bp', label: 'Systolic BP (mmHg)' },
                            { key: 'diastolic_bp', label: 'Diastolic BP (mmHg)' },
                            { key: 'heart_rate', label: 'Heart Rate (bpm)' },
                            { key: 'blood_glucose', label: 'Blood Glucose (mg/dL)' },
                            { key: 'weight_kg', label: 'Weight (kg)' },
                            { key: 'oxygen_saturation', label: 'SpO2 (%)' },
                        ].map(({ key, label }) => (
                            <div key={key}>
                                <label className="label">{label}</label>
                                <input
                                    type="number"
                                    className="input"
                                    placeholder="Enter value"
                                    value={form[key as keyof typeof form]}
                                    onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                                />
                            </div>
                        ))}
                    </div>
                    <div style={{ display: 'flex', gap: 12, marginTop: 16 }}>
                        <button className="btn btn--primary" onClick={handleSubmitVital}>Save</button>
                        <button className="btn btn--ghost" onClick={() => setShowForm(false)}>Cancel</button>
                    </div>
                </div>
            )}

            {/* Metric Cards */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 16, marginBottom: 32 }} className="stagger-children">
                <MetricCard
                    label="Blood Pressure"
                    value={latest ? `${latest.systolic_bp}/${latest.diastolic_bp}` : undefined}
                    unit="mmHg"
                    icon={<Heart size={20} style={{ color: '#ef4444' }} />}
                    color="#ef4444"
                    status={
                        latest?.systolic_bp
                            ? latest.systolic_bp > 140 ? 'danger' : latest.systolic_bp > 130 ? 'warning' : 'normal'
                            : undefined
                    }
                />
                <MetricCard
                    label="Heart Rate"
                    value={latest?.heart_rate}
                    unit="bpm"
                    icon={<Activity size={20} style={{ color: '#f97316' }} />}
                    color="#f97316"
                    status={
                        latest?.heart_rate
                            ? latest.heart_rate > 100 || latest.heart_rate < 50 ? 'warning' : 'normal'
                            : undefined
                    }
                />
                <MetricCard
                    label="Blood Glucose"
                    value={latest?.blood_glucose}
                    unit="mg/dL"
                    icon={<Droplets size={20} style={{ color: '#38bdf8' }} />}
                    color="#38bdf8"
                    status={
                        latest?.blood_glucose
                            ? latest.blood_glucose > 126 ? 'danger' : latest.blood_glucose > 100 ? 'warning' : 'normal'
                            : undefined
                    }
                />
                <MetricCard
                    label="Weight"
                    value={latest?.weight_kg}
                    unit="kg"
                    icon={<Weight size={20} style={{ color: '#a855f7' }} />}
                    color="#a855f7"
                />
                <MetricCard
                    label="BMI"
                    value={bmi}
                    unit={bmiCategory || ''}
                    icon={<Zap size={20} style={{ color: '#14b8a6' }} />}
                    color="#14b8a6"
                    status={
                        bmi
                            ? +bmi < 18.5 || +bmi >= 30 ? 'warning' : +bmi >= 25 ? 'warning' : 'normal'
                            : undefined
                    }
                />
                <MetricCard
                    label="SpO2"
                    value={latest?.oxygen_saturation}
                    unit="%"
                    icon={<Thermometer size={20} style={{ color: '#22c55e' }} />}
                    color="#22c55e"
                    status={
                        latest?.oxygen_saturation
                            ? latest.oxygen_saturation < 95 ? 'danger' : latest.oxygen_saturation < 97 ? 'warning' : 'normal'
                            : undefined
                    }
                />
            </div>

            {/* Charts */}
            {chartData.length > 1 && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }} className="animate-fade-in">
                    {/* BP Chart */}
                    <div className="card">
                        <h3 style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
                            <Heart size={18} style={{ color: '#ef4444' }} />
                            Blood Pressure Trend
                        </h3>
                        <ResponsiveContainer width="100%" height={200}>
                            <AreaChart data={chartData}>
                                <defs>
                                    <linearGradient id="bpGrad" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                                        <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                                <XAxis dataKey="date" stroke="var(--c-text-muted)" fontSize={11} />
                                <YAxis stroke="var(--c-text-muted)" fontSize={11} />
                                <Tooltip content={<CustomTooltip />} />
                                <Area type="monotone" dataKey="Systolic BP" stroke="#ef4444" fill="url(#bpGrad)" strokeWidth={2} />
                                <Area type="monotone" dataKey="Diastolic BP" stroke="#f97316" fill="none" strokeWidth={2} strokeDasharray="4 4" />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>

                    {/* Glucose Chart */}
                    <div className="card">
                        <h3 style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
                            <Droplets size={18} style={{ color: '#38bdf8' }} />
                            Blood Glucose Trend
                        </h3>
                        <ResponsiveContainer width="100%" height={200}>
                            <AreaChart data={chartData}>
                                <defs>
                                    <linearGradient id="glucGrad" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.3} />
                                        <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                                <XAxis dataKey="date" stroke="var(--c-text-muted)" fontSize={11} />
                                <YAxis stroke="var(--c-text-muted)" fontSize={11} />
                                <Tooltip content={<CustomTooltip />} />
                                <Area type="monotone" dataKey="Blood Glucose" stroke="#38bdf8" fill="url(#glucGrad)" strokeWidth={2} />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>
                </div>
            )}

            {chartData.length <= 1 && !loading && (
                <div className="card animate-fade-in" style={{ textAlign: 'center', padding: 48 }}>
                    <Activity size={48} style={{ color: 'var(--c-text-muted)', margin: '0 auto 16px' }} />
                    <h3 style={{ marginBottom: 8 }}>No trend data yet</h3>
                    <p style={{ color: 'var(--c-text-secondary)' }}>Record at least 2 vital measurements to see charts</p>
                    <button className="btn btn--primary" style={{ marginTop: 16 }} onClick={() => setShowForm(true)}>
                        <Plus size={16} />
                        Record First Vital
                    </button>
                </div>
            )}
        </div>
    )
}

export default DashboardPage
