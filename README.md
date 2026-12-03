# Fintech Signal Scoring Engine

**Prioritise fintech accounts with math, not gut feel.**

When you sell into payments companies, remittance players, neobanks and crypto on-ramps, you see a lot of buying signals. A new EMI licence, a US→NG corridor going live, an MLRO job post, a Series B. Most teams treat these as a checklist and add +1 for each. This engine learns what each signal is actually worth from **your own reply history**. It discounts signals as they go stale and ranks every fintech account by expected reply rate, with a plain-English reason for each score.

### Fintech signals it ships with

| Signal | Example | Half-life | Why it matters when selling to fintech |
|---|---|---:|---|
| `licence_granted` | UK EMI, US MSB, CBN PSP (NG), EU PSD2 | 60d | A new licence means a new market, new compliance load and new vendors to pick |
| `market_expansion` | Launched UK→GH corridor, went live in Kenya | 45d | New corridors mean new payout, FX, KYC and support needs |
| `hiring_compliance_ops` | Head of Compliance, MLRO, Fraud Analyst, Payments Ops Lead | 30d | They're staffing up the exact function a vendor would sell to |
| `funding_round` | Series A–C | 90d | They have budget, plus board pressure to scale |
| `tech_stack_change` | Switched KYC vendor, added a second processor | 60d | A vendor review is open, or recently was |
| `website_visit_pricing` / `_other` | /pricing, /demo vs /blog | 7d | Active evaluation vs casual browsing |

```
signals.csv ─┐                    ┌─ signal_weights.csv   what each signal is worth
history.csv ─┼─► join ─► learn ─► ┼─ ranked_accounts.csv  who to work this week, and why
accounts.csv ┘   (live at   weights└─ REPORT.md           backtest vs gut feel
                 send time)  + decay
```

Python standard library only. No API keys, and runs in under a second.

## Run it

```bash
python data/generate_demo.py                       # synthetic demo data (no real companies)
python -m sse.cli run --data data/demo --as-of 2026-12-01
python -m sse.cli run --data data/demo --method logistic          # when signals overlap
python -m sse.cli run --data data/demo --fit data/demo/icp_fit.csv --min-fit 60   # ICP gate
python -m unittest -v
```

## Run it automatically with n8n

The engine also runs as a small HTTP API (`python -m sse.server`, or the `Dockerfile`), and two n8n workflows are included:

- **`n8n/fintech-signal-scoring-demo.json`**: one click scores the demo fintechs and sends the top 5 to Telegram.
- **`n8n/fintech-signal-scoring-daily.json`**: every day at 8am it reads accounts, signals and history from Google Sheets, scores them, writes a `ranked` tab and sends a Telegram alert when there are Tier A accounts.

```
Google Sheet ─► n8n (8am) ─► POST /score (this engine) ─► n8n ─┬─► ranked tab
                                                                └─► Telegram: hot fintechs + why
```

n8n handles the schedule, the connections and the alerts. Python handles the maths, which is easier to test and review in code. Setup takes about 10 minutes and doesn't touch your existing n8n container. See [`n8n/SETUP.md`](n8n/SETUP.md).

| Endpoint | Does |
|---|---|
| `GET /health` | `{"ok": true}` |
| `GET /demo` | Scores the bundled synthetic fintech dataset |
| `POST /score` | `{accounts, signals, history, as_of?, method?, fit?, min_fit?, top?}` → `{summary, weights, ranked, tier_a, alert_text}` |

## How the scoring works

| Step | What it does | Why |
|---|---|---|
| **1. Join** | For every past send, find which signals were live on that account *on the day it was sent* | A funding round after the email can't explain the reply |
| **2. Freshness** | Each signal decays by half every *half-life* (pricing visit 7d, hiring 30d, tech change 60d, funding 90d). Repeat signals of the same type count 100%, 50%, 25%… | Last week's pricing visit is not last quarter's |
| **3. Learn weights** | `reply_rate` (default): weight = ln(smoothed reply rate with a fresh signal ÷ reply rate with none). `logistic`: L2 logistic regression on signal strength | Reply rate is easy to explain. Logistic separates the credit when signals overlap (funded companies also hire) |
| **4. Smooth** | Beta prior centred on the baseline (30 pseudo-sends). Signals seen on fewer than 50 sends are flagged | 2 replies out of 3 sends is not a 20x signal |
| **5. Score** | Σ weight × freshness → expected reply rate, a 0–100 priority percentile, tiers A/B/C/D, and the top 3 reasons | Reps need to know *why* an account is hot to write the first line |
| **6. Gate** | Optional `--fit` file drops poor-ICP accounts before ranking | A hot signal on a bad-fit account is still a bad-fit account |
| **7. Backtest** | Learn on the oldest 75% of sends, test on the newest 25%, and compare against random order and a "+1 per signal" checklist | Proves the weights generalise instead of just describing the past |

## Demo results (synthetic data)

The demo uses 600 synthetic fintechs across cross-border payments, remittance, neobanks, crypto on/off-ramps, BaaS and merchant acquiring, headquartered in Nigeria, Ghana, Kenya, South Africa, the UK, EU, US and LatAm. The data has hidden "true" signal values. The engine never sees them and has to work them out from 8,000 sends.

| Prioritisation | Reply rate in top 20% | AUC |
|---|---:|---:|
| Random order | 6.3% | 0.50 |
| Gut feel (+1 per signal, last 90d) | 9.8% | 0.566 |
| **Learned weights + decay** | **10.2%** (1.6x random) | **0.596** |

What it found:

- **Pricing visits, new corridors and new licences are the strongest signals**, ahead of funding. "Just raised" is not the best trigger for fintech.
- **Blog and careers visits are close to noise.** A checklist scores a /careers visit the same as a new EMI licence.
- **The `reply_rate` method gives too much credit to signals that overlap** (tech-stack changes 1.56x, blog visits 1.57x). Those signals tend to show up on fintechs that also have stronger ones. `logistic` corrects them to 1.28x and 1.21x, close to the hidden true values.
- Against a checklist, the learned model's main gain is in getting the whole list in the right order (AUC). At the very top the two agree more, because the hottest accounts have several signals at once.

These numbers come from synthetic data, so the size of the lift isn't a claim about any real funnel. The method is the point: run the same steps on real history to get your own numbers.

## Plugging in real data

| Input | Columns | Where it typically comes from |
|---|---|---|
| `accounts.csv` | `account_id, company[, segment, hq]` | CRM export, or the output of the [ICP Research Engine](https://github.com/BigGids-block) |
| `signals.csv` | `account_id, signal_type, occurred_at, detail` | Public licence registers (FCA register, FinCEN MSB list, CBN licensed PSPs), corridor-launch press releases, job-post scrapers (compliance/ops roles), funding feeds, BuiltWith/Wappalyzer diffs, website visitor ID tools |
| `outreach_history.csv` | `account_id, sent_at, replied` | Export from your sequencer |
| `icp_fit.csv` *(optional)* | `account_id, fit_score` | `gtm-icp-scorer` output |

New signal types work without code changes. Set their decay rate with `--half-lives half_lives.json`, e.g. `{"g2_intent": 14}`.

## Limits, stated plainly

- Reply rate is the target. Meetings and pipeline are better targets once there's enough volume (see Project 11, attribution).
- Half-lives are set by hand, not learned. A next step would be to fit them in the backtest.
- With fewer than a few thousand sends, expect wide intervals. The report flags thin signals instead of hiding them.

---
Project 1 of a 12-part GTM engineering build series, all aimed at selling into fintech.
