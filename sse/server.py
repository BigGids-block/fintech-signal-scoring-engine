"""Tiny HTTP API so n8n (or anything) can call the engine. Standard library only.

  python -m sse.server            # listens on 0.0.0.0:8088

  GET  /health                    -> {"ok": true}
  GET  /demo                      -> scores the bundled synthetic fintech dataset
  POST /score                     -> scores what you send:
       {"accounts": [...], "signals": [...], "history": [...],
        "as_of": "2026-12-01", "method": "reply_rate" | "logistic",
        "fit": [...], "min_fit": 60, "top": 25}

Each list is an array of row objects with the same columns as the CSVs
(exactly what n8n's Google Sheets node returns). The response is JSON:
{summary, weights, ranked (top N), tier_a (Tier A accounts), alert_text (ready for Telegram/Slack)}.

Set SSE_TOKEN to require header `Authorization: Bearer <token>` on /score and /demo.
"""
import html
import json
import os
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import core, pipeline

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo"
TOKEN = os.environ.get("SSE_TOKEN", "")
MAX_BODY = 20 * 1024 * 1024


def alert_text(res, n=5):
    s, b = res["summary"], res["summary"]["backtest"]
    lines = [f"🎯 Fintech signal scores — {s['as_of']}",
             f"{s['accounts_scored']} accounts · Tier A: {s['tiers']['A']}",
             f"Backtest: top 20% reply {100 * b['learned_top_reply_rate']:.1f}% vs random {100 * b['random_top_reply_rate']:.1f}%",
             "", "Work these first:"]
    for r in res["ranked"][:n]:
        seg = f" · {r['segment']}" if r.get("segment") else ""
        hq = f" · {r['hq']}" if r.get("hq") else ""
        lines.append(f"{r['rank']}. {r['company']}{seg}{hq} — exp. reply {100 * r['expected_reply_rate']:.0f}%")
        lines.append(f"   ↳ {r['why']}")
    return html.escape("\n".join(lines), quote=False)  # safe for Telegram parse_mode=HTML


def respond(res, top):
    return {
        "summary": res["summary"],
        "weights": res["weights"],
        "ranked": res["ranked"][:top],
        "tier_a": [r for r in res["ranked"] if r["tier"] == "A"],
        "alert_text": alert_text(res),
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        return not TOKEN or self.headers.get("Authorization", "") == f"Bearer {TOKEN}"

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True})
        if self.path.startswith("/demo"):
            if not self._authed():
                return self._send(401, {"error": "unauthorized"})
            res = pipeline.run_pipeline(core.read_csv(DEMO / "accounts.csv"), core.read_csv(DEMO / "signals.csv"),
                                        core.read_csv(DEMO / "outreach_history.csv"), date(2026, 12, 1))
            return self._send(200, respond(res, 25))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/score":
            return self._send(404, {"error": "not found"})
        if not self._authed():
            return self._send(401, {"error": "unauthorized"})
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_BODY:
            return self._send(413, {"error": "payload too large"})
        try:
            p = json.loads(self.rfile.read(n) or b"{}")
            for k in ("accounts", "signals", "history"):
                if not p.get(k):
                    return self._send(400, {"error": f"'{k}' is required and must be a non-empty list"})
            res = pipeline.run_pipeline(p["accounts"], p["signals"], p["history"], p.get("as_of"),
                                        p.get("method", "reply_rate"), p.get("fit"), p.get("min_fit"),
                                        p.get("half_lives"))
            self._send(200, respond(res, int(p.get("top", 25))))
        except (KeyError, ValueError) as e:
            self._send(400, {"error": f"bad input: {e}"})

    def log_message(self, fmt, *args):
        print("[sse]", self.address_string(), fmt % args)


def main():
    port = int(os.environ.get("PORT", 8088))
    print(f"Signal Scoring Engine API on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
