# Submission Header: Problem 1 – High-Precision Bond Pricing Engine

- **Candidate Name**: `Palak Pandey`
- **Institution Name**: `VIT Bhopal University`
- **Roll Number**: `23BCE11061`
- **GitHub Repository Link**: `https://github.com/Palak0230/High-Precision-Bond-Pricing-Engine`
- **Target Commit Hash**: `a0c9eab43ffff11681f1451196165b9a49f2bb6a`

---

## 1. Problem Definition
Institutional fixed-income desks need a deterministic, high-throughput pricing engine supporting yield curves, complex term-sheet conventions, exact day-count fractions, irregular coupon schedules, YTM root-finding, interest-rate risk sensitivities, and demand elasticity without floating-point drift or batch failure propagation.

## 2. Solution Approach with Use Case
**BondX** is a modular-monolith platform combining a deterministic quantitative core (`backend/app/engine/`, exposed via `src/`), risk/elasticity analytics (`backend/app/analytics/`), a replaceable synthetic market data layer (`backend/app/market/`), PostgreSQL persistence, JWT RBAC security, and a 13-view React TypeScript workbench. Analysts sign in via JWT, price bonds in INR or USD, inspect cash flows, solve YTM, simulate $\pm 200$ bps shocks, model simulated demand elasticity, and execute CSV bulk pricing with per-row error isolation.

## 3. User Interface Design
The React + Tailwind + Recharts application ([`App.tsx`]) features a fluted-glass obsidian-aurora landing page ([`LandingPage.tsx`]), JWT Login/Register modal with role presets, global `INR (₹) / USD ($)` currency switching, and dedicated URL routes across 13 workbench views: Overview, Bond Pricing, Bond Explorer, Portfolio Analytics, Cash Flow Analysis, Yield Curve, Risk Analytics, Market Simulation, Demand Elasticity, Bulk Pricing, Benchmarks, History, and Settings & Access. Simulated data and demand curves are explicitly labelled throughout.

## 4. System Architecture & Technical Approach
- **Quantitative Engine**: Separates contractual `Decimal` cash flows from `float64` discounting (`price_bond_raw`), applying `ROUND_HALF_UP` only at output boundaries. Implements six day-count conventions (`ACT/ACT_ISDA`, `ACT/ACT_ICMA` Rule 251, `ACT/360`, `ACT/365F`, `30/360_US` with Feb EOM, `30E/360`), four payment calendars (`US_GOVT`, `TARGET`, `INDIA_INR`, `NONE`), fixed/zero/floating/amortizing schedules, and irregular first/last stubs.
- **YTM & Risk**: Uses `scipy.optimize.brentq` with adaptive bracketing on $(-m, +\infty)$ and computes Macaulay/Modified/Dollar duration, finite-difference DV01, and discrete convexity.
- **Vectorized Batch Engine**: `price_batch_optimized` caches structural schedules, packs cash flows and period exponents into contiguous `np.float64` matrices, and computes SIMD discounting via `np.power` and `np.einsum`.
- **API, Auth & Persistence**: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic migrations targeting PostgreSQL 16 (with SQLite support for standalone container/local runs), PBKDF2-HMAC-SHA256 passwords, HS256 JWT tokens, and `ADMIN` / `QUANT_ANALYST` / `VIEWER` RBAC.

## 5. Invariants, Concurrency & Edge Conditions
Fifty automated `pytest`, Hypothesis property-based, HTTPX API, and adversarial tests verify core invariants:
- Determinism, yield monotonicity, coupon par parity, `Dirty = Clean + Accrued`, zero-coupon correctness, principal/amortization reconciliation, maturity bounds, YTM recovery ($<10^{-7}$ error), finite-number validation (`NaN`/`Inf` rejected), batch record isolation, portfolio market-value reconciliation, and day-count leap-year (`2024-02-29`) / 50-year maturity / Feb-EOM accuracy.
- Security & adversarial tests verify `401` unauthenticated rejection, `403` RBAC enforcement, expired/tampered JWT rejection, parameterized SQL-injection resistance, and demand-elasticity zero-division guards.

## 6. Empirical Benchmarks & Performance Metrics
Measured locally on Windows 11, Python 3.12.16, Intel64 16 logical CPUs, 15.68 GB RAM (`benchmarks/pricing_benchmark.py`, baseline synthetic fixed-rate multi-convention workload):

| Workload | Reference Total | Optimized Total | Optimized Throughput | Speedup | Max Price Diff |
|---:|---:|---:|---:|---:|---:|
| 100 bonds | 47.60 ms | 56.99 ms | 1,754.7 bonds/s | 0.84x | `0.00e+00` |
| 1,000 bonds | 477.19 ms | 89.88 ms | 11,125.5 bonds/s | 5.31x | `0.00e+00` |
| 10,000 bonds | 15,326.48 ms | 1,378.50 ms | 7,254.3 bonds/s | 11.12x | `0.00e+00` |
| 50,000 bonds | 26,870.60 ms | 2,027.70 ms | 24,658.5 bonds/s | 13.25x | `0.00e+00` |

Single-bond p50/p95/p99 latencies at the 50,000-bond run were `0.3059 ms` / `1.7467 ms` / `2.4568 ms` (171.91 MB RSS).

## 7. Trade-Off Analysis & Scalability Limits
- **Decimal vs. Float64**: Computing $(1+y/m)^{-t}$ in `float64` with `Decimal` cash-flow boundaries yields >13x batch speedup at 50k bonds with `0.00e+00` price divergence from the scalar reference.
- **Small-Batch Overhead**: At $N=100$, NumPy matrix packing adds ~9 ms overhead (`0.84x`); vectorization dominates for $N \ge 1,000$.
- **10x Bottlenecks**: Synchronous database audit writes (`PricingCalculation`) and pure-Python `datetime.date` schedule generation become primary bottlenecks at 10x scale; remediation involves batched async audit ingestion, Cython/Rust date stepping, and multi-worker uvicorn behind a load balancer.

## 8. AI Assistance Audit Log
- **LLM Engine & Tooling**: Google Gemini via Antigravity IDE coding assistant for scaffolding, quantitative drafting, test generation, and React UI implementation.
- **Defects Diagnosed & Fixed**: (1) In `test_ytm_solver.py`, AI assumed `target_price=1e9` exceeded the Brent bracket (`DID NOT RAISE ConvergenceError`); for $m=2$, $(1+y/2)^{-t}\to\infty$ as $y\to -2^+$, so `solve_ytm`'s `-m+1e-4` bound supports $\sim 10^{30}$. Fixed using true out-of-bracket bounds (`1e50`, `1e-12`). (2) `tsc -b` failed on `import.meta.env` (`TS2339`) and `npm install` rejected `@types/react-dom@18.3.14`; fixed via `vite-env.d.ts` and `18.3.7`. (3) Tailwind ignored `.bondx-workbench-bg` outside `@layer utilities`; moved into `@layer utilities`.
