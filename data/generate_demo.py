"""Generate a SYNTHETIC fintech demo dataset (payments, remittance, neobanks, on-ramps) so the engine can be run end to end with no API keys.

Nothing here is real company data. The "true" lifts below are hidden from the engine;
the point of the demo is to show the engine recovers them from reply history alone.

Usage: python data/generate_demo.py [out_dir]
"""
import csv
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

random.seed(7)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "demo")
OUT.mkdir(parents=True, exist_ok=True)

START, END = date(2025, 10, 1), date(2026, 12, 1)
N_ACCOUNTS, N_SENDS = 600, 8000
BASE_LOGIT = -3.3  # ~3.6% reply rate with no signal

# Fintech signal set. Hidden ground truth: (log-odds bump when fresh, real half-life in days)
TRUE = {
    "funding_round":         (1.00, 90),
    "licence_granted":       (1.30, 60),   # new EMI / MSB / PSP licence = new market, new ops load
    "market_expansion":      (0.90, 45),   # launched a new country or payment corridor
    "hiring_compliance_ops": (0.80, 30),   # compliance, fraud, payments-ops, support roles
    "tech_stack_change":     (0.20, 60),   # changed processor / KYC / BaaS vendor
    "website_visit_pricing": (1.70, 7),
    "website_visit_other":   (0.00, 7),
}
RATES = {  # expected events per account over the whole window
    "funding_round": 0.35, "licence_granted": 0.25, "market_expansion": 0.5, "hiring_compliance_ops": 1.6,
    "tech_stack_change": 0.6, "website_visit_pricing": 0.9, "website_visit_other": 2.5,
}
DETAILS = {
    "funding_round": ["Seed $3M", "Series A $15M", "Series B $45M", "Series C $110M"],
    "licence_granted": ["UK EMI licence", "US MSB registration", "CBN PSP licence (NG)", "EU PSD2 licence", "Kenya PSP licence"],
    "market_expansion": ["launched US→NG corridor", "launched UK→GH corridor", "went live in Kenya", "launched in Mexico", "launched EU payouts"],
    "hiring_compliance_ops": ["Head of Compliance", "3x Fraud Analyst", "Payments Ops Lead", "MLRO", "Support Lead (payments)"],
    "tech_stack_change": ["switched KYC vendor", "added a second processor", "moved BaaS provider", "added card issuing", "new fraud engine"],
    "website_visit_pricing": ["/pricing", "/pricing (3 pages)", "/demo"],
    "website_visit_other": ["/blog", "/careers", "/docs"],
}
SEGMENTS = ["Cross-border payments", "Remittance", "Neobank", "Crypto on/off-ramp", "BaaS / infra", "Merchant acquiring"]
REGIONS = ["Nigeria", "UK", "US", "Kenya", "EU", "Ghana", "LatAm", "South Africa"]
A = ["Nova", "Kite", "Ledger", "Orbit", "Pay", "Flux", "Mint", "Vault", "Arc", "Lumen", "Bridge", "Swift", "Coral", "Peak"]
B = ["pay", "stack", "rail", "labs", "flow", "hub", "base", "wire", "grid", "ly", "fi", "io"]

def rdate(a, b):
    return a + timedelta(days=random.randint(0, (b - a).days))

accounts, signals = [], []
names = set()
for i in range(1, N_ACCOUNTS + 1):
    while True:
        n = random.choice(A) + random.choice(B)
        n = n if n not in names else n + str(random.randint(2, 9))
        if n not in names:
            names.add(n); break
    aid = f"ACC{i:04d}"
    accounts.append({"account_id": aid, "company": n, "domain": n.lower() + ".example",
                     "segment": random.choice(SEGMENTS), "hq": random.choice(REGIONS)})
    funded = random.random() < RATES["funding_round"]
    for t, rate in RATES.items():
        lam = rate * (1.8 if t in ("hiring_compliance_ops", "market_expansion") and funded else 1.0)  # funded fintechs hire and expand (signals overlap)
        k = 0
        if t == "funding_round":
            k = 1 if funded else 0
        else:
            # Poisson draw
            L, p = math.exp(-lam), 1.0
            while True:
                p *= random.random()
                if p < L: break
                k += 1
        for _ in range(k):
            signals.append({"account_id": aid, "signal_type": t, "occurred_at": rdate(START, END).isoformat(),
                            "detail": random.choice(DETAILS[t])})

by_acct = {}
for s in signals:
    by_acct.setdefault(s["account_id"], []).append(s)

history = []
for j in range(N_SENDS):
    a = random.choice(accounts)
    sent = rdate(date(2026, 1, 1), date(2026, 11, 25))
    z = BASE_LOGIT
    for s in by_acct.get(a["account_id"], []):
        age = (sent - date.fromisoformat(s["occurred_at"])).days
        if age >= 0:
            bump, hl = TRUE[s["signal_type"]]
            z += bump * 0.5 ** (age / hl)
    replied = random.random() < 1 / (1 + math.exp(-z))
    history.append({"send_id": f"S{j:05d}", "account_id": a["account_id"], "sent_at": sent.isoformat(),
                    "channel": "email", "replied": int(replied)})

def dump(name, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

dump("accounts.csv", accounts)
dump("signals.csv", sorted(signals, key=lambda s: s["occurred_at"]))
dump("outreach_history.csv", sorted(history, key=lambda h: h["sent_at"]))
# Optional ICP fit file (what gtm-icp-scorer / the ICP Research Engine would hand over)
dump("icp_fit.csv", [{"account_id": a["account_id"], "fit_score": random.randint(20, 100)} for a in accounts])
print(f"wrote {len(accounts)} accounts, {len(signals)} signals, {len(history)} sends -> {OUT}")
