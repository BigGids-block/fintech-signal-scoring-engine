# Fintech Signal Scoring Engine — run report

As of **2026-12-01** · method `reply_rate` · 8,000 historical sends · baseline reply rate **4.5%**

## 1. What each signal is worth (learned from reply history)

| Signal | Sends | Replies | Reply rate (smoothed) | Lift | Weight | Half-life |
|---|---:|---:|---:|---:|---:|---:|
| website_visit_pricing | 153 | 21 | 12.2% | 2.69x | +0.99 | 7d |
| market_expansion | 468 | 56 | 11.5% | 2.53x | +0.93 | 45d |
| licence_granted | 341 | 39 | 10.9% | 2.39x | +0.87 | 60d |
| funding_round | 582 | 65 | 10.8% | 2.38x | +0.87 | 90d |
| hiring_compliance_ops | 1,170 | 108 | 9.1% | 2.00x | +0.70 | 30d |
| website_visit_other | 382 | 28 | 7.1% | 1.57x | +0.45 | 7d |
| tech_stack_change | 650 | 47 | 7.1% | 1.56x | +0.45 | 60d |

## 2. Does the math beat gut feel? (out-of-sample backtest)

Weights learned on 5,997 older sends, tested on the 2,003 most recent.

| Prioritisation | Reply rate in top 20% | AUC |
|---|---:|---:|
| No prioritisation (random) | 6.3% | 0.50 |
| Gut feel (+1 per signal in last 90d) | 9.8% | 0.566 |
| **Learned weights + decay** | **10.2%** | **0.593** |

Working the top 20% by learned score gets **1.6x** the replies of random order and **1.05x** a +1-per-signal checklist.

## 3. Who to work this week

| # | Company | Segment | HQ | Tier | Score | Exp. reply | Why |
|---:|---|---|---|:-:|---:|---:|---|
| 1 | Vaultrail | Remittance | Ghana | A | 100 | 34.8% | funding_round (7d ago: Series B $45M) +0.82; hiring_compliance_ops (4d ago: 3x Fraud Analyst) +0.63; market_expansion (30d ago: went live in Kenya) +0.59 |
| 2 | Peakly9 | Cross-border payments | US | A | 100 | 21.4% | hiring_compliance_ops (0d ago: Payments Ops Lead) +0.70; funding_round (58d ago: Seed $3M) +0.56; website_visit_pricing (7d ago: /pricing) +0.49 |
| 3 | Swifthub6 | Neobank | Nigeria | A | 100 | 20.3% | market_expansion (4d ago: launched UK→GH corridor) +0.87; hiring_compliance_ops (9d ago: MLRO) +0.56; hiring_compliance_ops (16d ago: Payments Ops Lead) +0.24 |
| 4 | Paylabs7 | Remittance | EU | A | 99 | 19.7% | market_expansion (0d ago: went live in Kenya) +0.93; funding_round (27d ago: Series A $15M) +0.71 |
| 5 | Fluxfi4 | Crypto on/off-ramp | South Africa | A | 99 | 19.3% | funding_round (32d ago: Series B $45M) +0.68; hiring_compliance_ops (4d ago: 3x Fraud Analyst) +0.63; hiring_compliance_ops (6d ago: 3x Fraud Analyst) +0.30 |
| 6 | Payrail3 | Cross-border payments | LatAm | A | 99 | 18.1% | funding_round (14d ago: Series C $110M) +0.78; market_expansion (39d ago: launched US→NG corridor) +0.51; tech_stack_change (80d ago: new fraud engine) +0.18 |
| 7 | Mintlabs6 | Merchant acquiring | US | A | 99 | 17.8% | hiring_compliance_ops (16d ago: Head of Compliance) +0.48; funding_round (83d ago: Series A $15M) +0.46; market_expansion (62d ago: launched US→NG corridor) +0.36 |
| 8 | Arcwire8 | BaaS / infra | LatAm | A | 99 | 17.7% | funding_round (8d ago: Seed $3M) +0.82; tech_stack_change (17d ago: added a second processor) +0.37; hiring_compliance_ops (33d ago: Head of Compliance) +0.32 |
| 9 | Ledgerly4 | BaaS / infra | LatAm | A | 99 | 17.7% | hiring_compliance_ops (22d ago: 3x Fraud Analyst) +0.42; tech_stack_change (7d ago: new fraud engine) +0.41; website_visit_other (6d ago: /careers) +0.25 |
| 10 | Arcly3 | Remittance | UK | A | 98 | 17.4% | licence_granted (65d ago: US MSB registration) +0.41; hiring_compliance_ops (23d ago: 3x Fraud Analyst) +0.41; funding_round (159d ago: Series C $110M) +0.26 |
| 11 | Orbitgrid4 | Neobank | Kenya | A | 98 | 17.1% | market_expansion (3d ago: launched US→NG corridor) +0.89; hiring_compliance_ops (8d ago: MLRO) +0.58 |
| 12 | Lumengrid7 | BaaS / infra | Ghana | A | 98 | 17.0% | market_expansion (6d ago: went live in Kenya) +0.85; funding_round (86d ago: Series B $45M) +0.45; market_expansion (67d ago: launched US→NG corridor) +0.17 |
| 13 | Peaklabs6 | Cross-border payments | LatAm | A | 98 | 16.9% | licence_granted (11d ago: UK EMI licence) +0.77; market_expansion (20d ago: launched UK→GH corridor) +0.68 |
| 14 | Orbithub | Remittance | US | A | 98 | 16.7% | funding_round (8d ago: Seed $3M) +0.82; hiring_compliance_ops (9d ago: Payments Ops Lead) +0.56; hiring_compliance_ops (82d ago: 3x Fraud Analyst) +0.05 |
| 15 | Payfi | Remittance | UK | A | 98 | 15.8% | website_visit_pricing (4d ago: /demo) +0.67; market_expansion (60d ago: launched EU payouts) +0.37; website_visit_other (3d ago: /docs) +0.33 |

Tiers: A 63 · B 120 · C 180 · D 237 (600 accounts scored)
