# BondX AI Assistance & Engineering Audit Log

## LLM Engines & AI Development Utilities Used
- **LLM Engine**: Google Gemini
- **AI Development Utility**: Antigravity IDE coding assistant (used for repository scaffolding, quantitative financial module drafting, test generation, React + TypeScript dashboard implementation, and refactoring).

---

## Genuine Issue #1: Incorrect Mathematical Boundary Assumption in Brent YTM Solver Test
- **Where**: `backend/tests/test_ytm_solver.py::test_ytm_invalid_prices_rejected`.
- **What went wrong**: AI initially wrote `solve_ytm(ts, 1e9)` expecting `ConvergenceError` under the assumption that a bond price of `1e9` was unreachable. Executing `pytest` failed with `Failed: DID NOT RAISE <class 'app.core.exceptions.ConvergenceError'>`.
- **Technical Diagnosis**: For semiannual compounding ($m = 2$), the discounting factor $(1 + y/2)^{-t}$ diverges toward $+\infty$ as $y \to -2^+$. Because `solve_ytm` searches down to `-float(m) + 1e-4` (`-1.9999`), the bracket includes prices on the order of $10^{30}$, making `1e9` a mathematically solvable root inside the negative-yield domain.
- **Fix & Verification**: Replaced the assertion with genuine out-of-bracket extremes (`1e50` exceeding $P(-m + 10^{-4})$ and `1e-12` below $P(10.0)$) and verified `pytest` passes cleanly.

## Genuine Issue #2: Tailwind CSS Custom Utility Ignored (`dark:bondx-workbench-bg`)
- **Where**: `frontend/src/index.css` and `frontend/src/layouts/DashboardLayout.tsx`.
- **What went wrong**: `.bondx-workbench-bg` was defined at top level outside `@layer utilities`, causing Tailwind v3 to ignore `dark:bondx-workbench-bg` and fall back to `bg-slate-50` (white) behind dark-mode cards and white typography.
- **Technical Diagnosis & Fix**: Observed directly in the live browser UI. Moved `.bondx-workbench-bg` into `@layer utilities`, bound it explicitly via `darkMode`, and verified via `tsc -b && vite build`.

## Genuine Issue #3: Frontend TypeScript `import.meta.env` & Invalid Dependency Pin
- **Where**: `frontend/src/services/api.ts` and `frontend/package.json`.
- **What went wrong**: `npm install` failed with `ETARGET: No matching version found for @types/react-dom@18.3.14`, and `tsc -b` failed with `TS2339: Property 'env' does not exist on type 'ImportMeta'` due to a missing `vite-env.d.ts`.
- **Technical Diagnosis & Fix**: Verified published versions via `npm view "@types/react-dom@18.3.*" version`, pinned `@types/react-dom` to `18.3.7`, created `frontend/src/vite-env.d.ts`, and confirmed clean `tsc -b && vite build`.

## Genuine Issue #4: Locust Load Test Missing JWT Auth & Missing `.dockerignore`
- **Where**: `benchmarks/load_test.py` and root/`backend`/`frontend` Docker contexts.
- **What went wrong**: After adding JWT RBAC to API endpoints, `benchmarks/load_test.py` still sent unauthenticated requests (which would return `401`), and missing `.dockerignore` files would have copied Windows `.venv/` and `node_modules/` into Linux container builds.
- **Technical Diagnosis & Fix**: Caught during pre-submission systems audit; added `on_start()` JWT login to `BondXApiUser` in `benchmarks/load_test.py` and added `.dockerignore` files at root, `backend/`, and `frontend/`.
