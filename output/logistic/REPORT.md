# Fintech Signal Scoring Engine — run report

As of **2026-12-01** · method `logistic` · 8,000 historical sends · baseline reply rate **3.7%**

## 1. What each signal is worth (learned from reply history)

| Signal | Sends | Replies | Reply rate (smoothed) | Lift | Weight | Half-life |
|---|---:|---:|---:|---:|---:|---:|
| website_visit_pricing | 153 | 21 | 13.9% | 3.72x | +1.31 | 7d |
| market_expansion | 468 | 56 | 12.3% | 3.29x | +1.19 | 45d |
| licence_granted | 341 | 39 | 10.4% | 2.79x | +1.03 | 60d |
| funding_round | 582 | 65 | 8.4% | 2.25x | +0.81 | 90d |
| hiring_compliance_ops | 1,170 | 108 | 8.3% | 2.23x | +0.80 | 30d |
| tech_stack_change | 650 | 47 | 4.8% | 1.28x | +0.25 | 60d |
| website_visit_other | 382 | 28 | 4.5% | 1.21x | +0.19 | 7d |

## 2. Does the math beat gut feel? (out-of-sample backtest)

Weights learned on 5,997 older sends, tested on the 2,003 most recent.

| Prioritisation | Reply rate in top 20% | AUC |
|---|---:|---:|
| No prioritisation (random) | 6.3% | 0.50 |
| Gut feel (+1 per signal in last 90d) | 9.8% | 0.566 |
| **Learned weights + decay** | **10.2%** | **0.596** |

Working the top 20% by learned score gets **1.6x** the replies of random order and **1.05x** a +1-per-signal checklist.

## 3. Who to work this week

| # | Company | Segment | HQ | Tier | Score | Exp. reply | Why |
|---:|---|---|---|:-:|---:|---:|---|
| 1 | Vaultrail | Remittance | Ghana | A | 100 | 31.8% | funding_round (7d ago: Series B $45M) +0.77; market_expansion (30d ago: went live in Kenya) +0.75; hiring_compliance_ops (4d ago: 3x Fraud Analyst) +0.73 |
| 2 | Swifthub6 | Neobank | Nigeria | A | 100 | 23.1% | market_expansion (4d ago: launched UK→GH corridor) +1.12; hiring_compliance_ops (9d ago: MLRO) +0.65; hiring_compliance_ops (16d ago: Payments Ops Lead) +0.28 |
| 3 | Peakly9 | Cross-border payments | US | A | 100 | 21.9% | hiring_compliance_ops (0d ago: Payments Ops Lead) +0.80; website_visit_pricing (7d ago: /pricing) +0.66; funding_round (58d ago: Seed $3M) +0.52 |
| 4 | Paylabs7 | Remittance | EU | A | 99 | 19.8% | market_expansion (0d ago: went live in Kenya) +1.19; funding_round (27d ago: Series A $15M) +0.66 |
| 5 | Orbitgrid4 | Neobank | Kenya | A | 99 | 19.1% | market_expansion (3d ago: launched US→NG corridor) +1.14; hiring_compliance_ops (8d ago: MLRO) +0.67 |
| 6 | Peaklabs6 | Cross-border payments | LatAm | A | 99 | 18.7% | licence_granted (11d ago: UK EMI licence) +0.91; market_expansion (20d ago: launched UK→GH corridor) +0.88 |
| 7 | Lumengrid7 | BaaS / infra | Ghana | A | 99 | 17.8% | market_expansion (6d ago: went live in Kenya) +1.09; funding_round (86d ago: Series B $45M) +0.42; market_expansion (67d ago: launched US→NG corridor) +0.21 |
| 8 | Fluxfi4 | Crypto on/off-ramp | South Africa | A | 99 | 17.7% | hiring_compliance_ops (4d ago: 3x Fraud Analyst) +0.73; funding_round (32d ago: Series B $45M) +0.64; hiring_compliance_ops (6d ago: 3x Fraud Analyst) +0.35 |
| 9 | Mintlabs6 | Merchant acquiring | US | A | 99 | 17.7% | hiring_compliance_ops (16d ago: Head of Compliance) +0.55; market_expansion (62d ago: launched US→NG corridor) +0.46; funding_round (83d ago: Series A $15M) +0.43 |
| 10 | Orbitrail | Neobank | Kenya | A | 98 | 16.6% | hiring_compliance_ops (0d ago: 3x Fraud Analyst) +0.80; market_expansion (34d ago: launched UK→GH corridor) +0.71; hiring_compliance_ops (65d ago: MLRO) +0.09 |
| 11 | Bridgebase4 | Cross-border payments | US | A | 98 | 16.4% | market_expansion (8d ago: launched EU payouts) +1.05; hiring_compliance_ops (15d ago: 3x Fraud Analyst) +0.57 |
| 12 | Orbitrail9 | Merchant acquiring | LatAm | A | 98 | 16.3% | market_expansion (21d ago: launched EU payouts) +0.86; hiring_compliance_ops (3d ago: Payments Ops Lead) +0.75 |
| 13 | Ledgerlabs3 | Remittance | Kenya | A | 98 | 16.0% | market_expansion (7d ago: launched EU payouts) +1.07; hiring_compliance_ops (44d ago: MLRO) +0.29; market_expansion (69d ago: launched US→NG corridor) +0.21 |
| 14 | Bridgestack4 | Cross-border payments | Ghana | A | 98 | 15.8% | market_expansion (29d ago: launched in Mexico) +0.76; hiring_compliance_ops (7d ago: 3x Fraud Analyst) +0.68; funding_round (232d ago: Series A $15M) +0.14 |
| 15 | Novapay8 | Cross-border payments | South Africa | A | 98 | 15.2% | website_visit_pricing (2d ago: /demo) +1.08; funding_round (203d ago: Series A $15M) +0.17; licence_granted (156d ago: US MSB registration) +0.17 |

Tiers: A 63 · B 120 · C 180 · D 237 (600 accounts scored)
