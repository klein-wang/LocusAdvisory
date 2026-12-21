# LocusAdvisory

Personal wealth dashboard with forward-looking projections. Consolidate your assets, visualize your net worth, and forecast your financial future — with deterministic projections, Monte Carlo simulations, and scenario analysis.

## Features

- **Deterministic + Stochastic Forecasting** — Fixed-rate projection, Monte Carlo simulation (P5/P50/P95), linear trend extrapolation, and conservative/moderate/aggressive scenario analysis.
- **Financial Reporting Suite** — Accounting-style balance sheet, 4-group KPI framework (leverage, growth quality, contribution efficiency, diversification), and narrative forecast summary with automatic risk detection and sentiment scoring.
- **Multi-user Database** — SQLite-backed per-user asset management with strict access control. Each user's data is fully isolated.
- **Unified Net Worth View** — Consolidate 9 asset classes into a single dashboard.
- **Interactive Web App** — Single-page app with dark/light theme, dashboard, forecast engine, SOW data import/export, and currency conversion.
- **Email Auth Flow** — Registration via email verification code, username or email login, password reset via email, and feedback submission.
- **Dev-mode Fallbacks** — Email verification codes print to the browser console when no SMTP is configured, so local development is zero-config.

## Project Structure

```
LocusAdvisory/
├── .env.example                # Environment variable template
├── .gitignore
├── Procfile                    # Railway / Heroku entry (gunicorn)
├── gunicorn.conf.py
├── requirements.txt
│
├── src/                        # All library + app code
│   ├── config.py               # Centralized env var configuration
│   ├── web.py                  # Flask web app + API entry point
│   ├── main.py                 # CLI entry point (forecast, DB mgmt, sample gen)
│   ├── db.py                   # SQLite / Turso multi-user DB + auth
│   ├── emailer.py              # SMTP / dev-mode email sending
│   ├── sow_types.py            # 9 SOW type registry + default rates
│   ├── currencies.py           # Currency registry + default exchange rates
│   ├── excel_parser.py         # Excel → SOWData model
│   ├── db_loader.py            # Bridge: Database ↔ SOWData
│   ├── forecast_engine.py      # Deterministic + stochastic forecasting core
│   ├── breakdown.py            # Forecast result helpers + balance sheet + KPIs + forecast summary
│   ├── visualize.py            # HTML dashboard generation
│   ├── generate_sample.py      # Sample Excel generator (called by CLI)
│   ├── frontend.html           # Single-page app (served by web.py)
│   ├── __init__.py
│   ├── static/
│   │   └── logo.jpg
│   └── sample_data/
│       ├── sample_assets.xlsx
│       └── template_assets.xlsx
│
├── scripts/                    # One-off standalone utilities
│   └── generate_user_assets.py
│
├── tests/                      # Unit tests
│   └── test_pipeline.py
│
├── docs/                       # Technical documentation
│   └── ARCHITECTURE.md
│
├── data/                       # SQLite DB (auto-created, gitignored)
│   └── locus.db
└── output/                     # Generated files (gitignored)
    └── forecast_dashboard.html, *.xlsx, *.json
```

## Quick Start — Web App

```bash
cp .env.example .env            # then edit values as needed
pip install -r requirements.txt
python3 src/web.py              # http://127.0.0.1:5001
```

The web app provides:

| Tab | What it does |
|-----|-------------|
| **Welcome** | Guidance on using the platform, live stats overview, feedback form |
| **Dashboard** | Net worth trend, allocation doughnut, asset/liability bar charts |
| **Forecast** | Deterministic projection, Monte Carlo simulation, scenario analysis |
| **SOW Data** | Import from sample, add/edit/delete assets, record monthly values |
| **Currency** | Display currency selection + manual exchange rate overrides |
| **Settings** | Custom growth rate and contribution overrides per SOW type |

### Authentication

- **Register** — Choose username + email + password, enter a 6-digit verification code emailed to you.
- **Sign In** — Use **either** username or email as the identifier, plus password.
- **Forgot Password** — Request a verification code by email to reset.
- **Dev mode** — Without SMTP configured, verification codes appear in the browser console instead of being emailed.

## Quick Start — CLI

```bash
# Generate a sample Excel file
python3 src/main.py generate-sample

# Run forecast on an Excel file
python3 src/main.py run \
    --excel output/sample_wealth_data.xlsx \
    --stochastic \
    --monte-carlo-runs 500 \
    --visualize

# User management
python3 src/main.py user-create --username alice --email alice@example.com --password secret123
python3 src/main.py user-list

# Import Excel → DB, then forecast from DB
python3 src/main.py db-import --user-id 1 --excel output/sample_wealth_data.xlsx
python3 src/main.py run-db --user-id 1 --stochastic --visualize
```

## Stochastic Forecasting

```bash
python3 src/main.py run \
    --excel output/sample_wealth_data.xlsx \
    --stochastic \
    --min-growth investment=0.04 savings=0.02 \
    --max-growth investment=0.10 savings=0.05 \
    --monte-carlo-runs 500 \
    --forecast-months 36 \
    --visualize
```

| Flag | Description |
|------|-------------|
| `--stochastic` | Enable Monte Carlo + trend + scenario forecasting |
| `--min-growth` | Min growth rate per SOW type: `type=rate` |
| `--max-growth` | Max growth rate per SOW type: `type=rate` |
| `--monte-carlo-runs` | Number of simulation runs (default: 500) |
| `--forecast-months` | Months to forecast (default: 12) |
| `--visualize` | Generate HTML dashboard |
| `--output` | Output JSON path (default: stdout) |

## Reading the Financial Statements

Every forecast run produces three analytical reports alongside the projection trend: a **Balance Sheet**, a set of **Financial KPIs**, and a **Forecast Summary**. All three appear automatically in the Forecast tab of the web app and are returned as fields (`balance_sheet`, `kpis`, `forecast_summary`) in the `/api/forecast` response.

---

### Balance Sheet

The balance sheet follows the standard accounting identity: **Assets = Liabilities + Net Worth**. It presents a side-by-side comparison between the **most recent historical month** in your data and the **forecast end month**, so you can see exactly what changes over the horizon.

#### Categories

| Category | What it includes | Typical SOW types |
|----------|------------------|-------------------|
| **Current Assets** | Cash and highly liquid holdings | `cash`, `savings` |
| **Operating Assets** | Productive / cash-flow-generating assets | `income`, `real_estate` |
| **Investment Assets** | Market-driven growth assets | `investment`, `retirement`, `crypto` |
| **Capital Assets** | Long-term tangible/personal assets | `personal_property` |
| **Current Liabilities** | Outstanding debts | `credit` |

#### How to read the columns

| Column | Meaning |
|--------|---------|
| **Historical** | The value of each category at the most recent month you recorded in your SOW data. |
| **Forecast** | The projected value at the end of your forecast horizon. |
| **Change** | The absolute dollar change and percentage change from historical → forecast. Green/red coloring indicates direction. |

#### What to look for

- **Net Worth row** — the bottom line. This is the single most important number on the sheet.
- **Accounting identity check** — a green ✓ appears below the table confirming Assets = Liabilities + Net Worth holds perfectly (rounding errors < $0.01 are acceptable).
- **Liabilities growing faster than Assets** — a red flag that your debt is outpacing your asset base.
- **Category shifts** — e.g., Investment Assets growing while Capital Assets shrink could signal you're shifting toward growth-oriented holdings.

---

### Financial KPIs

KPIs are grouped into four analytical dimensions. Each KPI is computed for both the historical starting point and the forecast end, so you can see how your financial health evolves.

#### Leverage

Leverage measures how much debt you carry relative to your asset base.

| KPI | Formula | Healthy range | What it means |
|-----|---------|---------------|---------------|
| **Debt-to-Asset Ratio** | `Liabilities / Assets` | < 0.5 | What fraction of your total assets are funded by debt. Higher = riskier. |
| **Debt-to-Net-Worth Ratio** | `Liabilities / Net Worth` | < 1.0 | How many dollars of debt you have per dollar of equity. > 1.0 means you're more leveraged than you own outright. |
| **Asset Coverage Ratio** | `Assets / Liabilities` | > 2.0 | How easily you could sell assets to pay off all debt. < 1.0 = technically insolvent. |

Each leverage KPI includes an **interpretation** string (e.g., "Moderate leverage — keep an eye on debt growth") that auto-generates based on thresholds.

#### Growth Quality

Growth quality decomposes your total change to show whether assets are growing faster than liabilities — the foundational sign of improving net worth.

| KPI | What it means |
|-----|---------------|
| **Asset Growth** | % change in total assets over the forecast horizon |
| **Liability Growth** | % change in total liabilities over the forecast horizon |
| **Net Worth Growth** | % change in net worth (this is your bottom-line growth rate) |
| **Asset vs Liability Spread** | `Asset Growth − Liability Growth`. Positive = assets outpacing debt (good). Negative = debt growing faster than assets (bad). |

#### Contribution Efficiency

This is the "who's paying for the growth" breakdown. It answers: **how much of my forecast growth comes from me adding money vs. the money I already have compounding?**

| KPI | What it means |
|-----|---------------|
| **Total Contributions** | Sum of all money you plan to add across the forecast horizon (from `extra_monthly` overrides) |
| **Compound Growth** | The remaining growth — what your existing balance generates through returns alone |
| **Contribution % of Growth** | `Total Contributions / Total Growth × 100`. High means you're funding most growth yourself. Low means your assets are working hard for you. |
| **Compound % of Growth** | The complement. 100% − Contribution %. Shows self-sufficiency of your portfolio. |

A common goal: get **Compound % of Growth** above 50%, meaning your portfolio is generating more growth than you contribute manually.

#### Diversification

Diversification metrics tell you how concentrated (or spread out) your holdings are. These use the **forecast end** values since that's where your portfolio is headed.

| KPI | Formula / Meaning | Interpretation |
|-----|-------------------|----------------|
| **Top-3 Asset Concentration** | Value of your 3 largest SOW items ÷ Total portfolio value × 100% | < 50% = well diversified. > 70% = heavily concentrated — a single asset decline would hit hard. |
| **HHI Index** | Sum of squared market shares of all SOW items. Range: 0–10,000. | < 1,500 = diversified. 1,500–2,500 = moderately concentrated. > 2,500 = concentrated. 10,000 = single-asset portfolio. |

#### Scenario Resilience (Stochastic-only)

These KPIs only appear when you run a Monte Carlo simulation (`--stochastic` in CLI, "Enable stochastic forecast" in web app). They measure forecast uncertainty.

| KPI | What it means |
|-----|---------------|
| **P5 → P50 Spread** | % gap between the 5th percentile (conservative outcome) and the median outcome. Wider = more downside risk. |
| **P50 → P95 Spread** | % gap between median and 95th percentile (aggressive outcome). Wider = more upside potential. |
| **Confidence Range Width** | `(P95 − P5) / P50 × 100%`. The total forecast uncertainty band. Narrow band = high confidence. Wide band = the forecast is inherently uncertain (often means high-volatility assets like crypto dominate). |

---

### Forecast Summary

The Forecast Summary is a **narrative report** that translates the numbers into plain English. It sits at the top of the Forecast tab and is designed to be read quickly.

#### Sections

| Section | What it tells you |
|---------|-------------------|
| **Headline + Sentiment Badge** | A one-sentence summary (e.g., "Net worth forecast to grow 12.4% over 24 months") plus an auto-generated sentiment label: *Positive / Neutral / Warning* with an icon. |
| **Position Metrics** | Start net worth, forecast end net worth, the dollar change, and the percentage change — all side by side. |
| **Top Growth Drivers** | Your SOW items ranked by how much they contribute to total forecast growth. For each driver: the dollar contribution, the item's own growth rate, and its % of total portfolio growth. Negative drivers (items that are forecast to decline) also appear here with red bars. |
| **Risk Alerts** | Automatically detected risk conditions. Example alerts include: debt growing faster than assets, HHI concentration too high, net worth projected to decline, or a single asset contributing > 80% of total growth. Severity levels: **high** (⚠ red), **medium** (⚡ amber), **low** (ℹ blue). If no risks are detected, a green "All clear" message appears. |
| **Monte Carlo Confidence** | P5, P50, and P95 end values — only shown when stochastic mode is enabled. Lets you bound your expectations between conservative and aggressive outcomes. |

#### Interpreting the sentiment badge

The sentiment is derived from the balance sheet's overall trajectory:

- ✅ **Positive** — Assets outpace liabilities, net worth growth is strong, no major concentration risks.
- ◐ **Neutral** — Mixed signals, or growth is moderate with some concerns.
- ⚠ **Warning** — Net worth declining, liabilities growing faster than assets, or significant concentration risk detected.

Think of it as a quick sanity check before diving into the details. The Risk Alerts section tells you exactly *why* the sentiment landed where it did.

## CLI Reference

### Forecast commands (`run` / `run-db`)

| Flag | Description |
|------|-------------|
| `--excel` | Path to Excel file (`run` only) |
| `--user-id` | User ID (`run-db` only) |
| `--forecast-months` | Months to forecast (default: 12) |
| `--growth` | Growth overrides: `type=rate type=rate` |
| `--contribution` | Monthly contribution overrides: `type=amount` |
| `--sow-contribution` | Per-SOW contribution: `name=amount name=amount` |
| `--min-growth` | Min growth for stochastic |
| `--max-growth` | Max growth for stochastic |
| `--stochastic` | Enable stochastic forecasting |
| `--monte-carlo-runs` | Simulation count (default: 500) |
| `--output` | Output JSON path |
| `--visualize` | Generate HTML dashboard |

### Database commands

| Command | Flags | Description |
|---------|-------|-------------|
| `user-create` | `--username --email --password` | Create user |
| `user-list` | | List all users |
| `db-import` | `--user-id --excel` | Import Excel into DB |
| `asset-list` | `--user-id` | List user's assets |
| `asset-add` | `--user-id --name --sow-type` | Add asset |
| `asset-delete` | `--user-id --asset-id` | Delete asset |
| `mv-add` | `--user-id --asset-id --month --value` | Add monthly value |

## Excel Format

| SOW Name | SOW Type | 2025-01 | 2025-02 | ... |
|----------|----------|---------|---------|-----|
| Primary Salary | income | 8500 | 8700 | ... |
| Index Fund | investment | 25000 | 26250 | ... |

**SOW Types** (9 total): `cash`, `savings`, `income`, `investment`, `retirement`, `real_estate`, `crypto`, `personal_property`, `credit`

## Environment Variables

All configuration lives in one place — `src/config.py`. Copy `.env.example` to `.env`:

| Variable | Default | Purpose |
|----------|---------|---------|
| `SECRET_KEY` | `dev-secret-change-in-production` | Flask session secret |
| `CORS_ORIGINS` | `*` | Allowed origins for web API |
| `PORT` | `5001` | Web server port |
| `DB_PATH` | `./data/locus.db` | SQLite file path |
| `TURSO_URL` | *(unset)* | Turso REST URL (enables cloud DB) |
| `TURSO_AUTH_TOKEN` | *(unset)* | Turso auth token |
| `SMTP_HOST` | *(unset)* | SMTP server — unset → dev mode (codes print to console) |
| `SMTP_PORT` | `587` | SMTP port |
| `SMTP_USER` | *(unset)* | SMTP username |
| `SMTP_PASSWORD` | *(unset)* | SMTP password |
| `SMTP_USE_TLS` | `true` | Whether to use STARTTLS |
| `SMTP_FROM_EMAIL` | *(falls back to SMTP_USER)* | `From:` address for verification emails |
| `FEEDBACK_TO_EMAIL` | *(falls back to SMTP_USER)* | Where feedback submissions are forwarded |

### Dev-mode email

When `SMTP_HOST` or `SMTP_USER` is missing, the email system runs in dev mode:
- Verification codes are returned in the API response as `dev_code` and shown in the browser console
- Feedback submissions are logged to the console instead of emailed
- Verification is auto-approves email-verified accounts (no SMTP needed to register)

## Database

- **SQLite** (default) — stored at `data/locus.db` (auto-created)
- **Turso** — set `TURSO_URL` + `TURSO_AUTH_TOKEN` to switch to cloud-hosted SQLite

Schema (auto-created on first run):
- `users` — accounts with hashed passwords, optional email verification
- `assets` — per-user SOW definitions
- `monthly_values` — per-asset monthly balance history
- `verification_codes` — 6-digit codes with 15-min TTL for register/reset flows
- `feedback` — user-submitted comments + star ratings

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Deployment

This project is pre-configured for Railway or Heroku-style deployments:

```bash
git push origin main      # Procfile + gunicorn.conf.py handle the rest
```

Set env vars in the platform dashboard (`SECRET_KEY`, `DB_PATH`/Turso vars, SMTP vars, etc.).