import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shield, Eye, EyeOff, Loader2, Heart } from 'lucide-react'
import toast from 'react-hot-toast'
import { authAPI } from '../lib/api'
import { useAuthStore } from '../store'

const LoginPage: React.FC = () => {
    const [mode, setMode] = useState<'login' | 'register'>('login')
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [username, setUsername] = useState('')
    const [fullName, setFullName] = useState('')
    const [showPassword, setShowPassword] = useState(false)
    const [loading, setLoading] = useState(false)
    const navigate = useNavigate()
    const { setUser, setTokens, isAuthenticated } = useAuthStore()

    useEffect(() => {
        if (isAuthenticated) {
            navigate('/chat', { replace: true })
        }
    }, [isAuthenticated, navigate])

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault()
        setLoading(true)
        try {
            if (mode === 'login') {
                const { data } = await authAPI.login(email, password)
                setTokens(data.access_token)
                const { data: me } = await authAPI.me(data.access_token)
                setUser(me)
                toast.success(`Welcome back, ${me.username}!`)
                navigate('/chat', { replace: true })
            } else {
                await authAPI.register({ email, username, password, full_name: fullName || undefined })
                toast.success('Account created! Please log in.')
                setMode('login')
            }
        } catch (err: any) {
            const detail = err?.response?.data?.detail
            if (typeof detail === 'string') {
                toast.error(detail)
            } else if (Array.isArray(detail) && detail[0]?.msg) {
                toast.error(detail[0].msg)
            } else {
                toast.error(err?.response?.data?.message || 'Something went wrong. Please check your credentials.')
            }
        } finally {
            setLoading(false)
        }
    }

    return (
        <div style={{
            minHeight: '100vh',
            background: 'var(--c-bg-base)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
            position: 'relative',
            overflow: 'hidden',
        }}>
            {/* Background gradient orbs */}
            <div style={{
                position: 'absolute', top: '20%', left: '15%',
                width: 400, height: 400, borderRadius: '50%',
                background: 'radial-gradient(circle, rgba(20,184,166,0.12) 0%, transparent 70%)',
                pointerEvents: 'none',
            }} />
            <div style={{
                position: 'absolute', bottom: '20%', right: '15%',
                width: 350, height: 350, borderRadius: '50%',
                background: 'radial-gradient(circle, rgba(168,85,247,0.1) 0%, transparent 70%)',
                pointerEvents: 'none',
            }} />

            <div className="animate-fade-in" style={{ width: '100%', maxWidth: 440 }}>
                {/* Logo */}
                <div style={{ textAlign: 'center', marginBottom: 40 }}>
                    <div style={{
                        width: 72, height: 72, borderRadius: '50%',
                        background: 'linear-gradient(135deg, #14b8a6, #0ea5e9, #a855f7)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        margin: '0 auto 16px',
                        boxShadow: '0 0 40px rgba(20,184,166,0.4)',
                    }}>
                        <Heart size={32} color="#fff" />
                    </div>
                    <h1 className="gradient-text" style={{ fontSize: '2rem', marginBottom: 6 }}>Health O.K.</h1>
                    <p style={{ color: 'var(--c-text-secondary)', fontSize: '0.9rem' }}>
                        Production-Grade AI Healthcare Platform
                    </p>
                </div>

                {/* Card */}
                <div className="card card--glass" style={{ padding: 32 }}>
                    {/* Tab Switch */}
                    <div style={{
                        display: 'flex', gap: 4, background: 'var(--c-bg-base)',
                        borderRadius: 'var(--r-md)', padding: 4, marginBottom: 28,
                    }}>
                        {(['login', 'register'] as const).map((m) => (
                            <button
                                key={m}
                                onClick={() => setMode(m)}
                                style={{
                                    flex: 1, padding: '8px 16px',
                                    borderRadius: 'calc(var(--r-md) - 2px)',
                                    border: 'none', cursor: 'pointer',
                                    fontWeight: 600, fontSize: '0.9rem',
                                    transition: 'all 0.2s',
                                    background: mode === m ? 'linear-gradient(135deg, #14b8a6, #0ea5e9)' : 'transparent',
                                    color: mode === m ? '#fff' : 'var(--c-text-muted)',
                                }}
                            >
                                {m === 'login' ? 'Sign In' : 'Register'}
                            </button>
                        ))}
                    </div>

                    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                        {mode === 'register' && (
                            <>
                                <div>
                                    <label className="label">Full Name</label>
                                    <input className="input" type="text" placeholder="Dr. Jane Smith" value={fullName} onChange={e => setFullName(e.target.value)} />
                                </div>
                                <div>
                                    <label className="label">Username *</label>
                                    <input className="input" type="text" placeholder="janesmith" value={username} onChange={e => setUsername(e.target.value)} required minLength={3} />
                                </div>
                            </>
                        )}

                        <div>
                            <label className="label">Email *</label>
                            <input className="input" type="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} required />
                        </div>

                        <div>
                            <label className="label">Password *</label>
                            <div style={{ position: 'relative' }}>
                                <input
                                    className="input" type={showPassword ? 'text' : 'password'}
                                    placeholder={mode === 'register' ? 'Min. 8 chars, 1 uppercase, 1 number' : 'Your password'}
                                    value={password} onChange={e => setPassword(e.target.value)} required
                                    style={{ paddingRight: 44 }}
                                />
                                <button
                                    type="button"
                                    onClick={() => setShowPassword(!showPassword)}
                                    style={{
                                        position: 'absolute', right: 12, top: '50%', transform: 'translateY(-50%)',
                                        background: 'none', border: 'none', cursor: 'pointer',
                                        color: 'var(--c-text-muted)',
                                    }}
                                >
                                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                                </button>
                            </div>
                        </div>

                        <button
                            type="submit"
                            className="btn btn--primary btn--lg"
                            disabled={loading}
                            style={{ width: '100%', marginTop: 8 }}
                        >
                            {loading
                                ? <><Loader2 size={18} className="animate-spin" />Processing…</>
                                : mode === 'login' ? 'Sign In' : 'Create Account'
                            }
                        </button>
                    </form>

                    {/* Security badges */}
                    <div style={{ display: 'flex', gap: 8, justifyContent: 'center', marginTop: 20, flexWrap: 'wrap' }}>
                        <span className="badge badge--success" style={{ fontSize: '0.7rem' }}><Shield size={9} />JWT Secured</span>
                        <span className="badge badge--info" style={{ fontSize: '0.7rem' }}><Shield size={9} />HTTPS</span>
                        <span className="badge badge--purple" style={{ fontSize: '0.7rem' }}><Shield size={9} />HIPAA-aware</span>
                    </div>
                </div>

                <p style={{ textAlign: 'center', marginTop: 20, fontSize: '0.8rem', color: 'var(--c-text-muted)' }}>
                    ⚕️ This platform provides health information only, not medical diagnosis.
                </p>
            </div>
        </div>
    )
}

export default LoginPage
