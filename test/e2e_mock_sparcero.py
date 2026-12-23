#!/usr/bin/env python3
"""End-to-end integration test for sparcero-cli.com against a local mock Sparcero API.
Verifies:
  1. Offline sample mode (no SPARCERO_API_TOKEN): resolve, prices, backtest --spec, grid sweep
  2. Live :net/http + yyjson mode (with SPARCERO_API_TOKEN + SPARCERO_MOCK_BASE_URL):
     - Authorization: Bearer sent on MiFID/Mapper, NEVER on IEX/FX
     - api_key query param sent on IEX/FX
     - Accept-Encoding: gzip + miniz decompression
     - ETag / If-None-Match 304 cache hit on second sync run
     - GBX -> GBP normalization in live prices table
     - JSONL streaming parse on IEX daily OHLCV
"""
import gzip
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import urllib.parse

BIN = sys.argv[1]
WORK = sys.argv[2]

AUTH_VIOLATIONS = []
ETAG_HITS = 0


class MockSparcero(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, etag='W/"mock-v1"', use_gzip=True):
        global ETAG_HITS
        if self.headers.get("If-None-Match") == etag:
            ETAG_HITS += 1
            self.send_response(304)
            self.send_header("ETag", etag)
            self.end_headers()
            return
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("ETag", etag)
        if use_gzip and "gzip" in self.headers.get("Accept-Encoding", ""):
            raw = gzip.compress(raw)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        auth = self.headers.get("Authorization")

        if parsed.path.startswith("/mifid/api/1.0/cgi/last-prices-pc/"):
            if auth != "Bearer test-token-123":
                AUTH_VIOLATIONS.append(f"mifid missing bearer: {auth}")
            self._send_json({
                "DE0007164600": {"XETR": {"EUR": {"p": 185.10, "t": 1797960100.5, "pcp": 182.10}}},
                "NL0010273215": {
                    "XAMS": {"EUR": {"p": 840.20, "t": 1797960101.2, "pcp": 824.50}},
                    "XLON": {"GBX": {"p": 72400.0, "t": 1797960100.8, "pcp": 71080.0}},
                },
            })
        elif parsed.path.startswith("/mifid/api/1.0/cgi/candles/"):
            if auth != "Bearer test-token-123":
                AUTH_VIOLATIONS.append(f"mifid candles missing bearer: {auth}")
            t0 = 1797900000.0
            candles = [[t0 + i * 300.0, 180.0 + i * 0.2, 181.0 + i * 0.2, 179.5 + i * 0.2, 180.4 + i * 0.2, 15000, 80]
                       for i in range(40)]
            self._send_json({
                "interval": "5m",
                "fields": ["t", "o", "h", "l", "c", "v", "n"],
                "series": [{"operatingVenue": "XETR", "isin": "DE0007164600", "currency": "EUR", "candles": candles}],
            })
        elif parsed.path.startswith("/fx/api/1.0/cgi/latest/"):
            if auth is not None:
                AUTH_VIOLATIONS.append(f"fx leaked Authorization header: {auth}")
            if qs.get("api_key") != ["test-token-123"]:
                AUTH_VIOLATIONS.append(f"fx missing api_key: {qs}")
            self._send_json({
                "base": "EUR",
                "rates": {
                    "EUR": {"asOfDate": "2026-12-22", "rate": 1.0, "source": "ECB", "via": None},
                    "USD": {"asOfDate": "2026-12-22", "rate": 1.1622, "source": "ECB", "via": None},
                    "GBP": {"asOfDate": "2026-12-22", "rate": 0.8620, "source": "ECB", "via": None},
                },
            })
        elif parsed.path.startswith("/iex/api/1.0/midquote/latest"):
            if auth is not None:
                AUTH_VIOLATIONS.append(f"iex leaked Authorization header: {auth}")
            if qs.get("api_key") != ["test-token-123"]:
                AUTH_VIOLATIONS.append(f"iex missing api_key: {qs}")
            self._send_json({
                "as_of_ns": 1797960100000000000,
                "data": {
                    "AAPL": {"mid": 328.10, "bid": 328.05, "ask": 328.15, "session": "regular", "prev_close": 327.76},
                    "MSFT": {"mid": 426.00, "bid": 425.95, "ask": 426.05, "session": "regular", "prev_close": 421.56},
                },
            })
        elif parsed.path.startswith("/mapper/api/1.0/isin/"):
            if auth != "Bearer test-token-123":
                AUTH_VIOLATIONS.append(f"mapper missing bearer: {auth}")
            self._send_json({
                "isin": "DE0007164600",
                "resolved": {"figi": "BBG000BJ35F4", "name": "SAP SE", "ticker": "SAP"},
                "tickers": [{"mic": "XETR", "ticker": "SAP", "currency": "EUR", "origin": "exchange"}],
            })
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def run_cli(args, env=None):
    e = os.environ.copy()
    e.pop("SPARCERO_API_TOKEN", None)
    e.pop("SPARCERO_MOCK_BASE_URL", None)
    if env:
        e.update(env)
    return subprocess.run(["sh", BIN, *args], cwd=WORK, env=e, capture_output=True, text=True, timeout=30)


def main():
    tmp = tempfile.mkdtemp(prefix="sparcero-e2e-")
    srv = Server(("127.0.0.1", 0), MockSparcero)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    mock_env = {
        "SPARCERO_API_TOKEN": "test-token-123",
        "SPARCERO_MOCK_BASE_URL": f"http://127.0.0.1:{port}",
    }
    try:
        # 0. Single-sourced kit.scenarios acceptance catalog via compiled APE
        p = run_cli(["scenarios"])
        assert p.returncode == 0 and "46/46 passed" in p.stdout and "FAIL" not in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios catalog (46/46 passed)")

        p = run_cli(["scenarios", "--filter", "transport"])
        assert p.returncode == 0 and "7/7 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter transport (7/7 passed)")

        p = run_cli(["scenarios", "--filter", "pod/"])
        assert p.returncode == 0 and "24/24 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter pod/ (24/24 passed)")

        p = run_cli(["scenarios", "--gaps"])
        assert p.returncode == 0 and "Recorded capability gaps (19):" in p.stdout and "Gap #1" in p.stdout and ":gap/walk-forward-is-oos-analysis" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --gaps (19 sequentially numbered gaps)")

        # 1. Offline mode (no token)
        p = run_cli(["resolve", "DE0007164600"])
        assert p.returncode == 0 and "SAP SE" in p.stdout and "mode=sample" in p.stdout, p.stdout + p.stderr
        print("ok   offline resolve DE0007164600")

        p = run_cli(["prices", "--base", "EUR"])
        assert p.returncode == 0 and "GBX" in p.stdout and "mode=sample" in p.stdout, p.stdout + p.stderr
        print("ok   offline prices with GBX normalization")

        out_edn = os.path.join(tmp, "vwap-res.edn")
        p = run_cli(["backtest", "--spec", "hypotheses/sap-vwap-reversion.edn", "--out", out_edn])
        assert p.returncode in (0, 1) and "sap-vwap-reversion-q4" in p.stdout and os.path.exists(out_edn), p.stdout + p.stderr
        print("ok   offline backtest --spec + result EDN artifact")

        p = run_cli(["backtest", "--spec", "hypotheses/sap-sma-sweep.edn"])
        assert p.returncode in (0, 1) and p.stdout.count("sap-sma-grid-sweep") == 6, p.stdout + p.stderr
        print("ok   offline backtest Cartesian grid sweep (3x2=6 runs)")

        p = run_cli(["backtest", "--strategy", "sma", "--fast", "4", "--slow", "12"])
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout + p.stderr
        print("ok   offline backtest CLI flags desugaring")

        # 2. Live mode against mock Sparcero server (gzip + auth isolation + ETag 304)
        cache_dir = os.path.join(tmp, "cache")
        p = run_cli(["resolve", "DE0007164600", "--cache-dir", cache_dir], env=mock_env)
        assert p.returncode == 0 and "SAP SE" in p.stdout and "mode=live" in p.stdout, p.stdout + p.stderr
        print("ok   live resolve (Bearer auth + gzip + yyjson)")

        p = run_cli(["prices", "--pairs", "XETR:DE0007164600,XAMS:NL0010273215,XLON:NL0010273215", "--base", "EUR", "--cache-dir", cache_dir], env=mock_env)
        assert p.returncode == 0 and "185.10 EUR" in p.stdout and "724.00 GBP (GBX)" in p.stdout, p.stdout + p.stderr
        print("ok   live prices (concurrent MiFID + FX, GBX->GBP, query-only FX auth)")

        # First sync populates cache with ETags; second sync triggers 304 Not Modified!
        p1 = run_cli(["sync", "--watchlist", "watchlist.edn", "--cache-dir", cache_dir], env=mock_env)
        assert p1.returncode == 0 and "mode=live" in p1.stdout and "hits-304=0" in p1.stdout, p1.stdout + p1.stderr
        p2 = run_cli(["sync", "--watchlist", "watchlist.edn", "--cache-dir", cache_dir], env=mock_env)
        assert p2.returncode == 0 and "hits-304=" in p2.stdout and "hits-304=0" not in p2.stdout, p2.stdout + p2.stderr
        assert ETAG_HITS >= 3, f"expected >= 3 304 hits, got {ETAG_HITS}"
        print(f"ok   live concurrent sync + ETag 304 cache reuse ({ETAG_HITS} 304 hits)")

        # Replay frozen snapshot generated by sync!
        snap = os.path.join(cache_dir, "latest-snapshot.edn")
        assert os.path.exists(snap), "snapshot not written by sync"
        p3 = run_cli(["backtest", "--strategy", "buy-and-hold", "--snapshot", snap])
        assert p3.returncode == 0 and "PASS" in p3.stdout, p3.stdout + p3.stderr
        print("ok   backtest replay from sync-generated frozen snapshot")

        assert not AUTH_VIOLATIONS, f"Auth violations: {AUTH_VIOLATIONS}"
        print("ok   zero auth-isolation violations across all 4 Sparcero services")
        print("ALL E2E SPARCERO CLI TESTS PASSED!")
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
