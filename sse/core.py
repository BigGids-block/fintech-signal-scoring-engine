"""Signal Scoring Engine — core math.

Pipeline:
  1. Join each historical send to the signals that were live on that account when it went out.
  2. Learn a weight per signal type from historical reply rates (Bayesian-smoothed lift over baseline),
     or from a logistic regression when signals overlap a lot.
  3. Score every account today: weight x freshness decay, with diminishing returns for repeat signals.
  4. Turn the summed log-lift into an expected reply rate and a 0-100 priority score.

Standard library only, so it runs anywhere Python 3.9+ runs.
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

# How fast each signal goes stale (days until it's worth half as much).
DEFAULT_HALF_LIFE = {  # tuned for selling into fintech / payments
    "funding_round": 90,
    "licence_granted": 60,
    "market_expansion": 45,
    "hiring_compliance_ops": 30,
    "hiring_post": 30,
    "tech_stack_change": 60,
    "website_visit_pricing": 7,
    "website_visit_other": 7,
}
FALLBACK_HALF_LIFE = 30
ACTIVE_WINDOW_MULT = 3  # a signal counts as "live" for 3 half-lives (worth ~12.5% after that)


# ---------------------------------------------------------------- io
def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def d(s: str) -> date:
    return date.fromisoformat(s.strip()[:10])


# ---------------------------------------------------------------- signals
@dataclass
class Signal:
    account_id: str
    type: str
    occurred_at: date
    detail: str = ""


def load_signals(rows) -> dict[str, list[Signal]]:
    by_acct = defaultdict(list)
    for r in rows:
        by_acct[r["account_id"]].append(
            Signal(r["account_id"], r["signal_type"].strip(), d(r["occurred_at"]), r.get("detail", ""))
        )
    return by_acct


def half_life(t, overrides=None):
    return (overrides or {}).get(t, DEFAULT_HALF_LIFE.get(t, FALLBACK_HALF_LIFE))


def live_signals(sigs, as_of: date, overrides=None):
    """Signals that had happened by `as_of` and are still inside their active window."""
    out = []
    for s in sigs:
        age = (as_of - s.occurred_at).days
        if 0 <= age <= ACTIVE_WINDOW_MULT * half_life(s.type, overrides):
            out.append((s, age))
    return out


def decay(age_days, hl):
    return 0.5 ** (age_days / hl)


# ---------------------------------------------------------------- weight learning
@dataclass
class Weight:
    signal_type: str
    sends: int
    replies: int
    raw_rate: float
    smoothed_rate: float
    lift: float
    weight: float  # ln(lift) — additive in log space
    ci_low: float
    ci_high: float
    low_sample: bool


REPEAT_DAMPING = 0.5  # 2nd signal of same type counts 50%, 3rd 25%...


def features(sigs, as_of, overrides=None):
    """Per signal type: freshness-weighted strength. One brand-new signal = 1.0, it halves every
    half-life, and repeats of the same type add with damping. Training and scoring both use this,
    so the weights mean the same thing in both places."""
    per_type = defaultdict(list)
    for s, age in live_signals(sigs, as_of, overrides):
        per_type[s.type].append((decay(age, half_life(s.type, overrides)), s, age))
    feats, items = {}, []
    for t, lst in per_type.items():
        lst.sort(key=lambda x: -x[0])
        total = 0.0
        for i, (v, s, age) in enumerate(lst):
            v *= REPEAT_DAMPING ** i
            total += v
            items.append((t, v, s, age))
        feats[t] = total
    return feats, items


def _replied(h):
    return 1 if str(h["replied"]).strip().lower() in ("1", "true", "yes") else 0


def build_training_rows(history, signals_by_acct, overrides=None):
    """One row per send: ({signal_type: strength at send time}, replied 0/1)."""
    return [(features(signals_by_acct.get(h["account_id"], []), d(h["sent_at"]), overrides)[0], _replied(h))
            for h in history]


FRESH = 0.5  # "had the signal" for reply-rate maths = within one half-life of it


def learn_weights_reply_rate(train_rows, prior_strength=30, min_sends=50):
    """Weight = ln(smoothed reply rate when the signal was fresh / baseline reply rate without any fresh signal).

    Smoothing: Beta prior centred on the baseline with `prior_strength` pseudo-sends,
    so a signal seen on 12 sends can't claim a 5x lift off two lucky replies.
    """
    quiet = [y for f, y in train_rows if not any(v >= FRESH for v in f.values())]
    base = (sum(quiet) / len(quiet)) if quiet else sum(y for _, y in train_rows) / len(train_rows)
    types = sorted({t for f, _ in train_rows for t in f})
    out = {}
    for t in types:
        ys = [y for f, y in train_rows if f.get(t, 0) >= FRESH]
        n, r = len(ys), sum(ys)
        a = r + prior_strength * base
        b = (n - r) + prior_strength * (1 - base)
        sm = a / (a + b)
        sd = math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))
        lift = sm / base
        out[t] = Weight(t, n, r, r / n if n else 0.0, sm, lift, math.log(lift),
                        max(sm - 1.96 * sd, 0.0), sm + 1.96 * sd, n < min_sends)
    return base, out


def _solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c and M[c][c]:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def learn_weights_logistic(train_rows, l2=1.0, iters=25):
    """Logistic regression on freshness-weighted signal strength (Newton/IRLS, L2-regularised).
    Use this when signals overlap (funded companies also hire): marginal reply rates
    double-count the overlap, a joint model splits the credit."""
    types = sorted({t for f, _ in train_rows for t in f})
    X = [[1.0] + [f.get(t, 0.0) for t in types] for f, _ in train_rows]
    y = [yy for _, yy in train_rows]
    k = len(types) + 1
    w = [0.0] * k
    w[0] = math.log(sum(y) / (len(y) - sum(y)))
    for _ in range(iters):
        g = [0.0] * k
        H = [[0.0] * k for _ in range(k)]
        for xi, yi in zip(X, y):
            z = sum(a * b for a, b in zip(w, xi))
            p = 1 / (1 + math.exp(-z))
            e, v = p - yi, p * (1 - p)
            for a in range(k):
                if xi[a]:
                    g[a] += e * xi[a]
                    for c in range(k):
                        if xi[c]:
                            H[a][c] += v * xi[a] * xi[c]
        for a in range(1, k):
            g[a] += l2 * w[a]
            H[a][a] += l2
        step = _solve(H, g)
        w = [a - b for a, b in zip(w, step)]
        if max(abs(s) for s in step) < 1e-6:
            break
    base = 1 / (1 + math.exp(-w[0]))
    out = {}
    for i, t in enumerate(types, start=1):
        ys = [yy for f, yy in train_rows if f.get(t, 0) >= FRESH]
        coef = w[i]
        out[t] = Weight(t, len(ys), sum(ys), sum(ys) / len(ys) if ys else 0, base * math.exp(coef),
                        math.exp(coef), coef, float("nan"), float("nan"), len(ys) < 50)
    return base, out


# ---------------------------------------------------------------- scoring
def score_account(sigs, weights, as_of, overrides=None):
    """Return (log_lift, contributions) for one account as of a date."""
    _, items = features(sigs, as_of, overrides)
    contribs = [(weights[t].weight * v, s, age) for t, v, s, age in items if t in weights]
    contribs.sort(key=lambda x: -x[0])
    return sum(c for c, _, _ in contribs), contribs


def expected_reply(base, log_lift):
    """Combine on the log-odds scale so stacked signals can't push a rate past 100%."""
    z = math.log(base / (1 - base)) + log_lift
    return 1 / (1 + math.exp(-z))


def explain(contribs, top=3):
    parts = []
    for c, s, age in contribs[:top]:
        tag = f"{s.type} ({age}d ago"
        tag += f": {s.detail})" if s.detail else ")"
        parts.append(f"{tag} {c:+.2f}")
    return "; ".join(parts) if parts else "no live signals"


def score_all(accounts, signals_by_acct, weights, base, as_of, fit=None, min_fit=None, overrides=None):
    rows = []
    for a in accounts:
        aid = a["account_id"]
        fit_score = None
        if fit is not None:
            fit_score = fit.get(aid)
            if min_fit is not None and (fit_score is None or fit_score < min_fit):
                continue  # fails ICP gate: don't spend outreach on poor-fit accounts however hot
        ll, contribs = score_account(signals_by_acct.get(aid, []), weights, as_of, overrides)
        rows.append({
            "account_id": aid,
            "company": a.get("company", ""),
            "segment": a.get("segment", ""),
            "hq": a.get("hq", ""),
            "icp_fit": "" if fit_score is None else fit_score,
            "live_signals": len(contribs),
            "log_lift": round(ll, 4),
            "expected_reply_rate": round(expected_reply(base, ll), 4),
            "why": explain(contribs),
        })
    rows.sort(key=lambda r: -r["log_lift"])
    n = len(rows)
    for i, r in enumerate(rows):
        r["rank"] = i + 1
        r["priority_score"] = round(100 * (n - i - 1) / max(n - 1, 1))  # percentile, 100 = hottest
        r["tier"] = "A" if r["priority_score"] >= 90 else "B" if r["priority_score"] >= 70 else "C" if r["priority_score"] >= 40 else "D"
    return rows


# ---------------------------------------------------------------- backtest
def auc(scores, labels):
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return float("nan")
    # rank-based AUC (Mann-Whitney), ties count half
    allv = sorted([(s, 1) for s in pos] + [(s, 0) for s in neg])
    i = 0
    rank_sum = 0.0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        avg = (i + j + 1) / 2
        rank_sum += avg * sum(1 for k in range(i, j) if allv[k][1])
        i = j
    return (rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def backtest(history, signals_by_acct, cutoff: date, method="reply_rate", top_frac=0.2, overrides=None):
    train = [h for h in history if d(h["sent_at"]) < cutoff]
    test = [h for h in history if d(h["sent_at"]) >= cutoff]
    tr_rows = build_training_rows(train, signals_by_acct, overrides)
    learner = learn_weights_reply_rate if method == "reply_rate" else learn_weights_logistic
    base, weights = learner(tr_rows)
    def learned_score(h):
        return score_account(signals_by_acct.get(h["account_id"], []), weights, d(h["sent_at"]), overrides)[0]

    def gut_feel_score(h):
        # what most teams do: +1 for every signal in the last 90 days, no weighting, no decay
        sent = d(h["sent_at"])
        return sum(1 for s in signals_by_acct.get(h["account_id"], []) if 0 <= (sent - s.occurred_at).days <= 90)

    def eval_with(fn):
        scored = sorted(((fn(h), _replied(h)) for h in test), key=lambda x: -x[0])
        k = max(1, int(len(scored) * top_frac))
        return {"auc": auc([s for s, _ in scored], [y for _, y in scored]),
                "top_reply_rate": sum(y for _, y in scored[:k]) / k}

    overall = sum(_replied(h) for h in test) / len(test)
    return {
        "train_sends": len(train), "test_sends": len(test), "test_baseline_reply_rate": overall,
        "learned": eval_with(learned_score), "equal_weights": eval_with(gut_feel_score),
        "random_top_reply_rate": overall, "top_frac": top_frac, "weights": weights, "base": base,
    }
