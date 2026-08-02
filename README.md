# 🏥 Health O.K. – Production-Grade AI Healthcare Platform

> **A safety-first, enterprise-grade AI healthcare assistant** built with FastAPI, LangGraph, React, and PostgreSQL.

[![CI/CD](https://github.com/your-org/health-ok/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/your-org/health-ok/actions)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18.3-61dafb.svg)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## ✨ Features

### 🤖 AI Pipeline
- **Multi-agent LangGraph workflow**: Safety → Memory → RAG → Medical LLM → Output Validation
- **RAG over medical knowledge**: ChromaDB vector store with citation-safe prompt augmentation
- **Human-in-the-Loop (HITL)**: Automatic escalation for low-confidence or sensitive responses
- **Multi-model support**: GPT-4o-mini (primary), Groq fallback

### 🛡️ Enterprise Safety Guardrails (10+ layers)
| Guardrail | Type | Action |
|-----------|------|--------|
| Prompt Injection Detection | Input | Block |
| Jailbreak Detection (DAN etc.) | Input | Block |
| SQL Injection Detection | Input | Block |
| Drug Synthesis Blocking | Input | Block |
| Emergency Symptom Detection | Medical | Escalate + 112 |
| Dangerous Dosage Flagging | Medical | Review |
| Suicide/Self-Harm Crisis | Mental Health | Escalate + Helpline |
| PII Redaction (Email, Phone, Aadhaar, PAN) | Privacy | Redact |
| Medical Disclaimer Injection | Output | Modify |
| Hallucination Heuristics | Output | Flag |

### 🏗️ Architecture
- **Clean Architecture** with layered separation: API → Services → Repositories → Models
- **SOLID principles** throughout — no God objects
- **Async-first**: asyncpg, async SQLAlchemy, async LangGraph
- **Structured JSON logging**: every request tracked with `request_id`, `user_id`, latency, tokens, cost

### 📊 Dashboard & Reports
- Real-time **vital signs tracking** with trend charts (BP, glucose, SpO2, BMI)
- **Medical report upload & AI analysis** (PDF OCR → biomarker extraction → recommendations)
- **Admin dashboard** with guardrail event monitoring and system stats

---

## 🗂️ Project Structure

```
Health Ok/
├── backend/
│   ├── agents/          # LangGraph multi-agent healthcare pipeline
│   ├── api/             # FastAPI routers + DI dependencies
│   ├── config/          # Pydantic BaseSettings configuration
│   ├── core/            # Database, logging, security utilities
│   ├── evaluation/      # DeepEval AI evaluation suite
│   ├── guardrails/      # 10+ layer safety engine
│   ├── middleware/       # RequestID, logging, security headers
│   ├── migrations/      # Alembic async DB migrations
│   ├── models/          # SQLAlchemy domain models
│   ├── prompts/         # Centralized LLM prompt templates
│   ├── rag/             # RAG pipeline (ChromaDB + score filtering)
│   ├── schemas/         # Pydantic v2 request/response schemas
│   ├── services/        # Business logic layer
│   ├── tests/           # Unit + integration tests
│   ├── main.py          # FastAPI application factory
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/       # ChatPage, DashboardPage, ReportsPage, AdminPage, LoginPage
│   │   ├── store/       # Zustand global state (auth, chat, UI)
│   │   ├── lib/         # Axios API client with interceptors
│   │   └── index.css    # Design system (dark mode + animations)
│   └── package.json
├── docker/
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── nginx.conf
├── .github/workflows/ci-cd.yml
└── docker-compose.yml
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- Node.js 20+
- Docker & Docker Compose (for full stack)
- PostgreSQL 16 (if running locally without Docker)

### 1. Clone & Configure

```bash
git clone https://github.com/your-org/health-ok.git
cd health-ok
cp .env.example .env
# Edit .env with your API keys (OpenAI, Groq, Tavily, etc.)
```

### 2. Run with Docker Compose (Recommended)

```bash
docker compose up -d
# Backend  → http://localhost:8000
# Frontend → http://localhost:3000
# API Docs → http://localhost:8000/api/v1/docs
```

### 3. Run Locally (Development)

**Backend:**
```bash
cd backend
pip install -r requirements.txt

# Run DB migrations
alembic upgrade head

# Start FastAPI
uvicorn backend.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## 🧪 Testing

```bash
cd backend

# Run all unit tests (no DB/API keys needed)
pytest tests/test_guardrails.py -v

# Run integration tests (requires test DB)
pytest tests/test_api.py -v

# Full test suite with coverage report
pytest --cov=backend --cov-report=html

# AI evaluation suite (requires OpenAI key)
pytest evaluation/test_evaluation.py -v
```

---

## 🔒 Security

- **JWT RS256/HS256** authentication with short-lived access tokens (30 min)
- **bcrypt** password hashing (cost factor 12)
- **OWASP security headers** on every response
- **Rate limiting** configurable per environment
- **Soft-delete** pattern — no data is ever permanently destroyed
- **PII auto-redaction** before any LLM processing
- **Trivy** vulnerability scanning in CI

---

## 📡 API Reference

Full interactive docs at `http://localhost:8000/api/v1/docs`

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/auth/register` | ❌ | Register new user |
| POST | `/api/v1/auth/login` | ❌ | Login + get tokens |
| GET | `/api/v1/auth/me` | ✅ | Get current user |
| POST | `/api/v1/chat/` | ✅ | Send chat message |
| GET | `/api/v1/chat/conversations` | ✅ | List conversations |
| POST | `/api/v1/reports/upload` | ✅ | Upload medical PDF |
| GET | `/api/v1/reports/{id}` | ✅ | Get report analysis |
| POST | `/api/v1/health-dashboard/vitals` | ✅ | Record vital signs |
| GET | `/api/v1/health-dashboard/vitals` | ✅ | Get vital history |
| GET | `/api/v1/admin/stats` | 🔐 Admin | Platform stats |
| GET | `/api/v1/admin/guardrail-events` | 🔐 Admin | Safety audit log |
| GET | `/health` | ❌ | Health check |

---

## 🧠 AI Safety Design Principles

1. **Safety as a first-class concern** — guardrails run before any LLM call
2. **Emergency escalation** — chest pain / stroke symptoms → immediate 112 message
3. **No medical diagnosis** — explicit disclaimer on every response
4. **RAG-grounded** — responses cite sources; hallucination heurisitcs detect unsupported claims
5. **HITL always available** — low-confidence responses flagged for human review
6. **Audit everything** — every guardrail trigger saved to `guardrail_events` table

---

## 📈 Observability

- **Structured JSON logs** via `structlog` — every request tagged with `request_id`, `user_id`, `latency_ms`, `tokens`, `cost_usd`
- **LangSmith tracing** — full LLM call tracing (enable via `LANGSMITH_TRACING_ENABLED=true`)
- **DeepEval** — automated faithfulness, relevance, and hallucination scoring
- **RAGAS** — RAG-specific evaluation (context recall, precision)

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. All PRs must pass the CI pipeline (tests + linting + Docker build)
4. Guardrail changes require bypass test cases in `test_guardrails.py`

---

## ⚕️ Disclaimer

Health O.K. provides **health information only**, not medical diagnosis or treatment advice. Always consult a qualified healthcare professional. In an emergency, call **112** (India) or **911** (US) immediately.

---

*Built with ❤️ for patient safety — Health O.K. Platform*
