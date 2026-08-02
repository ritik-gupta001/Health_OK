/**
 * Zustand global state store.
 * Handles auth state, chat, and UI across the app.
 */

import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'

// ── Types ──────────────────────────────────────────────────────

export interface User {
    id: string
    email: string
    username: string
    full_name: string | null
    role: string
    is_active: boolean
}

export interface Message {
    id: string
    role: 'user' | 'assistant' | 'system'
    content: string
    timestamp: Date
    confidence_score?: number
    sources?: ChatSource[]
    guardrails?: GuardrailInfo[]
    requires_human_review?: boolean
    is_emergency?: boolean
    latency_ms?: number
}

export interface ChatSource {
    title: string
    url?: string
    snippet?: string
    confidence: number
}

export interface GuardrailInfo {
    name: string
    triggered: boolean
    severity: string
    action?: string
}

export interface Conversation {
    id: string
    title: string | null
    status: string
    created_at: string
    updated_at: string
}

export interface VitalRecord {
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

// ── Auth Store ──────────────────────────────────────────────────

interface AuthState {
    user: User | null
    accessToken: string | null
    isAuthenticated: boolean

    setUser: (user: User) => void
    setTokens: (access: string) => void
    logout: () => void
}

export const useAuthStore = create<AuthState>()(
    persist(
        (set) => ({
            user: null,
            accessToken: null,
            isAuthenticated: false,

            setUser: (user) => set({ user, isAuthenticated: true }),
            setTokens: (access) => set({ accessToken: access }),
            logout: () =>
                set({ user: null, accessToken: null, isAuthenticated: false }),
        }),
        {
            name: 'health-ok-auth',
            storage: createJSONStorage(() => localStorage),
            partialize: (state) => ({
                user: state.user,
                accessToken: state.accessToken,
                isAuthenticated: state.isAuthenticated,
            }),
        }
    )
)

// ── Chat Store ──────────────────────────────────────────────────

interface ChatState {
    conversations: Conversation[]
    activeConversationId: string | null
    messages: Message[]
    isLoading: boolean
    isTyping: boolean

    setConversations: (convs: Conversation[]) => void
    setActiveConversation: (id: string | null) => void
    addMessage: (message: Message) => void
    setMessages: (messages: Message[]) => void
    setLoading: (loading: boolean) => void
    setTyping: (typing: boolean) => void
    clearMessages: () => void
}

export const useChatStore = create<ChatState>()((set) => ({
    conversations: [],
    activeConversationId: null,
    messages: [],
    isLoading: false,
    isTyping: false,

    setConversations: (convs) => set({ conversations: convs }),
    setActiveConversation: (id) => set({ activeConversationId: id, messages: [] }),
    addMessage: (message) =>
        set((state) => ({ messages: [...state.messages, message] })),
    setMessages: (messages) => set({ messages }),
    setLoading: (loading) => set({ isLoading: loading }),
    setTyping: (typing) => set({ isTyping: typing }),
    clearMessages: () => set({ messages: [], activeConversationId: null }),
}))

// ── UI Store ────────────────────────────────────────────────────

interface UIState {
    sidebarOpen: boolean
    activeTab: string
    setSidebarOpen: (open: boolean) => void
    setActiveTab: (tab: string) => void
}

export const useUIStore = create<UIState>()((set) => ({
    sidebarOpen: true,
    activeTab: 'chat',
    setSidebarOpen: (open) => set({ sidebarOpen: open }),
    setActiveTab: (tab) => set({ activeTab: tab }),
}))
