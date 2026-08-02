import React, { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import {
    Upload, FileText, CheckCircle, AlertCircle, Loader2,
    Activity, Beaker, TrendingUp, TrendingDown, Minus, Clock,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { reportsAPI } from '../lib/api'

interface BiomarkerResult {
    name: string
    value: string | number
    unit?: string
    reference_range?: string
    status?: 'normal' | 'high' | 'low' | 'critical'
    interpretation?: string
}

interface AnalysisResult {
    id: string
    filename: string
    report_type: string
    status: string
    ai_summary: string
    biomarkers: BiomarkerResult[]
    abnormal_findings: string[]
    recommendations: string[]
    analyzed_at?: string
}

const StatusIcon: React.FC<{ status?: string }> = ({ status }) => {
    const icons: Record<string, React.ReactNode> = {
        normal: <CheckCircle size={14} style={{ color: 'var(--c-green-400)' }} />,
        high: <TrendingUp size={14} style={{ color: 'var(--c-red-400)' }} />,
        low: <TrendingDown size={14} style={{ color: 'var(--c-blue-400)' }} />,
        critical: <AlertCircle size={14} style={{ color: 'var(--c-red-500)' }} />,
    }
    return <>{icons[status || 'normal'] || <Minus size={14} />}</>
}

const BiomarkerCard: React.FC<{ b: BiomarkerResult }> = ({ b }) => {
    const statusColors: Record<string, string> = {
        normal: 'var(--c-green-400)',
        high: 'var(--c-red-400)',
        low: 'var(--c-blue-400)',
        critical: 'var(--c-red-500)',
    }
    const color = statusColors[b.status || 'normal'] || 'var(--c-text-secondary)'

    return (
        <div
            style={{
                background: 'var(--c-bg-surface)',
                border: `1px solid ${b.status === 'critical' || b.status === 'high' ? 'rgba(239,68,68,0.3)' : 'var(--c-border)'}`,
                borderRadius: 'var(--r-md)',
                padding: '12px 16px',
                display: 'flex', flexDirection: 'column', gap: 4,
                transition: 'all 0.2s',
            }}
        >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>{b.name}</span>
                <StatusIcon status={b.status} />
            </div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 4 }}>
                <span style={{ fontSize: '1.4rem', fontWeight: 800, color }}>{b.value}</span>
                {b.unit && <span style={{ fontSize: '0.8rem', color: 'var(--c-text-muted)' }}>{b.unit}</span>}
            </div>
            {b.reference_range && (
                <span style={{ fontSize: '0.75rem', color: 'var(--c-text-muted)' }}>
                    Normal: {b.reference_range}
                </span>
            )}
            {b.status && b.status !== 'normal' && (
                <span className={`badge ${b.status === 'critical' ? 'badge--danger' : b.status === 'high' ? 'badge--warning' : 'badge--info'}`} style={{ alignSelf: 'flex-start', marginTop: 4 }}>
                    {b.status.toUpperCase()}
                </span>
            )}
        </div>
    )
}

const ReportsPage: React.FC = () => {
    const [uploadState, setUploadState] = useState<'idle' | 'uploading' | 'analyzing' | 'done' | 'error'>('idle')
    const [reportId, setReportId] = useState<string | null>(null)
    const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
    const [fileName, setFileName] = useState('')

    const onDrop = useCallback(async (acceptedFiles: File[]) => {
        const file = acceptedFiles[0]
        if (!file) return
        setFileName(file.name)
        setUploadState('uploading')
        setAnalysis(null)

        try {
            const { data } = await reportsAPI.upload(file)
            const id = data.data.report_id
            setReportId(id)
            setUploadState('analyzing')
            toast.success('Report uploaded! Analyzing…')

            // Poll for results
            const poll = setInterval(async () => {
                try {
                    const { data: result } = await reportsAPI.get(id)
                    if (result.status === 'complete') {
                        clearInterval(poll)
                        setAnalysis(result)
                        setUploadState('done')
                        toast.success('Analysis complete!')
                    } else if (result.status === 'failed') {
                        clearInterval(poll)
                        setUploadState('error')
                        toast.error('Analysis failed. Please try again.')
                    }
                } catch {
                    clearInterval(poll)
                    setUploadState('error')
                }
            }, 3000)
        } catch (err: any) {
            setUploadState('error')
            toast.error(err?.response?.data?.detail || 'Upload failed')
        }
    }, [])

    const { getRootProps, getInputProps, isDragActive } = useDropzone({
        onDrop,
        accept: { 'application/pdf': ['.pdf'] },
        maxSize: 20 * 1024 * 1024,
        multiple: false,
    })

    return (
        <div style={{ padding: 24, maxWidth: 960, margin: '0 auto' }}>
            <div className="animate-fade-in">
                <h1 style={{ marginBottom: 4 }}>
                    <span className="gradient-text">Medical Report</span> Analysis
                </h1>
                <p style={{ color: 'var(--c-text-secondary)', marginBottom: 32 }}>
                    Upload your lab reports, blood tests, or medical documents for AI-powered analysis.
                </p>
            </div>

            {/* Upload Zone */}
            <div
                {...getRootProps()}
                style={{
                    border: `2px dashed ${isDragActive ? 'var(--c-teal-400)' : 'var(--c-border)'}`,
                    borderRadius: 'var(--r-xl)',
                    padding: 48,
                    textAlign: 'center',
                    cursor: uploadState === 'uploading' || uploadState === 'analyzing' ? 'not-allowed' : 'pointer',
                    background: isDragActive ? 'var(--c-teal-glow)' : 'var(--c-bg-card)',
                    transition: 'all 0.3s',
                    marginBottom: 32,
                }}
                className="animate-fade-in"
            >
                <input {...getInputProps()} disabled={uploadState === 'uploading' || uploadState === 'analyzing'} />

                {uploadState === 'idle' && (
                    <>
                        <div style={{
                            width: 64, height: 64, borderRadius: '50%',
                            background: 'var(--c-teal-glow)',
                            border: '1px solid var(--c-border)',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            margin: '0 auto 16px',
                        }}>
                            <Upload size={28} style={{ color: 'var(--c-teal-400)' }} />
                        </div>
                        <h3 style={{ marginBottom: 8 }}>Drop your medical report here</h3>
                        <p style={{ color: 'var(--c-text-secondary)', marginBottom: 8 }}>
                            or click to browse files
                        </p>
                        <p style={{ fontSize: '0.8rem', color: 'var(--c-text-muted)' }}>
                            PDF only · Max 20MB
                        </p>
                    </>
                )}

                {(uploadState === 'uploading' || uploadState === 'analyzing') && (
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
                        <Loader2 size={40} className="animate-spin" style={{ color: 'var(--c-teal-400)' }} />
                        <div>
                            <p style={{ fontWeight: 600 }}>
                                {uploadState === 'uploading' ? 'Uploading…' : 'AI Analyzing Report…'}
                            </p>
                            <p style={{ color: 'var(--c-text-muted)', fontSize: '0.85rem' }}>{fileName}</p>
                        </div>
                        {uploadState === 'analyzing' && (
                            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center' }}>
                                {['Extracting text', 'Identifying biomarkers', 'Checking reference ranges', 'Generating summary'].map((step, i) => (
                                    <span key={i} className="badge badge--info" style={{ animationDelay: `${i * 0.5}s` }}>
                                        <Activity size={10} />
                                        {step}
                                    </span>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                {uploadState === 'done' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, justifyContent: 'center' }}>
                        <CheckCircle size={32} style={{ color: 'var(--c-green-400)' }} />
                        <div style={{ textAlign: 'left' }}>
                            <p style={{ fontWeight: 700, color: 'var(--c-green-400)' }}>Analysis Complete!</p>
                            <p style={{ fontSize: '0.85rem', color: 'var(--c-text-muted)' }}>{fileName}</p>
                        </div>
                    </div>
                )}

                {uploadState === 'error' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, justifyContent: 'center' }}>
                        <AlertCircle size={32} style={{ color: 'var(--c-red-400)' }} />
                        <div style={{ textAlign: 'left' }}>
                            <p style={{ fontWeight: 700, color: 'var(--c-red-400)' }}>Analysis Failed</p>
                            <p style={{ fontSize: '0.85rem', color: 'var(--c-text-muted)' }}>Please try again</p>
                        </div>
                    </div>
                )}
            </div>

            {/* Analysis Results */}
            {analysis && (
                <div className="animate-fade-in stagger-children">
                    {/* Summary Card */}
                    <div className="card" style={{ marginBottom: 24 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                            <FileText size={20} style={{ color: 'var(--c-teal-400)' }} />
                            <h3>AI Summary</h3>
                            {analysis.report_type && (
                                <span className="badge badge--info">{analysis.report_type}</span>
                            )}
                            {analysis.analyzed_at && (
                                <span style={{ marginLeft: 'auto', fontSize: '0.78rem', color: 'var(--c-text-muted)', display: 'flex', alignItems: 'center', gap: 4 }}>
                                    <Clock size={12} />
                                    {new Date(analysis.analyzed_at).toLocaleDateString()}
                                </span>
                            )}
                        </div>
                        <p style={{ lineHeight: 1.8, color: 'var(--c-text-secondary)' }}>{analysis.ai_summary}</p>
                    </div>

                    {/* Biomarkers */}
                    {analysis.biomarkers.length > 0 && (
                        <div className="card" style={{ marginBottom: 24 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                                <Beaker size={20} style={{ color: 'var(--c-blue-400)' }} />
                                <h3>Biomarkers</h3>
                                <span className="badge badge--info">{analysis.biomarkers.length} values</span>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12 }}>
                                {analysis.biomarkers.map((b, i) => <BiomarkerCard key={i} b={b} />)}
                            </div>
                        </div>
                    )}

                    {/* Abnormal Findings */}
                    {analysis.abnormal_findings.length > 0 && (
                        <div className="card" style={{ marginBottom: 24, border: '1px solid rgba(239,68,68,0.3)' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                                <AlertCircle size={20} style={{ color: 'var(--c-red-400)' }} />
                                <h3>Abnormal Findings</h3>
                            </div>
                            <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 10 }}>
                                {analysis.abnormal_findings.map((f, i) => (
                                    <li key={i} style={{
                                        padding: '10px 14px', borderRadius: 'var(--r-md)',
                                        background: 'rgba(239,68,68,0.07)', border: '1px solid rgba(239,68,68,0.2)',
                                        fontSize: '0.9rem', color: 'var(--c-text-primary)',
                                        display: 'flex', gap: 10, alignItems: 'flex-start',
                                    }}>
                                        <AlertCircle size={14} style={{ color: 'var(--c-red-400)', flexShrink: 0, marginTop: 2 }} />
                                        {f}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}

                    {/* Recommendations */}
                    {analysis.recommendations.length > 0 && (
                        <div className="card">
                            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                                <CheckCircle size={20} style={{ color: 'var(--c-green-400)' }} />
                                <h3>Recommendations</h3>
                            </div>
                            <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 10 }}>
                                {analysis.recommendations.map((r, i) => (
                                    <li key={i} style={{
                                        padding: '10px 14px', borderRadius: 'var(--r-md)',
                                        background: 'rgba(34,197,94,0.07)', border: '1px solid rgba(34,197,94,0.2)',
                                        fontSize: '0.9rem', display: 'flex', gap: 10, alignItems: 'flex-start',
                                    }}>
                                        <CheckCircle size={14} style={{ color: 'var(--c-green-400)', flexShrink: 0, marginTop: 2 }} />
                                        {r}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}

                    <p style={{ fontSize: '0.78rem', color: 'var(--c-text-muted)', marginTop: 16, textAlign: 'center' }}>
                        ⚕️ This analysis is for informational purposes only. Please consult your physician for medical interpretation.
                    </p>
                </div>
            )}
        </div>
    )
}

export default ReportsPage
