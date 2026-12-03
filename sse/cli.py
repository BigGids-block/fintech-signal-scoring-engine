"""Command line for the Signal Scoring Engine.

  python -m sse.cli run --data data/demo --as-of 2026-12-01 --out output
  python -m sse.cli run --data data/demo --fit data/demo/icp_fit.csv --min-fit 60

Inputs (CSV) in --data:
  accounts.csv          account_id, company[, domain]
  signals.csv           account_id, signal_type, occurred_at (YYYY-MM-DD)[, detail]
  outreach_history.csv  account_id, sent_at, replied (0/1)
"""
import argparse
import json
from datetime import date
from pathlib import Path

from . import core, pipeline


def fmt_pct(x):
    return f"{100 * x:.1f}%"


def run(args):
    data = Path(args.data)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    overrides = json.loads(Path(args.half_lives).read_text()) if args.half_lives else None
    res = pipeline.run_pipeline(
        core.read_csv(data / "accounts.csv"), core.read_csv(data / "signals.csv"),
        core.read_csv(data / "outreach_history.csv"), as_of, args.method,
        core.read_csv(args.fit) if args.fit else None, args.min_fit, overrides, args.test_frac)
    wrows, ranked, bt, base = res["weights"], res["ranked"], res["_bt"], res["_base"]
    core.write_csv(out / "signal_weights.csv", wrows, list(wrows[0].keys()))
    core.write_csv(out / "ranked_accounts.csv", ranked,
                   ["rank", "account_id", "company", "segment", "hq", "tier", "priority_score", "expected_reply_rate",
                    "log_lift", "live_signals", "icp_fit", "why"])
    report = build_report(base, wrows, ranked, bt, as_of, args, res["summary"]["sends"])
    (out / "REPORT.md").write_text(report, encoding="utf-8")
    print(report)


def build_report(base, wrows, ranked, bt, as_of, args, n_hist):
    L, E = bt["learned"], bt["equal_weights"]
    tf = int(bt["top_frac"] * 100)
    lines = [
        "# Fintech Signal Scoring Engine — run report", "",
        f"As of **{as_of}** · method `{args.method}` · {n_hist:,} historical sends · baseline reply rate **{fmt_pct(base)}**", "",
        "## 1. What each signal is worth (learned from reply history)", "",
        "| Signal | Sends | Replies | Reply rate (smoothed) | Lift | Weight | Half-life |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for w in wrows:
        flag = " ⚠️ low n" if w["low_sample"] else ""
        lines.append(f"| {w['signal_type']}{flag} | {w['sends_with_signal']:,} | {w['replies']:,} | "
                     f"{fmt_pct(w['smoothed_reply_rate'])} | {w['lift_vs_baseline']:.2f}x | {w['weight_ln_lift']:+.2f} | {w['half_life_days']}d |")
    lines += [
        "", "## 2. Does the math beat gut feel? (out-of-sample backtest)", "",
        f"Weights learned on {bt['train_sends']:,} older sends, tested on the {bt['test_sends']:,} most recent.", "",
        f"| Prioritisation | Reply rate in top {tf}% | AUC |", "|---|---:|---:|",
        f"| No prioritisation (random) | {fmt_pct(bt['random_top_reply_rate'])} | 0.50 |",
        f"| Gut feel (+1 per signal in last 90d) | {fmt_pct(E['top_reply_rate'])} | {E['auc']:.3f} |",
        f"| **Learned weights + decay** | **{fmt_pct(L['top_reply_rate'])}** | **{L['auc']:.3f}** |", "",
        f"Working the top {tf}% by learned score gets **{L['top_reply_rate'] / bt['random_top_reply_rate']:.1f}x** the replies of random order "
        f"and **{L['top_reply_rate'] / max(E['top_reply_rate'], 1e-9):.2f}x** a +1-per-signal checklist.", "",
        "## 3. Who to work this week", "",
        "| # | Company | Segment | HQ | Tier | Score | Exp. reply | Why |", "|---:|---|---|---|:-:|---:|---:|---|",
    ]
    for r in ranked[: args.top]:
        lines.append(f"| {r['rank']} | {r['company']} | {r['segment']} | {r['hq']} | {r['tier']} | {r['priority_score']} | {fmt_pct(r['expected_reply_rate'])} | {r['why']} |")
    tiers = {t: sum(1 for r in ranked if r["tier"] == t) for t in "ABCD"}
    lines += ["", f"Tiers: A {tiers['A']} · B {tiers['B']} · C {tiers['C']} · D {tiers['D']} "
              f"({len(ranked)} accounts scored" + (f", ICP gate fit ≥ {args.min_fit}" if args.min_fit else "") + ")"]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(prog="sse")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="backtest, learn weights, score accounts, write report")
    r.add_argument("--data", default="data/demo")
    r.add_argument("--out", default="output")
    r.add_argument("--as-of", default=None, help="score date YYYY-MM-DD (default today)")
    r.add_argument("--method", choices=["reply_rate", "logistic"], default="reply_rate")
    r.add_argument("--fit", default=None, help="CSV with account_id, fit_score (ICP gate)")
    r.add_argument("--min-fit", type=float, default=None)
    r.add_argument("--half-lives", default=None, help="JSON file overriding half-life per signal type")
    r.add_argument("--test-frac", type=float, default=0.25)
    r.add_argument("--top", type=int, default=15)
    a = p.parse_args()
    if a.cmd == "run":
        run(a)


if __name__ == "__main__":
    main()
