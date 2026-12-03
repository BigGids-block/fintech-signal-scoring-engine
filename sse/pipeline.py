"""One function that runs the whole engine on in-memory rows.
Used by the CLI (rows from CSV files) and the HTTP server (rows from n8n / Google Sheets)."""
from datetime import date

from . import core


def _clean(rows):
    """Sheets/n8n rows can carry extra keys (row_number) or numbers instead of strings."""
    return [{k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows]


def run_pipeline(accounts, signals, history, as_of=None, method="reply_rate",
                 fit_rows=None, min_fit=None, half_lives=None, test_frac=0.25):
    accounts, signals, history = _clean(accounts), _clean(signals), _clean(history)
    as_of = date.fromisoformat(str(as_of)[:10]) if as_of else date.today()
    sigs = core.load_signals(signals)

    dates = sorted(core.d(h["sent_at"]) for h in history)
    cutoff = dates[min(int(len(dates) * (1 - test_frac)), len(dates) - 1)]
    bt = core.backtest(history, sigs, cutoff, method=method, overrides=half_lives)

    rows = core.build_training_rows(history, sigs, half_lives)
    learner = core.learn_weights_reply_rate if method == "reply_rate" else core.learn_weights_logistic
    base, weights = learner(rows)

    fit = {r["account_id"]: float(r["fit_score"]) for r in _clean(fit_rows)} if fit_rows else None
    ranked = core.score_all(accounts, sigs, weights, base, as_of, fit, min_fit, half_lives)

    wrows = [{
        "signal_type": w.signal_type, "sends_with_signal": w.sends, "replies": w.replies,
        "raw_reply_rate": round(w.raw_rate, 4), "smoothed_reply_rate": round(w.smoothed_rate, 4),
        "lift_vs_baseline": round(w.lift, 3), "weight_ln_lift": round(w.weight, 4),
        "half_life_days": core.half_life(w.signal_type, half_lives), "low_sample": w.low_sample,
    } for w in sorted(weights.values(), key=lambda w: -w.weight)]

    summary = {
        "as_of": as_of.isoformat(), "method": method, "sends": len(history), "baseline_reply_rate": round(base, 4),
        "accounts_scored": len(ranked),
        "tiers": {t: sum(1 for r in ranked if r["tier"] == t) for t in "ABCD"},
        "backtest": {
            "train_sends": bt["train_sends"], "test_sends": bt["test_sends"], "top_frac": bt["top_frac"],
            "random_top_reply_rate": round(bt["random_top_reply_rate"], 4),
            "gut_feel_top_reply_rate": round(bt["equal_weights"]["top_reply_rate"], 4),
            "gut_feel_auc": round(bt["equal_weights"]["auc"], 4),
            "learned_top_reply_rate": round(bt["learned"]["top_reply_rate"], 4),
            "learned_auc": round(bt["learned"]["auc"], 4),
        },
    }
    return {"summary": summary, "weights": wrows, "ranked": ranked, "_bt": bt, "_base": base}
