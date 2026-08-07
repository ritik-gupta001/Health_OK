/**
 * Axios API client with:
 * - Base URL from environment
 * - JWT bearer token injection
 * - 401 → auto logout
 * - Request/response logging
 */

import axios, { AxiosError } from 'axios'
import toast from 'react-hot-toast'
import { useAuthStore } from '../store'

let rawBase = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'
if (!rawBase.endsWith('/api/v1')) {
    rawBase = `${rawBase.replace(/\/$/, '')}/api/v1`
}
const API_BASE = rawBase

export const api = axios.create({
    baseURL: API_BASE,
    timeout: 30_000,
    headers: { 'Content-Type': 'application/json' },
})

// ── Request interceptor: inject Bearer token ────────────────
api.interceptors.request.use((config) => {
    const token = useAuthStore.getState().accessToken
    if (token) {
        config.headers.Authorization = `Bearer ${token}`
    }
    config.headers['X-Request-ID'] = crypto.randomUUID()
    return config
})

// ── Response interceptor: handle auth errors ────────────────
api.interceptors.response.use(
    (response) => response,
    (error: AxiosError) => {
        if (error.response?.status === 401 && window.location.pathname !== '/login') {
            useAuthStore.getState().logout()
            toast.error('Session expired. Please log in again.')
            window.location.href = '/login'
        }
        return Promise.reject(error)
    }
)

// ── Typed API Functions ──────────────────────────────────────

export const authAPI = {
    register: (data: { email: string; username: string; password: string; full_name?: string }) =>
        api.post('/auth/register', data),

    login: (email: string, password: string) =>
        api.post<{ access_token: string; refresh_token: string; expires_in: number }>(
            '/auth/login', { email, password }
        ),

    me: (customToken?: string) =>
        api.get('/auth/me', customToken ? { headers: { Authorization: `Bearer ${customToken}` } } : {}),
}

export const chatAPI = {
    send: (message: string, conversation_id?: string) =>
        api.post('/chat/', { message, conversation_id }),

    conversations: () =>
        api.get<Array<{ id: string; title: string; status: string; created_at: string }>>('/chat/conversations'),
}

export const reportsAPI = {
    upload: (file: File) => {
        const form = new FormData()
        form.append('file', file)
        return api.post('/reports/upload', form, {
            headers: { 'Content-Type': 'multipart/form-data' },
        })
    },
    get: (reportId: string) => api.get(`/reports/${reportId}`),
}

export const healthAPI = {
    recordVital: (data: Record<string, number | undefined>) =>
        api.post('/health-dashboard/vitals', data),
    getVitals: (limit = 30) =>
        api.get(`/health-dashboard/vitals?limit=${limit}`),
}

export const adminAPI = {
    getStats: () => api.get('/admin/stats'),
    getGuardrailEvents: () => api.get('/admin/guardrail-events'),
}
