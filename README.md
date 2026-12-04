# MarketMart

Social marketplace with M-Pesa payments, built with **FastAPI + SQLAlchemy**.

A decoupled architecture: FastAPI serves a pure JSON REST API; the frontend is a vanilla JS/CSS SPA mounted at `/`.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 + Alembic |
| Auth | JWT (`python-jose`) + `bcrypt`, HTTP-only cookies |
| Payments | Safaricom M-Pesa STK Push (`httpx` async client) |
| Frontend | Vanilla JS SPA (`staticfiles/`) |
| Database | SQLite (dev) / MySQL or PostgreSQL (prod) |
| Server | Uvicorn (dev) / Gunicorn + UvicornWorker (prod) |

---

## Getting Started

### 1. Clone & Install

```bash
git clone <repo-url>
cd market-mart
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment

Copy the example environment template to `.env`:

```bash
cp .env.example .env
```

Edit `.env` to set your credentials and configuration options. Refer to the [Environment Variables Reference](#environment-variables-reference) section below for detailed context on each parameter.

### 3. Run Database Migrations

```bash
.venv/bin/alembic upgrade head
```

### 4. Start the Development Server

```bash
bash scripts/dev.sh
# or manually:
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Web App (SPA): <http://localhost:8000>
- Interactive API Docs (Debug mode only): <http://localhost:8000/api/docs>

---

## Environment Variables Reference

All application configurations are managed using Pydantic Settings (`app/config.py`). The configuration is loaded from environment variables or the local `.env` file.

> [!IMPORTANT]
> Never commit `.env` or sensitive credentials to Git repository. Ensure `.gitignore` is active.

| Variable Name | Required | Default / Example | Description |
|---|---|---|---|
| `APP_BASE_URL` | **Yes** | `http://localhost:8000` | Public URL of the application. Used for M-Pesa webhook callback URLs. |
| `DEBUG` | No | `False` | Enables debug mode and swagger docs at `/api/docs`. |
| `ALLOWED_HOSTS` | No | `["localhost", "127.0.0.1"]` | JSON array of permitted HTTP Host headers. |
| `SECRET_KEY` | **Yes** | `your_secret_key_32_chars` | Secret key used to sign JWT access tokens. |
| `JWT_EXPIRE_MINUTES` | No | `60` | JWT token expiration time in minutes. |
| `JWT_ALGORITHM` | No | `HS256` | Cryptographic algorithm for JWT signatures. |
| `DATABASE_URL` | **Yes** | `sqlite:///./test_market.db` | SQLAlchemy connection URI (SQLite, MySQL, or Postgres). |
| `CORS_ORIGINS` | No | `["http://localhost:8000"]` | JSON array of allowed origins for Cross-Origin Resource Sharing. |
| `EMAIL_HOST` | No | `smtp.gmail.com` | Hostname of the SMTP server for email delivery. |
| `EMAIL_PORT` | No | `587` | Port number for SMTP connection. |
| `EMAIL_USE_TLS` | No | `True` | Whether to enable TLS security for SMTP connection. |
| `EMAIL_HOST_USER` | **Yes** | `user@gmail.com` | Email address used for sending password reset emails. |
| `EMAIL_HOST_PASSWORD` | **Yes** | `app_password_here` | App Password (not primary account password) for SMTP. |
| `MPESA_CONSUMER_KEY` | **Yes** | `your_consumer_key` | Safaricom Daraja API Consumer Key. |
| `MPESA_CONSUMER_SECRET` | **Yes** | `your_consumer_secret` | Safaricom Daraja API Consumer Secret. |
| `MPESA_SHORTCODE` | **Yes** | `174379` | Lipa Na M-Pesa Shortcode (Paybill/Till Number). |
| `MPESA_PASSKEY` | **Yes** | `your_passkey` | Daraja API Passkey for STK Push initiation. |
| `MPESA_BASE_URL` | No | `https://sandbox.safaricom.co.ke` | Daraja API endpoint URL (Sandbox vs Production). |
| `MPESA_CALLBACK_TOKEN` | **Yes** | `random_secure_token` | Shared secret token validated on M-Pesa webhook callbacks. |

---

## M-Pesa & Webhook Testing (ngrok)

To receive live M-Pesa STK Push callbacks locally on your development machine:

1. Start `ngrok`:
   ```bash
   ngrok http 8000
   ```
2. Copy the forwarding URL (e.g. `https://xxxx-xxx-xxx.ngrok-free.app`).
3. Update `APP_BASE_URL` in your `.env` file:
   ```env
   APP_BASE_URL=https://xxxx-xxx-xxx.ngrok-free.app
   ```
4. Restart your development server. M-Pesa callbacks will now reach `APP_BASE_URL/api/payments/callback?token=...`.

---

## Running Tests

Execute the automated test suite using `pytest`:

```bash
.venv/bin/pytest tests/ -v
```

Tests run in an isolated SQLite database environment without invoking live M-Pesa or SMTP services (external network calls are mocked).

---

## Production Deployment

Production environments utilize `Gunicorn` with `UvicornWorker` managed by `systemd` behind an `Nginx` reverse proxy.

Run the setup script:

```bash
sudo bash scripts/setup_prod.sh your-domain.com
```

### Security Checklist for Production
- Set `DEBUG=False` in `.env`.
- Ensure `SECRET_KEY` is a strong random secret.
- Update `DATABASE_URL` to point to production database (e.g. MySQL / PostgreSQL).
- Enable HTTPS with Certbot: `sudo certbot --nginx -d your-domain.com`.
- Verify `.env` permissions: `chmod 600 .env`.

---

## Project Structure

```
market-mart/
├── app/
│   ├── main.py          # FastAPI factory + lifespan hooks
│   ├── config.py        # Pydantic Settings (env validation)
│   ├── database.py      # SQLAlchemy engine & session factory
│   ├── dependencies.py  # Auth dependencies (get_current_user)
│   ├── models/          # SQLAlchemy ORM models
│   ├── routers/         # REST API routers (auth, users, posts, marketplace, payments)
│   ├── schemas/         # Pydantic request/response validation schemas
│   └── services/        # Business logic (auth, email, mpesa)
├── staticfiles/         # SPA Client Assets (HTML, CSS, JS)
├── media/               # User upload storage
├── alembic/             # Database migration scripts
├── scripts/
│   ├── dev.sh           # Local development startup script
│   └── setup_prod.sh    # Production systemd & nginx setup script
├── tests/               # Pytest test suite
├── .env                 # Local environment file (ignored by Git)
├── .env.example         # Environment template
├── .gitignore           # Git ignore policy
├── requirements.txt     # Python dependencies
└── alembic.ini          # Alembic configuration
```