# API Monitoring and Analytics — Setup Guide

## Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL 14+

---

## 1. PostgreSQL Database Setup

Open psql or pgAdmin and run:

```sql
CREATE DATABASE api_monitor;
```

That's it. Tables are created automatically on first backend run.

---

## 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
```

Edit `.env` and set your PostgreSQL password:
```
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/api_monitor
SECRET_KEY=supersecretkey123changeInProduction
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

### Run the backend
```bash
uvicorn app.main:app --reload --port 8000
```

### Seed demo data (run once after backend starts)
```bash
python -m app.seed
```

Backend will be available at: http://localhost:8000
API docs at: http://localhost:8000/docs

---

## 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Frontend will be available at: http://localhost:5173

---

## 4. Login

Use the demo account:
- **Email:** demo@apimonitor.com
- **Password:** demo1234

---

## Project Structure

```
API Monitoring and Analytics/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI app entry point
│   │   ├── database.py       # SQLAlchemy engine + session
│   │   ├── seed.py           # Demo data seeder
│   │   ├── core/
│   │   │   ├── config.py     # Environment config
│   │   │   ├── security.py   # JWT + bcrypt
│   │   │   └── deps.py       # Auth dependency
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── routes/           # FastAPI route handlers
│   │   └── services/         # Business logic (analytics, rate limiter)
│   ├── requirements.txt
│   └── .env
└── frontend/
    ├── src/
    │   ├── app/
    │   │   ├── pages/        # All page components (real API calls)
    │   │   └── components/   # Shared UI components
    │   └── services/
    │       └── api.ts        # Axios client + all API functions
    └── .env
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /auth/login | Login, returns JWT |
| POST | /auth/register | Register new user |
| GET | /auth/me | Get current user |
| GET | /dashboard | Dashboard metrics + charts |
| GET | /apis | List user's APIs |
| POST | /apis | Add new API |
| PUT | /apis/{id} | Update API |
| DELETE | /apis/{id} | Delete API |
| GET | /logs | List logs (with filters) |
| GET | /analytics | Analytics data |
| GET | /alerts | List alerts + stats |
| PATCH | /alerts/{id}/resolve | Resolve an alert |
| GET | /settings | Get user settings |
| PUT | /settings | Update settings |

---

## Smart Rate Limiting

Each log entry has a `risk_score` (0–100):
- **0–29**: Safe — normal traffic
- **30–69**: Warning — elevated frequency
- **70–100**: Blocked — abnormal spike, alert auto-created

Risk score is computed per IP per API based on request frequency in the last 60 seconds.
