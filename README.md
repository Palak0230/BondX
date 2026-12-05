# BondX — High-Precision Bond Pricing & Fixed-Income Analytics Engine

**BondX** is a deterministic, high-throughput fixed-income pricing and quantitative analytics platform built for the **Yubi Engineering Campus Challenge (Problem 1)**.

> **Simulated Data Notice**: BondX is a simulated engineering system. All seeded bond instruments, market yield curves, and demand elasticity simulations use clearly labelled synthetic data and are not connected to Yubi's production infrastructure or live market feeds.

---

## Architecture Overview

```mermaid
flowchart TB
    FE["React 18 + TypeScript + Vite + Tailwind\n(13 Institutional Analytics Views)"]
    API["FastAPI REST API (/api/v1/*)\nPydantic v2 • Rate Limiting • Structured JSON Logs"]
    SVC["Application Services\nPricing • Bond CRUD • Batch CSV • Portfolio • Benchmarks"]
    ENG["Core Quantitative Engine\nDay-Count • Calendars • Cash-Flows • DCF Pricer • Brent YTM • Vectorized NumPy"]
    ANL["Risk & Simulation\nDuration • Convexity • DV01 • Rate Shocks • Demand Elasticity"]
    MKT["Market Data Subsystem\nYield Curves • Linear & Log-Linear DF Interpolation • Synthetic Provider"]
    DB[("PostgreSQL 16 + Alembic\n(SQLite supported for local non-Docker dev)")]

    FE -->|HTTP/JSON| API
    API --> SVC
    SVC --> ENG
    SVC --> ANL
    SVC --> MKT
    SVC --> DB
```

---

## Technology Stack

- **Backend**: Python 3.12 (`3.12.16`), FastAPI (`0.115.6`), Pydantic v2 (`2.10.4`), NumPy (`2.2.1`), SciPy (`1.15.0`), SQLAlchemy (`2.0.36`), Alembic (`1.14.0`), `psycopg[binary]` (`3.2.3`).
- **Frontend**: React (`18.3.1`), TypeScript (`5.7.2`), Vite (`6.0.6`), Tailwind CSS (`3.4.17`), Recharts (`2.15.0`), TanStack React Query (`5.62.7`), React Hook Form (`7.54.2`).
- **Testing & Benchmarking**: `pytest`, `hypothesis`, `httpx`, `locust`, `psutil`.
- **Infrastructure**: Docker, Docker Compose, PostgreSQL 16, Nginx, Makefile.

---

## Financial Calculation Methodology

1. **Day-Count Conventions** ([day_count.py]):
   - `ACT/ACT_ISDA`: Splits across calendar years, dividing by `366` in leap years and `365` in common years.
   - `ACT/ACT_ICMA`: ICMA Rule 251 using reference coupon periods (`days / (f * ref_days)`) with quasi-coupon decomposition for long stubs.
   - `ACT/360`, `ACT/365F`, `30/360_US` (NASD with end-of-February EOM rule), and `30E/360` (Eurobond basis).
2. **Cash-Flow Generation** ([cashflows.py]):
   - Annual (`1`), Semiannual (`2`), Quarterly (`4`), Monthly (`12`), and Zero-Coupon (`0`).
   - Fixed, Zero-Coupon, Floating (benchmark + spread bps), and Linear/Custom Amortizing structures.
   - Irregular first/last stubs, business-day rules (`UNADJUSTED`, `FOLLOWING`, `MODIFIED_FOLLOWING`, `PRECEDING`), and `US_GOVT`, `TARGET`, `INDIA_INR`, `NONE` calendars.
3. **Discounted Cash-Flow Pricing** ([pricer.py]):
   - Computes $P_{\text{dirty}} = \sum CF_i / (1 + y/m)^{t_i}$ using exact fractional/year-fraction exponents on irregular stubs, `Decimal` inputs/outputs rounded only at output (`ROUND_HALF_UP`), and enforces $P_{\text{clean}} = P_{\text{dirty}} - AI$.
4. **Yield-to-Maturity Solver** ([ytm_solver.py]):
   - Uses `scipy.optimize.brentq` with adaptive bracketing over $(-m, +\infty)$ and reports iterations, convergence status, and pricing residual.
5. **Risk Analytics & Yield Shocks** ([risk.py]):
   - Macaulay Duration, Modified Duration, Dollar Duration, central-difference & analytical DV01, Convexity, and 8 yield shocks (`-200` to `+200` bps).
6. **Demand Elasticity** ([elasticity.py]):
   - Computes $\text{PED} = \%\Delta Q / \%\Delta P$ with zero-price-change and zero-base-demand guards, clearly marked as simulated analytical demand.

---

## Directory Structure

```text
BondX/
├── src/                    # Public Python engine facade (Yubi standard root layout)
├── tests/                  # Root adversarial & end-to-end evaluation test suite
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI v1 REST + JWT/RBAC auth endpoints
│   │   ├── analytics/      # Duration, convexity, DV01, portfolio, demand elasticity
│   │   ├── core/           # Config, JWT/PBKDF2 auth, structured logging, exceptions, rate limiter
│   │   ├── database/       # SQLAlchemy engine/sessions & synthetic seeder
│   │   ├── engine/         # Day-count, calendar, cashflows, DCF pricer, YTM, NumPy batch
│   │   ├── market/         # Yield curves, interpolation, synthetic provider
│   │   ├── models/         # ORM models (11 tables incl. users)
│   │   ├── schemas/        # Pydantic v2 validation schemas
│   │   ├── services/       # Orchestration & CSV ingestion
│   │   └── utils/          # Decimal precision & finiteness guards
│   ├── migrations/         # Alembic schema migrations (0001, 0002)
│   ├── tests/              # Unit, Hypothesis, RBAC & HTTPX API tests
│   └── requirements.txt    # Pinned Python dependencies
├── frontend/               # React + TypeScript + Vite landing page & 13-view INR/USD workbench
├── benchmarks/             # Throughput benchmark & Locust load test
├── sample_data/bonds.csv   # 15-bond synthetic CSV dataset
├── docs/                   # TECHNICAL_DEFENSE.md & AUDIT_LOG.md
├── Dockerfile              # Standalone single-container full-stack build (`docker run`)
├── docker-compose.yml      # Full Postgres 16 + Backend + Nginx stack (`make run`)
├── pyproject.toml          # Root pytest configuration
├── Makefile
├── SUBMISSION.md
└── README.md
```

---

## Quick Start (One-Command Docker Execution)

**Option A — Full Stack with PostgreSQL 16 (`make run`):**
```bash
cp .env.example .env
make run
```
Starts PostgreSQL 16, runs `alembic upgrade head`, seeds synthetic instruments, curves & RBAC accounts, and exposes the frontend at `http://localhost:3000` and API docs at `http://localhost:8000/docs`.

**Option B — Single-Container Standalone (`docker build` + `docker run`):**
```bash
docker build -t bondx . && docker run -p 8000:8000 bondx
```
Runs migrations, seeds demonstration data, and serves both the React UI and FastAPI API at `http://localhost:8000`.

### Demo RBAC Accounts (Seeded Automatically)
- **Admin**: `admin@bondx.io` / `Admin@BondX2026`
- **Quant Analyst**: `quant@bondx.io` / `Quant@BondX2026`
- **Viewer**: `viewer@bondx.io` / `Viewer@BondX2026`

### Local Development (Without Docker)

**Backend** (from `backend/`):
```bash
uv venv --python 3.12.16 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
set DATABASE_URL=sqlite:///./bondx_local.db
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Frontend** (from `frontend/`):
```bash
npm install
npm run dev
```

---

## Sample API Input & Output

```bash
curl -X POST http://localhost:8000/api/v1/pricing/calculate \
  -H "Content-Type: application/json" \
  -d '{"bond_id": 1}'
```

Returns `clean_price`, `dirty_price`, `accrued_interest`, `ytm`, `macaulay_duration`, `modified_duration`, `dv01`, `convexity`, `latency_ms`, full discounted `cashflows`, and `explanation`. Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

---

## Testing & Benchmarks

**Run Full Test Suite (50 tests across unit, Hypothesis, RBAC, adversarial & HTTPX):**
```bash
.\backend\.venv\Scripts\python.exe -m pytest -v
```

**Run Throughput & Latency Benchmarks (100 to 50,000 bonds):**
```bash
.\backend\.venv\Scripts\python.exe .\benchmarks\pricing_benchmark.py
```

**Run Locust Load Test:**
```bash
.\backend\.venv\Scripts\locust.exe -f benchmarks/load_test.py --host http://localhost:8000 --headless -u 50 -r 10 -t 30s
```

### Measured Local Benchmark Summary (`benchmarks/results/latest_benchmark.json`)
Measured on Windows 11, Python 3.12.16, Intel64 16 logical CPUs, 15.68 GB RAM:

| Workload | Reference (ms) | Reference (/s) | Optimized (ms) | Optimized (/s) | Speedup | Max Price Diff |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 47.60 | 2,101.0 | 56.99 | 1,754.7 | 0.84x | `0.00e+00` |
| 1,000 | 477.19 | 2,095.6 | 89.88 | 11,125.5 | 5.31x | `0.00e+00` |
| 10,000 | 15,326.48 | 652.5 | 1,378.50 | 7,254.3 | 11.12x | `0.00e+00` |
| 50,000 | 26,870.60 | 1,860.8 | 2,027.70 | 24,658.5 | 13.25x | `0.00e+00` |

---

## Environment Variables

See [`.env.example`](file:///d:/Projects/BondX/.env.example) for `DATABASE_URL`, `APP_ENV`, `CORS_ORIGINS`, `RATE_LIMIT_REQUESTS_PER_MINUTE`, `MAX_CSV_UPLOAD_BYTES`, `MAX_CSV_ROWS`, and `DEFAULT_OUTPUT_PRECISION`.

## Limitations & Assumptions

- Callable/puttable flags (`is_callable`, `is_puttable`) are persisted on bond term sheets, but option-adjusted pricing (lattice/OAS) is not implemented; valuation uses deterministic maturity cash flows.
- `ACT/ACT_ICMA` uses a notional `(12 // freq)`-month reference period when called standalone without schedule context.
- Seeded market curves and demand elasticity curves are synthetic simulations, not live institutional feeds.
