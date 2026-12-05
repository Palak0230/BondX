# BondX Technical Defense Preparation

This document prepares quantitative, architectural, and systems-engineering answers grounded directly in the BondX codebase.

---

### 1. How does bond pricing work mathematically?
Bond pricing computes the present value of all future contractual cash flows (periodic coupons plus principal/redemption repayments) after the settlement date, discounted at the bond's yield to maturity:
$$P_{\text{dirty}} = \sum_{i=1}^{N} \frac{CF_i}{(1 + y/m)^{t_i}}$$
where $CF_i$ is the cash flow on payment date $d_i > d_{\text{settle}}$, $y$ is the annual nominal yield, $m$ is compounding frequency per year, and $t_i$ is the number of compounding periods from settlement to $d_i$.
In `backend/app/engine/pricer.py` (`price_bond_raw` and `_compute_time_periods_and_accrued`), regular periods increment $t_i$ by $1.0$, while initial/final irregular stubs and zero-coupon bonds increment by $m \cdot \text{year\_fraction}(d_{\text{prev}}, d_i)$.

### 2. Why does bond price decrease when market yield increases?
Because each future cash flow $CF_i > 0$ is divided by $(1 + y/m)^{t_i}$ with $t_i > 0$. Taking the first derivative with respect to yield $y$:
$$\frac{\partial P}{\partial y} = -\sum_{i=1}^{N} \frac{t_i}{m} \cdot \frac{CF_i}{(1 + y/m)^{t_i + 1}} < 0$$
The price-yield relationship is strictly monotonically decreasing and convex (verified in `test_invariant_2_price_monotonicity` and `test_hypothesis_pricing_invariants`).

### 3. What is the difference between clean price and dirty price?
- **Dirty price ($P_{\text{dirty}}$)** is the full economic present value of the bond, including interest earned since the last coupon date.
- **Accrued interest ($AI$)** is the seller's pro-rata share of the current coupon from the previous accrual date to the settlement date using the bond's day-count convention.
- **Clean price ($P_{\text{clean}}$)** is the quoted price excluding accrued interest: $P_{\text{clean}} = P_{\text{dirty}} - AI$.
In `backend/app/engine/pricer.py` (`price_bond`), `clean_dec = dirty_dec - accrued_dec` is enforced after final quantization so `Dirty = Clean + Accrued` holds identically without rounding drift.

### 4. What are day-count conventions?
Day-count conventions define the year fraction $\alpha(d_1, d_2)$ used to compute coupon accruals, accrued interest, and irregular period exponents. `backend/app/engine/day_count.py` implements six standard conventions: `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `ACT/360`, `ACT/365F`, `30/360_US`, and `30E/360`, each with dedicated logic and reference tests in `backend/tests/test_day_count.py`.

### 5. Why is ACT/ACT different from ACT/365?
`ACT/365F` always divides actual elapsed days by a fixed denominator of `365`. By contrast:
- `ACT/ACT_ISDA` splits an interval across calendar year boundaries and divides days falling in a leap year by `366` and days in a common year by `365` (`_act_act_isda`).
- `ACT/ACT_ICMA` (ICMA Rule 251) divides elapsed days by $f \times \text{days}(d_{\text{ref,start}}, d_{\text{ref,end}})$ where $f$ is coupon frequency, ensuring every regular coupon period has an exact fraction of $1/f$ regardless of whether the period contains 181 or 184 days (`_act_act_icma`).

### 6. How do you calculate yield to maturity?
YTM is the annual nominal discount rate $y^*$ that sets the model dirty price equal to the market dirty price (or target clean price + accrued interest):
$$f(y) = P_{\text{dirty}}(y) - P_{\text{target,dirty}} = 0$$
`backend/app/engine/ytm_solver.py` (`solve_ytm`) evaluates $f(y)$ via `price_bond_raw` over a pre-generated schedule and finds the root using `scipy.optimize.brentq`.

### 7. Why did you select Brent's method?
Brent's method (`scipy.optimize.brentq`) combines the guaranteed convergence of bisection with the superlinear speed of secant and inverse quadratic interpolation, without requiring analytical derivatives during search (helpful when non-uniform stubs or complex amortization exist). For conventional fixed-income cash flows, $P(y)$ is strictly monotonic and continuous on $(-m, +\infty)$, guaranteeing a unique root inside any sign-changing bracket. `solve_ytm` uses adaptive bracketing across $[-m + 10^{-4}, 10.0]$ and reports iteration count, convergence status, and exact residual.

### 8. What is modified duration?
Modified duration measures first-order percentage price sensitivity to a unit change in yield:
$$D_{\text{mac}} = \frac{1}{P_{\text{dirty}}} \sum_{i=1}^{N} \frac{t_i}{m} \cdot PV_i, \qquad D_{\text{mod}} = \frac{D_{\text{mac}}}{1 + y/m} = -\frac{1}{P_{\text{dirty}}} \frac{\partial P_{\text{dirty}}}{\partial y}$$
Implemented in `backend/app/analytics/risk.py` (`compute_risk_metrics`).

### 9. What is convexity?
Convexity is the normalized second derivative of dirty price with respect to yield, capturing curvature that linear duration misses on large rate shocks:
$$C = \frac{1}{P_{\text{dirty}} \cdot m^2 (1 + y/m)^2} \sum_{i=1}^{N} PV_i \cdot t_i (t_i + 1)$$
The second-order Taylor approximation is $\Delta P \approx (-D_{\text{mod}}\Delta y + \frac{1}{2}C(\Delta y)^2) P_{\text{dirty}}$, verified across $\pm 200$ bps shocks in `compute_risk_metrics` and `test_risk_analytics.py`.

### 10. What is DV01?
DV01 (Dollar Value of an 01) is the dollar price change for a 1-basis-point ($0.0001$) decrease in yield. `compute_risk_metrics` computes both central finite-difference DV01 $\frac{P(y - 1\text{bp}) - P(y + 1\text{bp})}{2}$ and analytical DV01 $= D_{\text{mod}} \cdot P_{\text{dirty}} \cdot 10^{-4}$.

### 11. How does your cash-flow engine handle irregular periods?
In `backend/app/engine/cashflows.py` (`_generate_unadjusted_dates`), if explicit `first_coupon_date` or `last_coupon_date` are provided, regular periods are stepped backward between them and the boundary periods are flagged `is_stub = True`. When omitted, backward stepping from `maturity_date` automatically flags an initial stub if the backward anchor does not land on `issue_date`. For stubs, `pricer.py` uses `m * year_fraction(...)` for $t_i$ and `_act_act_icma` constructs quasi-coupon reference periods per ICMA Rule 251.

### 12. How do you ensure deterministic calculations?
- No randomness, timestamps, or external network calls exist anywhere in `app/engine/`, `app/analytics/`, or `app/market/`.
- Inputs are canonicalized via `BondTermSheet` (frozen dataclass) and hashed with SHA-256 (`_canonical_hash` in `pricing_service.py`).
- Floating-point reductions sum cash flows in strictly ascending period order (`period_index`), avoiding order-dependent parallel reduction drift.

### 13. How do you handle floating-point errors?
- Monetary inputs (`face_value`, `redemption_value`, `coupon_rate`, cash-flow amounts) use `Decimal`.
- Discounting runs in IEEE-754 `float64` (`price_bond_raw`) without intermediate rounding, and outputs are converted back and quantized once at the boundary via `quantize_decimal(..., ROUND_HALF_UP)` in `app/utils/decimal_utils.py`.
- `price_bond` enforces `clean_dec = dirty_dec - accrued_dec` after quantization so the Clean/Dirty/Accrued identity holds to the last digit.

### 14. How does batch pricing work?
`backend/app/engine/vectorized_pricer.py` exposes `price_batch_optimized` alongside `price_batch_reference`. It parses and validates each record inside a per-row `try/except` block (guaranteeing batch isolation), caches cash-flow schedules keyed by structural term-sheet tuples, packs cash flows and period exponents into contiguous zero-padded `np.float64` matrices `(N, P)`, and evaluates `np.power(bases[:, None], -t_mat)` and `np.einsum("ij,ij->i", cf_mat, dfs)` in SIMD-vectorized C loops.

### 15. What happens when 10,000 pricing requests arrive simultaneously?
1. FastAPI (`uvicorn`) handles asynchronous HTTP concurrency, while `RateLimitMiddleware` (`app/core/rate_limit.py`) protects against abusive bursts with a thread-safe sliding window.
2. Stateless pricing endpoints (`/api/v1/pricing/calculate` with `persist_history=False` or `/api/v1/pricing/batch`) avoid database write contention.
3. For persistent calculations, SQLAlchemy uses connection pooling (`pool_size=10, max_overflow=20` on PostgreSQL).
4. Under CPU-bound single-worker saturation, uvicorn workers scale across cores (`--workers N`), and batch payloads route multiple bonds through a single NumPy kernel invocation.

### 16. How do you prevent invalid financial inputs?
Defense-in-depth validation occurs at three layers:
1. **API boundary (`app/schemas/`)**: Pydantic v2 validates finite bounds, date ordering (`issue < maturity`, `settlement < maturity`), valid frequencies, and CSV size/row limits (`MAX_CSV_UPLOAD_BYTES`, `MAX_CSV_ROWS`).
2. **Numeric utility (`app/utils/decimal_utils.py`)**: `to_decimal` and `ensure_finite` reject `NaN`, `Inf`, `-Inf`, booleans, and malformed strings.
3. **Engine kernel (`cashflows.py`, `pricer.py`, `ytm_solver.py`)**: `validate_term_sheet` enforces positive principal, valid yield domain `1 + y/m > 0`, and non-negative amortization.

### 17. What are the bottlenecks at 10x throughput?
1. **Database audit writes (`PricingCalculation` INSERTs)**: persisting every single request synchronously commits to PostgreSQL; at 10x load, audit logging should move to batched async queues or toggleable sampling (`persist_history=False`).
2. **Schedule generation in pure Python `date` loops**: for completely heterogeneous 30-year monthly bonds, Python `date` object construction dominates over NumPy discounting; compiling schedule generation to Cython/Rust or precomputing date offsets in integer days eliminates this overhead.
3. **JSON serialization**: serializing 50,000 verbose JSON rows per HTTP response dominates network/CPU time compared to pricing math itself.

### 18. How does the market data subsystem work?
`backend/app/market/provider.py` defines an abstract `MarketDataProvider` interface implemented by `SyntheticMarketDataProvider` (generating labelled `USD`, `INR`, and `EUR` curves plus historical snapshots). `backend/app/market/curves.py` implements `LINEAR` spot-yield interpolation and `LOG_LINEAR_DF` (linear interpolation on $\ln DF(T)$) with flat endpoint extrapolation, persisted in `yield_curves` and `market_observations` tables.

### 19. How do you calculate demand elasticity?
`backend/app/analytics/elasticity.py` computes:
$$\text{PED} = \frac{\%\Delta Q}{\%\Delta P} = \frac{(Q_1 - Q_0)/Q_0}{(P_1 - P_0)/P_0}$$
It explicitly guards against zero price change ($\Delta P = 0 \implies \text{UNDEFINED\_ZERO\_PRICE\_CHANGE}$) and zero base demand ($Q_0 = 0 \implies \text{UNDEFINED\_ZERO\_BASE\_DEMAND}$), classifies elasticity (`PERFECTLY_INELASTIC`, `INELASTIC`, `UNIT_ELASTIC`, `ELASTIC`), and generates illustrative demand curves under `CONSTANT_ELASTICITY` ($Q(P) = Q_0 (P/P_0)^E$) or `LINEAR_DEMAND`, always tagged `is_simulated=True`.

### 20. What trade-offs did you make?
- **Modular monolith over microservices**: avoids distributed network/serialization overhead on tight pricing loops while preserving clean package boundaries (`engine/`, `analytics/`, `market/`, `services/`).
- **Decimal boundaries + Float64 discounting kernel**: pure `Decimal` power/log operations are orders of magnitude slower and incompatible with SciPy `brentq` / NumPy SIMD; using `Decimal` for contractual monetary amounts and `float64` without intermediate rounding achieves both financial exactness and high throughput.
- **PostgreSQL-first schema with SQLite dev/test compatibility**: uses standard SQLAlchemy 2.0 types (`Numeric`, `Date`, `JSON`) and Alembic `render_as_batch` so migrations and tests run identically in Docker PostgreSQL and local environments.
