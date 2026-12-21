# LocusAdvisory — Technical Architecture

This document describes the internal architecture, data flow, forecasting math, and database schema of LocusAdvisory.

## 1. System Overview

LocusAdvisory is a **personal wealth management and forward-looking forecasting platform**. It consolidates assets across 9 predefined "Statement of Work" (SOW) types, visualizes net worth with multi-currency support, and projects the future using four forecasting methods — deterministic, Monte Carlo stochastic, linear trend, and scenario analysis.

```
┌─────────────────────┐
│   frontend.html      │  ← Single-page app (dark/light theme)
└─────────┬───────────┘
          │ HTTP / JSON API
┌─────────▼───────────┐
│      web.py          │  ← Flask server (610 lines)
│   Auth + REST API    │
└─────────┬───────────┘
          │
 ┌────────┼────────────────────┐
 ▼        ▼                    ▼
┌──────┐ ┌────────┐   ┌──────────────┐
│db.py │ │main.py │   │  emailer.py  │
│SQLite│ │CLI pipe│   │  SMTP / dev  │
│Turso │ │forecast│   │  verification│
└──┬───┘ └──┬─────┘   └──────────────┘
   │        │
   └───┬────┘
       ▼
┌─────────────────┐
│ forecast_engine │  ← Core forecasting algorithms
│  · Deterministic│
│  · Monte Carlo  │
│  · Linear Trend  │
│  · Scenarios    │
└────────┬────────┘
         ▼
┌─────────────────┐
│   breakdown.py   │  ← Monthly totals, %, asset/liability split
└────────┬────────┘
         ▼
  ┌──────┼──────┬────────┐
  ▼      ▼      ▼        ▼
sow_types currencies excel_parser
```

## 2. SOW Types (Statement of Work)

9 asset/liability categories defined in `src/sow_types.py`. Each carries a default annual growth rate, default monthly contribution, and an `is_asset` flag that determines net worth calculation.

| SOW Type | Default Annual Growth | Default Monthly Contribution | Is Asset? |
|----------|----------------------|------------------------------|-----------|
| `cash` | 0.00 (0%) | 0 | ✅ |
| `savings` | 0.05 (5%) | 0 | ✅ |
| `income` | 0.05 (5%) | +10,000 | ✅ |
| `investment` | 0.06 (6%) | 0 | ✅ |
| `retirement` | 0.06 (6%) | 0 | ✅ |
| `real_estate` | 0.04 (4%) | 0 | ✅ |
| `crypto` | 0.10 (10%) | 0 | ✅ |
| `personal_property` | 0.02 (2%) | 0 | ✅ |
| `credit` | 0.05 (5%) | -5,000 | ❌ (liability) |

Per-user overrides are stored in the `user_sow_overrides` table. Overrides take precedence over defaults in all forecasting paths.

## 3. Forecasting Engine (`src/forecast_engine.py`)

### 3.1 Deterministic Forecast

The base projection used by the `forecast_sow` function.

```
monthly_growth = (1 + annual_growth)^(1/12) - 1

For each future month t:
    value[t+1] = value[t] × (1 + monthly_growth) + monthly_contribution
```

This is a **compound growth model with periodic additions**. It assumes:
- Growth compounds continuously (annual rate decomposed to monthly effective rate)
- Monthly contributions are constant and applied at end of period
- No correlation between growth and contributions

### 3.2 Monte Carlo Simulation

Implemented in `forecast_sow_monte_carlo`. Produces **P5 / P50 / P95** confidence bands.

Algorithm per simulation run:
1. Sample `growth_rate` uniformly from `[min_growth, max_growth]`
2. For each month, generate `shock ~ N(0, volatility)` (Gaussian)
3. Apply deterministic formula but with the sampled rate plus shock:
   ```
   value[t+1] = value[t] × (1 + monthly(growth_rate) + shock) + contribution
   ```
4. Repeat for all months
5. After 500 runs (default), sort results and pick percentiles

**Volatility estimation** (`_compute_volatility`):
- Computed from historical monthly returns via sample standard deviation
- Monthly return = `(v[t] - v[t-1]) / v[t-1]`
- Falls back to `0.02` if fewer than 3 historical data points exist

### 3.3 Linear Trend Extrapolation

Implemented in `forecast_sow_trend`. Uses Ordinary Least Squares (OLS) regression on historical monthly values, then extrapolates the slope forward.

```
y = historical monthly values
x = 0, 1, 2, ... (month index)

slope = Cov(x, y) / Var(x)
intercept = mean(y) - slope × mean(x)

future value at month n = intercept + slope × n
```

This is the simplest model — it captures linear drift but ignores compounding and any non-linear shape.

### 3.4 Scenario Analysis

Implemented in `forecast_sow_scenarios`. Three deterministic runs with different growth assumptions:

| Scenario | Growth rate used |
|----------|------------------|
| **Conservative** | `min_growth` |
| **Moderate** | `(min_growth + max_growth) / 2` |
| **Aggressive** | `max_growth` |

Each scenario still follows the compound growth + contribution formula from section 3.1.

## 4. Breakdown Module (`src/breakdown.py`)

Consumes forecast results and computes financial metrics:

| Function | What it produces |
|----------|------------------|
| `compute_monthly_totals` | Total value per forecast month (sums all SOWs) |
| `compute_pct_breakdown` | Percentage of total value per SOW name or SOW type |
| `compute_asset_liability_split` | Assets (is_asset=true) vs Liabilities (is_asset=false) totals |
| `compute_net_worth` | Assets - Liabilities per month |
| `compute_net_worth_growth` | Total % growth from start to forecast horizon + monthly CAGR |

Multi-currency conversion happens inside these functions via the `currencies.convert_to_currency` helper.

## 5. Currency System (`src/currencies.py`)

- 10 supported currencies: HKD, USD, EUR, GBP, JPY, CNY, AUD, CAD, SGD, CHF
- Default display currency: **HKD**
- Users can override any exchange rate in `user_settings`
- All monetary sums in breakdown flows are converted to the user's display currency

```python
convert_to_currency(amount, from_currency, to_currency, rates_dict)
```

## 6. Database (`src/db.py`)

### 6.1 Dual-Backend Architecture

The `Database` class auto-selects a backend at init:

| Backend | When active | Storage |
|---------|-------------|---------|
| **SQLite** (default) | `TURSO_URL` is unset | Local file at `DB_PATH` (default `./data/locus.db`) |
| **Turso** | `TURSO_URL` + `TURSO_AUTH_TOKEN` are set | Cloud-hosted SQLite via REST API |

Turso integration is implemented through `_TursoConn` and `_TursoCursor` classes that emulate the Python `sqlite3` interface. All higher-level code calls `conn.execute(sql, params)` and is backend-agnostic.

### 6.2 Schema

```sql
CREATE TABLE users (
    id             INTEGER PRIMARY KEY,
    username       TEXT UNIQUE NOT NULL,
    email          TEXT UNIQUE NOT NULL,
    password_hash  TEXT NOT NULL,
    verified       INTEGER DEFAULT 0,   -- 1 = email verified
    created_at     TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE assets (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL,        -- FK → users.id
    name        TEXT NOT NULL,
    sow_type    TEXT NOT NULL,            -- e.g. 'investment', 'income'
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE monthly_values (
    id        INTEGER PRIMARY KEY,
    asset_id  INTEGER NOT NULL,           -- FK → assets.id
    month     TEXT NOT NULL,              -- 'YYYY-MM'
    value     REAL NOT NULL,
    FOREIGN KEY (asset_id) REFERENCES assets(id)
);

CREATE TABLE forecast_configs (
    id              INTEGER PRIMARY KEY,
    user_id         INTEGER NOT NULL,
    forecast_months INTEGER DEFAULT 12,
    growth_overrides TEXT,                 -- JSON: {"investment": 0.07}
    min_growth      TEXT,                  -- JSON
    max_growth      TEXT,                  -- JSON
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE user_sow_overrides (
    id           INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL,
    sow_type     TEXT NOT NULL,
    annual_growth REAL,
    contribution  REAL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE user_settings (
    id              INTEGER PRIMARY KEY,
    user_id         INTEGER NOT NULL UNIQUE,
    display_currency TEXT DEFAULT 'HKD',
    exchange_rates  TEXT,                  -- JSON: {"USD": 7.80, "EUR": 8.45}
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE verification_codes (
    id          INTEGER PRIMARY KEY,
    identifier  TEXT NOT NULL,             -- email or username
    code        TEXT NOT NULL,             -- 6-digit
    purpose     TEXT NOT NULL,             -- 'register' or 'reset'
    expires_at  TEXT NOT NULL,             -- ISO datetime, 15-min TTL
    used        INTEGER DEFAULT 0
);

CREATE TABLE feedback (
    id        INTEGER PRIMARY KEY,
    user_id   INTEGER,                    -- nullable (anonymous allowed)
    rating    INTEGER,                     -- 1-5 stars
    comment   TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

All read/write paths enforce strict user isolation via `WHERE user_id = ?` conditions.

### 6.3 Password Hashing

Uses `hashlib.sha256` (plain SHA-256 hex digest). **Note:** this is not cryptographically recommended for production — consider migrating to bcrypt or argon2 with salting.

## 7. Authentication Flow (`src/web.py`)

### Register
```
POST /api/register
  {username, email, password}
    → INSERT into users (verified=0)
    → Generate 6-digit code → INSERT into verification_codes
    → Send email OR (dev mode) return code in response.dev_code

POST /api/verify
  {identifier, code, purpose='register'}
    → Mark code as used
    → SET users.verified = 1
```

### Sign In
```
POST /api/login
  {identifier, password}
    → LOOKUP user by username OR email
    → hash(password) == stored_password_hash
    → SET session['user_id']
```

### Forgot Password
```
POST /api/forgot
  {email}
    → Generate code → email
POST /api/reset
  {email, code, new_password}
    → UPDATE users SET password_hash = sha256(new_password)
```

### Dev Mode
When `SMTP_HOST` or `SMTP_USER` is missing:
- Verification codes return directly as `dev_code` in API responses
- Browser console logs codes
- `POST /api/verify` auto-approves (code match not required)

## 8. Data Flow Example

```
User uploads Excel:
┌──────────────────────────────────────────┐
│ SOW Name | SOW Type   | 2025-01 | 2025-02│
│ Salary   | income     | 8500    | 8700   │
│ Index Fd | investment | 25000   | 26250  │
│ Credit C | credit     | -3000   | -2800  │
└──────────────────────────────────────────┘
        │
        ▼
excel_parser.load_excel() → List[SOWData]
        │
        ▼
forecast_engine.forecast_sow() per SOW:
  monthly_growth = (1 + 0.05)^(1/12) - 1 = 0.00407
  income:     5200 × 1.00407 + 10000 = 15221.15
  investment: 22000 × 1.00487 + 0     = 22107.22
  credit:     -2600 × 1.00407 + -5000 = -7610.52
        │
        ▼
breakdown.compute_*:
  Net worth = (15221 + 22107) - 7610 = 29718
  Investment % = 22107 / 29718 = 74.4%
        │
        ▼
main.py assembles result dict → JSON or HTML dashboard
```

## 9. Web API Endpoints (selected)

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/api/register` | Create account + send verify code | No |
| POST | `/api/verify` | Verify email with code | No |
| POST | `/api/login` | Authenticate + create session | No |
| POST | `/api/logout` | Clear session | Yes |
| POST | `/api/forgot` | Request password reset code | No |
| POST | `/api/reset` | Reset password with code | No |
| GET  | `/api/user` | Current user info | Yes |
| GET  | `/api/assets` | List user's assets | Yes |
| POST | `/api/assets` | Add asset | Yes |
| DELETE | `/api/assets/<id>` | Delete asset | Yes |
| POST | `/api/assets/<id>/mv` | Add monthly value | Yes |
| POST | `/api/import` | Excel upload → DB | Yes |
| GET  | `/api/forecast` | Run deterministic forecast | Yes |
| GET  | `/api/forecast/stochastic` | Run Monte Carlo + trends + scenarios | Yes |
| GET  | `/api/overrides` | Get SOW type overrides | Yes |
| POST | `/api/overrides` | Set SOW type overrides | Yes |
| GET  | `/api/settings` | Get user settings (currency/rates) | Yes |
| POST | `/api/settings` | Update settings | Yes |
| POST | `/api/feedback` | Submit feedback | Optional |

## 10. Known Issues

| # | Severity | File | Issue |
|---|----------|------|-------|
| 1 | 🔴 Security | `db.py` | Passwords hashed with plain SHA-256 — no salt, no KDF |
| 2 | 🟡 Test | `tests/test_pipeline.py:41` | Test expects `investment.default_annual_growth == 0.07` but `sow_types.py` defines `0.06` |
| 3 | 🟡 Coverage | `tests/test_pipeline.py` | Only deterministic forecasts tested — Monte Carlo, trend, scenarios have zero test coverage |
| 4 | 🟢 Minor | `web.py:55` | Email regex is permissive but functional |

## 11. File Index

| File | Lines | Role |
|------|-------|------|
| `src/forecast_engine.py` | 445 | Forecasting algorithms |
| `src/db.py` | 787 | Database + auth (SQLite / Turso) |
| `src/main.py` | 780 | CLI pipeline orchestration |
| `src/web.py` | 610 | Flask REST API server |
| `src/breakdown.py` | 265 | Financial metrics from forecasts |
| `src/excel_parser.py` | 296 | Excel ↔ SOWData model |
| `src/emailer.py` | 85 | SMTP / dev-mode email |
| `src/currencies.py` | 56 | Currency registry |
| `src/sow_types.py` | 85 | SOW type registry + defaults |
| `src/config.py` | 32 | Environment config |
| `src/visualize.py` | ~250 | HTML dashboard generation |
| `tests/test_pipeline.py` | ~100 | Unit tests |