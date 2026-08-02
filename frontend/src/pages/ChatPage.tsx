import React, { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
    Send, Bot, User, AlertTriangle, Shield, BookOpen,
    Activity, Loader2, ChevronRight, Info,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { chatAPI } from '../lib/api'
import { useChatStore, Message } from '../store'

/* ── Typing Indicator ───────────────────────────────────── */
const TypingIndicator: React.FC = () => (
    <div className="flex items-end gap-3 animate-fade-in">
        <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'var(--c-teal-glow)', border: '1px solid var(--c-border)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Bot size={16} style={{ color: 'var(--c-teal-400)' }} />
        </div>
        <div className="message-bubble message-bubble--assistant">
            <div className="typing-indicator">
                <span /><span /><span />
            </div>
        </div>
    </div>
)

/* ── Source Citation ────────────────────────────────────── */
const SourceBadge: React.FC<{ source: { title: string; confidence: number } }> = ({ source }) => (
    <span
        style={{
            display: 'inline-flex', alignItems: 'center', gap: 4,
            padding: '2px 8px', borderRadius: 'var(--r-full)',
            background: 'var(--c-blue-glow)', border: '1px solid rgba(56,189,248,0.2)',
            color: 'var(--c-blue-400)', fontSize: '0.75rem', fontWeight: 600,
        }}
    >
        <BookOpen size={10} />
        {source.title}
    </span>
)

/* ── Guardrail Badge ────────────────────────────────────── */
const GuardrailBadge: React.FC<{ name: string; severity: string }> = ({ name, severity }) => {
    const colors: Record<string, string> = {
        critical: 'badge--danger',
        high: 'badge--warning',
        medium: 'badge--info',
        low: 'badge--success',
    }
    return (
        <span className={`badge ${colors[severity] || 'badge--info'}`}>
            <Shield size={10} />
            {name}
        </span>
    )
}

/* ── Single Message Bubble ──────────────────────────────── */
const MessageBubble: React.FC<{ message: Message }> = ({ message }) => {
    const isUser = message.role === 'user'
    const isEmergency = message.is_emergency

    return (
        <div
            style={{
                display: 'flex',
                flexDirection: isUser ? 'row-reverse' : 'row',
                alignItems: 'flex-end',
                gap: 12,
                marginBottom: 16,
            }}
            className="animate-fade-in"
        >
            {/* Avatar */}
            <div
                style={{
                    width: 32, height: 32, borderRadius: '50%', flexShrink: 0,
                    background: isUser ? 'linear-gradient(135deg, #14b8a6, #0ea5e9)' : 'var(--c-teal-glow)',
                    border: '1px solid var(--c-border)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}
            >
                {isUser
                    ? <User size={14} color="#fff" />
                    : <Bot size={14} style={{ color: 'var(--c-teal-400)' }} />
                }
            </div>

            <div style={{ maxWidth: '80%', display: 'flex', flexDirection: 'column', gap: 8 }}>
                {/* Message Content */}
                <div className={`message-bubble ${isUser ? 'message-bubble--user' : 'message-bubble--assistant'} ${isEmergency ? 'message-bubble--emergency' : ''}`}>
                    {isEmergency && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, color: 'var(--c-red-400)' }}>
                            <AlertTriangle size={16} />
                            <span style={{ fontWeight: 700, fontSize: '0.85rem' }}>EMERGENCY ALERT</span>
                        </div>
                    )}
                    {message.requires_human_review && !isEmergency && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, color: 'var(--c-amber-400)' }}>
                            <Info size={14} />
                            <span style={{ fontSize: '0.8rem', fontWeight: 600 }}>Routed for human review</span>
                        </div>
                    )}
                    <div style={{ color: 'var(--c-text-primary)' }}>
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
                    </div>
                </div>

                {/* Sources */}
                {message.sources && message.sources.length > 0 && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {message.sources.map((s, i) => <SourceBadge key={i} source={s} />)}
                    </div>
                )}

                {/* Guardrails */}
                {message.guardrails && message.guardrails.filter(g => g.triggered).length > 0 && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {message.guardrails.filter(g => g.triggered).map((g, i) => (
                            <GuardrailBadge key={i} name={g.name} severity={g.severity} />
                        ))}
                    </div>
                )}

                {/* Metadata */}
                {message.latency_ms && (
                    <div style={{ display: 'flex', gap: 12, fontSize: '0.72rem', color: 'var(--c-text-muted)' }}>
                        <span><Activity size={10} style={{ display: 'inline', marginRight: 3 }} />{message.latency_ms}ms</span>
                        {message.confidence_score && (
                            <span>Confidence: {Math.round(message.confidence_score * 100)}%</span>
                        )}
                    </div>
                )}
            </div>
        </div>
    )
}

/* ── Main Chat Interface ─────────────────────────────────── */
const ChatPage: React.FC = () => {
    const [input, setInput] = useState('')
    const messagesEndRef = useRef<HTMLDivElement>(null)
    const { messages, isTyping, addMessage, setTyping, activeConversationId, setActiveConversation } = useChatStore()

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages, isTyping])

    const handleSend = async () => {
        const text = input.trim()
        if (!text) return

        const userMessage: Message = {
            id: crypto.randomUUID(),
            role: 'user',
            content: text,
            timestamp: new Date(),
        }
        addMessage(userMessage)
        setInput('')
        setTyping(true)

        try {
            const { data } = await chatAPI.send(text, activeConversationId || undefined)
            if (!activeConversationId) {
                setActiveConversation(data.conversation_id)
            }

            const aiMessage: Message = {
                id: data.message_id,
                role: 'assistant',
                content: data.content,
                timestamp: new Date(),
                confidence_score: data.confidence_score,
                sources: data.sources,
                guardrails: data.guardrails,
                requires_human_review: data.requires_human_review,
                is_emergency: data.is_emergency,
                latency_ms: data.latency_ms,
            }
            addMessage(aiMessage)

            if (data.is_emergency) {
                toast.error('🚨 Emergency detected! Please call emergency services immediately.', {
                    duration: 10_000,
                })
            }
        } catch (err: any) {
            toast.error(err?.response?.data?.detail || 'Failed to send message. Please try again.')
            addMessage({
                id: crypto.randomUUID(),
                role: 'assistant',
                content: 'I apologize, I encountered a technical issue. Please try again or consult a healthcare professional directly.',
                timestamp: new Date(),
            })
        } finally {
            setTyping(false)
        }
    }

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            handleSend()
        }
    }

    const suggestedQuestions = [
        'What are the symptoms of Type 2 Diabetes?',
        'How can I lower my blood pressure naturally?',
        'What does a high HbA1c level mean?',
        'What are common drug interactions with aspirin?',
    ]

    return (
        <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
            {/* Header */}
            <div style={{
                padding: '16px 24px',
                borderBottom: '1px solid var(--c-border)',
                background: 'var(--c-bg-surface)',
                display: 'flex', alignItems: 'center', gap: 12,
            }}>
                <div style={{
                    width: 40, height: 40, borderRadius: '50%',
                    background: 'linear-gradient(135deg, #14b8a6, #0ea5e9)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}>
                    <Bot size={20} color="#fff" />
                </div>
                <div>
                    <div style={{ fontWeight: 700, fontSize: '1rem' }}>Health O.K. Assistant</div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--c-teal-400)', display: 'flex', alignItems: 'center', gap: 4 }}>
                        <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--c-green-400)' }} />
                        AI-powered · Safety-first · RAG-grounded
                    </div>
                </div>
                <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
                    <span className="badge badge--success"><Shield size={10} />Guardrails Active</span>
                </div>
            </div>

            {/* Messages */}
            <div style={{ flex: 1, overflowY: 'auto', padding: '24px', display: 'flex', flexDirection: 'column' }}>
                {messages.length === 0 && (
                    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 32 }} className="animate-fade-in">
                        {/* Welcome */}
                        <div style={{ textAlign: 'center' }}>
                            <div style={{
                                width: 80, height: 80, borderRadius: '50%',
                                background: 'linear-gradient(135deg, #14b8a6, #0ea5e9, #a855f7)',
                                display: 'flex', alignItems: 'center', justifyContent: 'center',
                                margin: '0 auto 16px',
                                boxShadow: '0 0 40px rgba(20,184,166,0.4)',
                            }}>
                                <Bot size={36} color="#fff" />
                            </div>
                            <h2 className="gradient-text" style={{ marginBottom: 8 }}>Health O.K. Assistant</h2>
                            <p style={{ color: 'var(--c-text-secondary)', maxWidth: 480 }}>
                                Your AI healthcare companion, powered by evidence-based medical knowledge.
                                Ask anything about health, medications, symptoms, or your medical reports.
                            </p>
                            <div style={{ display: 'flex', gap: 8, justifyContent: 'center', marginTop: 12, flexWrap: 'wrap' }}>
                                <span className="badge badge--success"><Shield size={10} />Safety Guardrails</span>
                                <span className="badge badge--info"><BookOpen size={10} />RAG Grounded</span>
                                <span className="badge badge--purple"><Activity size={10} />HITL Ready</span>
                            </div>
                        </div>

                        {/* Suggested Questions */}
                        <div style={{ width: '100%', maxWidth: 600 }}>
                            <p style={{ fontSize: '0.8rem', color: 'var(--c-text-muted)', marginBottom: 12, textAlign: 'center' }}>
                                Try asking:
                            </p>
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                                {suggestedQuestions.map((q, i) => (
                                    <button
                                        key={i}
                                        className="btn btn--ghost"
                                        style={{ textAlign: 'left', fontSize: '0.82rem', justifyContent: 'flex-start' }}
                                        onClick={() => setInput(q)}
                                    >
                                        <ChevronRight size={14} style={{ flexShrink: 0 }} />
                                        {q}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                )}

                {messages.map((msg) => (
                    <MessageBubble key={msg.id} message={msg} />
                ))}

                {isTyping && <TypingIndicator />}
                <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div style={{
                padding: '16px 24px',
                borderTop: '1px solid var(--c-border)',
                background: 'var(--c-bg-surface)',
            }}>
                <div style={{
                    display: 'flex', gap: 12, alignItems: 'flex-end',
                    background: 'var(--c-bg-card)',
                    border: '1px solid var(--c-border)',
                    borderRadius: 'var(--r-xl)',
                    padding: '8px 12px',
                    transition: 'border-color 0.2s',
                }}>
                    <textarea
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder="Ask a medical question… (Shift+Enter for new line)"
                        rows={1}
                        style={{
                            flex: 1, background: 'transparent', border: 'none', outline: 'none',
                            color: 'var(--c-text-primary)', fontFamily: 'var(--font-sans)',
                            fontSize: '0.9rem', resize: 'none', maxHeight: 120, lineHeight: 1.6,
                            paddingTop: 6,
                        }}
                        className="input"
                    />
                    <button
                        className="btn btn--primary btn--icon"
                        onClick={handleSend}
                        disabled={!input.trim() || isTyping}
                        style={{ flexShrink: 0, borderRadius: 'var(--r-md)' }}
                    >
                        {isTyping ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
                    </button>
                </div>
                <p style={{ fontSize: '0.72rem', color: 'var(--c-text-muted)', marginTop: 8, textAlign: 'center' }}>
                    ⚕️ For emergencies, call 112 immediately. This AI does not replace professional medical advice.
                </p>
            </div>
        </div>
    )
}

export default ChatPage
