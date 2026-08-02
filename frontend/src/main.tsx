import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
        <BrowserRouter>
            <App />
            <Toaster
                position="top-right"
                toastOptions={{
                    style: {
                        background: '#111e33',
                        color: '#e2e8f0',
                        border: '1px solid rgba(56,189,248,0.2)',
                        borderRadius: '10px',
                        fontFamily: 'Inter, sans-serif',
                    },
                    success: {
                        iconTheme: { primary: '#14b8a6', secondary: '#fff' },
                    },
                    error: {
                        iconTheme: { primary: '#ef4444', secondary: '#fff' },
                    },
                }}
            />
        </BrowserRouter>
    </React.StrictMode>
)
