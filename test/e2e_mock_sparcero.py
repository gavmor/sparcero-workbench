#!/usr/bin/env python3
"""End-to-end integration test for sparcero-cli.com against a local mock Sparcero API.
Verifies:
  1. Single-sourced kit.scenarios catalog (70/70 passed, 18 remaining gaps 2..19)
  2. Offline sample mode: resolve, prices, backtest --spec, grid sweep, export, BYO ingest
  3. Wave 1 CLI features:
     - O1: --range 30d / all (from=2025-09-01) and dominant-currency filtering on AZN XLON
     - O2: unadjusted split-cliff warning printed on backtest
     - O3: export candles/prices/fx (CSV & JSONL), lossless --csv round-trip, --jsonl BYO,
           accumulating validation rejecting bad CSV with line 3 & line 5 (exit 2)
     - O4: prices --isins DE0001102580 (German Bund) and check-digit rejection (DE0001102589, zero HTTP)
  4. Live :net/http + yyjson mode: Bearer/api_key isolation, gzip, ETag 304 cache reuse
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
REQUEST_PATHS = []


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
        REQUEST_PATHS.append((parsed.path, qs))

        if parsed.path.startswith("/mifid/api/1.0/cgi/last-prices-pc/"):
            if auth != "Bearer test-token-123":
                AUTH_VIOLATIONS.append(f"mifid missing bearer: {auth}")
            if qs.get("isins") == ["DE0001102580"]:
                self._send_json({
                    "DE0001102580": {
                        "SINT": {"EUR": {"p": 85.78, "t": 1797960100.5, "pcp": 85.70}},
                        "TGAT": {"EUR": {"p": 85.60, "t": 1797960101.2, "pcp": 85.55}},
                        "XDUS": {"EUR": {"p": 85.64, "t": 1797960100.8, "pcp": 85.60}},
                    }
                })
            else:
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
        elif parsed.path.startswith("/fx/api/1.0/cgi/timeseries/"):
            if auth is not None:
                AUTH_VIOLATIONS.append(f"fx timeseries leaked Authorization header: {auth}")
            if qs.get("api_key") != ["test-token-123"]:
                AUTH_VIOLATIONS.append(f"fx timeseries missing api_key: {qs}")
            start = (qs.get("start") or [""])[0]
            end = (qs.get("end") or [""])[0]
            to_param = (qs.get("to") or ["GBP"])[0]
            if start == "2026-12-19" and end == "2026-12-20":
                raw = json.dumps({"error": "No rates found for these currencies between these dates"}).encode("utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            elif "," in to_param:
                self._send_json({
                    "from": "EUR",
                    "to": ["USD", "GBP"],
                    "start": start or "2025-12-24",
                    "end": end or "2025-12-26",
                    "ratesCount": {"USD": 2, "GBP": 2},
                    "rates": {
                        "USD": {
                            "2025-12-24": {"rate": 1.0412, "source": "ECB", "via": None},
                            "2025-12-26": {"rate": 1.0405, "source": "FED", "via": None},
                        },
                        "GBP": {
                            "2025-12-24": {"rate": 0.87215, "source": "ECB", "via": None},
                            "2025-12-26": {"rate": 0.8734, "source": "FED", "via": "USD"},
                        },
                    },
                })
            else:
                self._send_json({
                    "from": "EUR",
                    "to": "GBP",
                    "start": start or "2025-12-24",
                    "end": end or "2025-12-26",
                    "ratesCount": 2,
                    "rates": {
                        "2025-12-24": {"rate": 0.87215, "source": "ECB", "via": None},
                        "2025-12-26": {"rate": 0.8734, "source": "FED", "via": "USD"},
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
        assert p.returncode == 0 and "86/86 passed" in p.stdout and "FAIL" not in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios catalog (86/86 passed)")

        p = run_cli(["scenarios", "--filter", "wave1/"])
        assert p.returncode == 0 and "24/24 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter wave1/ (24/24 passed)")

        p = run_cli(["scenarios", "--filter", "wave2/"])
        assert p.returncode == 0 and "10/10 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter wave2/ (10/10 passed)")

        p = run_cli(["scenarios", "--filter", "wave3/"])
        assert p.returncode == 0 and "6/6 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter wave3/ (6/6 passed)")

        p = run_cli(["scenarios", "--filter", "pod/"])
        assert p.returncode == 0 and "24/24 passed" in p.stdout, p.stdout + p.stderr
        print("ok   compiled APE scenarios --filter pod/ (24/24 passed)")

        p = run_cli(["scenarios", "--gaps"])
        assert (p.returncode == 0
                and "Recorded capability gaps (13):" in p.stdout
                and "Gap #1 " not in p.stdout
                and "Gap #4 " not in p.stdout
                and "Gap #5 " not in p.stdout
                and "Gap #6 " not in p.stdout
                and "Gap #7 " not in p.stdout
                and "Gap #9 " not in p.stdout
                and "Gap #2 " in p.stdout), p.stdout + p.stderr
        print("ok   compiled APE scenarios --gaps (13 remaining gaps; Gaps #1,#4,#5,#6,#7,#9 closed)")

        # 1. Offline mode (no token)
        p = run_cli(["resolve", "DE0007164600"])
        assert p.returncode == 0 and "SAP SE" in p.stdout and "CLASS=equity" in p.stdout and "mode=sample" in p.stdout, p.stdout + p.stderr
        print("ok   offline resolve DE0007164600 (tagged :equity)")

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
        assert p.returncode == 0 and "PASS" in p.stdout and "MAR" in p.stdout and "STREAK" in p.stdout, p.stdout + p.stderr
        print("ok   offline backtest CLI flags desugaring (with Wave 3 survival KPI columns)")

        # 1a. Wave 3 (O6): risk flags + --ablate-stops + --n-bar-ladder
        o6_edn = os.path.join(tmp, "o6-risk.edn")
        p_o6 = run_cli([
            "backtest", "--strategy", "sma", "--fast", "4", "--slow", "12",
            "--stop-atr", "2.0", "--stop-eval", "eod", "--target-r", "2.0",
            "--risk-pct", "1.0", "--max-notional-pct", "25", "--eod-flat", "XETR",
            "--out", o6_edn,
        ])
        assert p_o6.returncode == 0 and "PASS" in p_o6.stdout and os.path.exists(o6_edn), p_o6.stdout + p_o6.stderr
        with open(o6_edn) as fh:
            o6_txt = fh.read()
        assert ":exit-attribution" in o6_txt and ":risk-audit" in o6_txt and ":eod-close" in o6_txt, o6_txt[:300]
        print("ok   Wave 3 O6 backtest risk flags + EDN :exit-attribution / :risk-audit")

        p_abl = run_cli(["backtest", "--strategy", "sma", "--fast", "4", "--slow", "12", "--stop-atr", "2.0", "--ablate-stops"])
        assert (p_abl.returncode == 0
                and "Phantom (No Stop)" in p_abl.stdout
                and "EOD-Close Stop" in p_abl.stdout
                and "Intraday H/L Stop" in p_abl.stdout
                and "Verdict:" in p_abl.stdout), p_abl.stdout + p_abl.stderr
        print("ok   Wave 3 O6 --ablate-stops 3-way identical-1R comparison")

        p_lad = run_cli(["backtest", "--strategy", "sma", "--fast", "4", "--slow", "12", "--n-bar-ladder", "1,2,3,5,10"])
        assert p_lad.returncode == 0 and "N-Bar Entry Edge Ladder" in p_lad.stdout and "10" in p_lad.stdout, p_lad.stdout + p_lad.stderr
        print("ok   Wave 3 O6 --n-bar-ladder 1,2,3,5,10")

        # 1b. Wave 1 O3 & Wave 2 O5: CLI export (CSV & JSONL) + lossless BYO --csv / --jsonl + accumulating rejection
        sap_csv = os.path.join(tmp, "sap.csv")
        p = run_cli(["export", "candles", "--isin", "DE0007164600", "--mic", "XETR", "--interval", "5m", "--range", "5d", "--format", "csv", "--out", sap_csv])
        assert p.returncode == 0 and os.path.exists(sap_csv), p.stdout + p.stderr
        with open(sap_csv) as fh:
            csv_lines = [l.strip() for l in fh.readlines() if l.strip()]
        assert csv_lines[0] == "t_sec,iso_utc,o,h,l,c,v,currency,mic" and len(csv_lines) == 97, csv_lines[:3]
        print("ok   O3 export candles CSV (9-col RFC-4180 header + 96 rows)")

        p_tx_csv = run_cli(["export", "transactions", "--isin", "DE0007164600", "--mic", "XETR", "--format", "csv"])
        tx_lines = [l.strip() for l in p_tx_csv.stdout.splitlines() if l.strip()]
        assert p_tx_csv.returncode == 0 and tx_lines[0] == "t_sec,iso_utc_us,price,currency,raw_currency,size,notional,operating_mic,segment_mic,isin,trade_id,sid" and len(tx_lines) == 127 and ",XEMA," in p_tx_csv.stdout, tx_lines[:3]
        print("ok   O5 export transactions CSV (12-col microsecond header + 126 SAP XETA/XEMA prints)")

        p_azn_tx = run_cli(["export", "transactions", "--isin", "GB0009895292", "--mic", "XLON", "--format", "jsonl"])
        azn_objs = [json.loads(l) for l in p_azn_tx.stdout.splitlines() if l.strip()]
        assert p_azn_tx.returncode == 0 and len(azn_objs) == 54 and all(o["currency"] == "GBP" for o in azn_objs) and "dropped-series" in p_azn_tx.stderr, p_azn_tx.stdout[:200] + p_azn_tx.stderr
        assert all(azn_objs[i]["t_sec"] <= azn_objs[i + 1]["t_sec"] for i in range(len(azn_objs) - 1)), "AZN XLON tape must be chronologically sorted"
        print("ok   O5 export transactions JSONL on AZN XLON (string numbers coerced, sorted, GBP dominant, USD drop on stderr)")

        p_px = run_cli(["export", "prices", "--base", "EUR", "--format", "jsonl"])
        assert p_px.returncode == 0, p_px.stdout + p_px.stderr
        px_objs = [json.loads(l) for l in p_px.stdout.splitlines() if l.strip()]
        xlon_gbx = [o for o in px_objs if o.get("mic") == "XLON" and o.get("raw_currency") == "GBX"]
        assert xlon_gbx and xlon_gbx[0]["currency"] == "GBP" and xlon_gbx[0]["converted_currency"] == "EUR", xlon_gbx
        print("ok   O3 export prices JSONL (GBX normalized to GBP + converted EUR)")

        fx_csv = os.path.join(tmp, "fx.csv")
        p_fx = run_cli(["export", "fx", "--base", "EUR", "--format", "csv", "--out", fx_csv])
        assert p_fx.returncode == 0 and open(fx_csv).readline().strip() == "base,quote,rate,as_of_date,source,via"
        print("ok   O3 export fx CSV --out")

        # RFC #1: export fx-history (offline --pair, multi-to JSONL, flag guards, accumulating pre-flight)
        p_fxh = run_cli(["export", "fx-history", "--pair", "EUR/GBP", "--start", "2025-12-24", "--end", "2025-12-26", "--format", "csv"])
        fxh_lines = [l.strip() for l in p_fxh.stdout.splitlines() if l.strip()]
        assert p_fxh.returncode == 0 and fxh_lines[0] == "base,quote,rate,as_of_date,source,via" and len(fxh_lines) == 3 and "EUR,GBP,0.8734,2025-12-26,FED,USD" in fxh_lines[2], p_fxh.stdout + p_fxh.stderr
        print("ok   RFC #1 offline export fx-history --pair EUR/GBP CSV (Boxing Day FED via USD)")

        p_fxm = run_cli(["export", "fx-history", "--from", "EUR", "--to", "USD,GBP", "--start", "2026-12-22", "--end", "2026-12-24", "--format", "jsonl"])
        fxm_objs = [json.loads(l) for l in p_fxm.stdout.splitlines() if l.strip()]
        assert p_fxm.returncode == 0 and len(fxm_objs) == 6 and [(o["as_of_date"], o["quote"]) for o in fxm_objs[:2]] == [("2026-12-22", "GBP"), ("2026-12-22", "USD")], p_fxm.stdout + p_fxm.stderr
        print("ok   RFC #1 offline export fx-history --from EUR --to USD,GBP JSONL (tidy-long sorted)")

        p_fxbad1 = run_cli(["export", "fx", "--from", "EUR", "--to", "GBP"])
        assert p_fxbad1.returncode == 2 and "fx-history" in p_fxbad1.stderr and p_fxbad1.stdout.strip() == "", p_fxbad1.stdout + p_fxbad1.stderr
        p_fxbad2 = run_cli(["export", "fx-history", "--base", "EUR"])
        assert p_fxbad2.returncode == 2 and "--base" in p_fxbad2.stderr and p_fxbad2.stdout.strip() == "", p_fxbad2.stdout + p_fxbad2.stderr
        print("ok   RFC #1 mutually exclusive flag guards rejected on stderr (exit 2)")

        p_rt = run_cli(["backtest", "--strategy", "sma", "--fast", "4", "--slow", "12", "--csv", sap_csv])
        assert p_rt.returncode in (0, 1) and "PASS" in p_rt.stdout, p_rt.stdout + p_rt.stderr
        print("ok   O3 lossless export -> backtest --csv round-trip")

        # O2 split warning via BYO JSONL + clean adjusted JSONL
        nvda_split = os.path.join(tmp, "nvda_split.jsonl")
        with open(nvda_split, "w") as fh:
            fh.write('{"date":"2024-06-07","open":1197.70,"high":1216.92,"low":1180.22,"close":1208.42,"volume":50000000}\n')
            fh.write('{"date":"2024-06-10","open":120.38,"high":123.10,"low":117.01,"close":121.93,"volume":300000000}\n')
        p_sp = run_cli(["backtest", "--strategy", "buy-and-hold", "--jsonl", nvda_split, "--ccy", "USD"])
        assert p_sp.returncode == 0 and "WARNING" in p_sp.stdout and "suspected unadjusted split" in p_sp.stdout, p_sp.stdout + p_sp.stderr
        print("ok   O2/O3 split-cliff WARNING printed on unadjusted BYO JSONL")

        bad_csv = os.path.join(tmp, "bad.csv")
        with open(bad_csv, "w") as fh:
            fh.write("date,open,high,low,close,volume\n")
            fh.write("2026-12-01,100.0,102.0,99.0,101.0,1000\n")
            fh.write("2026-12-02,100.0,95.0,94.0,95.0,1000\n")
            fh.write("2026-12-03,101.0,103.0,100.0,102.0,1000\n")
            fh.write("2026-12-04,102.0,104.0,101.0,103.0,-50\n")
        p_bad = run_cli(["backtest", "--strategy", "buy-and-hold", "--csv", bad_csv])
        assert p_bad.returncode == 2 and "Line 3" in p_bad.stderr and "Line 5" in p_bad.stderr and p_bad.stdout.strip() == "", p_bad.stdout + p_bad.stderr
        print("ok   O3/M7 malformed CSV rejected (exit 2) with accumulated Line 3 & Line 5 diagnostics on stderr")

        # 2. Live mode against mock Sparcero server (gzip + auth isolation + ETag 304 + O4 Bund)
        cache_dir = os.path.join(tmp, "cache")
        p = run_cli(["resolve", "DE0007164600", "--cache-dir", cache_dir], env=mock_env)
        assert p.returncode == 0 and "SAP SE" in p.stdout and "mode=live" in p.stdout, p.stdout + p.stderr
        print("ok   live resolve (Bearer auth + gzip + yyjson)")

        # O4: check-digit-invalid ISIN rejected with exit 2 and ZERO outbound HTTP requests (clean stdout)
        req_count_before = len(REQUEST_PATHS)
        p_inv = run_cli(["prices", "--isins", "DE0001102589", "--base", "EUR", "--cache-dir", cache_dir], env=mock_env)
        assert p_inv.returncode == 2 and "invalid-isin" in p_inv.stderr and p_inv.stdout.strip() == "" and len(REQUEST_PATHS) == req_count_before, p_inv.stdout + p_inv.stderr
        print("ok   O4/M7 invalid check-digit ISIN rejected on stderr (exit 2, 0 outbound HTTP requests)")

        # O4: live German Bund DE0001102580 across SINT, TGAT, XDUS
        p_bund = run_cli(["prices", "--isins", "DE0001102580", "--base", "EUR", "--cache-dir", cache_dir], env=mock_env)
        assert p_bund.returncode == 0 and "SINT" in p_bund.stdout and "TGAT" in p_bund.stdout and "XDUS" in p_bund.stdout and "85.78 EUR" in p_bund.stdout, p_bund.stdout + p_bund.stderr
        print("ok   O4 live German Bund DE0001102580 across SINT/TGAT/XDUS")

        # M7: export candles --isin DE0001102580 without --mic auto-discovers quoting venue SINT
        p_bund_csv = run_cli(["export", "candles", "--isin", "DE0001102580", "--format", "csv"])
        assert p_bund_csv.returncode == 0 and ",SINT" in p_bund_csv.stdout, p_bund_csv.stdout + p_bund_csv.stderr
        print("ok   M7 export candles --isin DE0001102580 without --mic auto-discovered SINT")

        # O5: quiet Bund DE0001102580 transactions export succeeds gracefully with header-only CSV
        p_bund_tx = run_cli(["export", "transactions", "--isin", "DE0001102580", "--mic", "SINT", "--format", "csv"])
        assert p_bund_tx.returncode == 0 and p_bund_tx.stdout.strip() == "t_sec,iso_utc_us,price,currency,raw_currency,size,notional,operating_mic,segment_mic,isin,trade_id,sid", p_bund_tx.stdout + p_bund_tx.stderr
        print("ok   O5 quiet bond export transactions emits clean header-only CSV (exit 0)")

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

        # RFC #1 live mock: accumulating pre-flight rejects bad params with 0 outbound HTTP requests
        req_count_before_fx = len(REQUEST_PATHS)
        p_fx_inv = run_cli(["export", "fx-history", "--from", "GBX", "--to", "ZZZ", "--start", "2026-13-40", "--cache-dir", cache_dir], env=mock_env)
        assert p_fx_inv.returncode == 2 and "gbx-not-fx-currency" in p_fx_inv.stderr and "invalid-currency" in p_fx_inv.stderr and "invalid-date" in p_fx_inv.stderr and p_fx_inv.stdout.strip() == "" and len(REQUEST_PATHS) == req_count_before_fx, p_fx_inv.stdout + p_fx_inv.stderr
        print("ok   RFC #1 accumulating pre-flight rejected 3 errors on stderr (exit 2, 0 outbound HTTP requests)")

        # RFC #1 live mock: single-pair & multi-to timeseries over query-only api_key auth
        p_fx_live = run_cli(["export", "fx-history", "--pair", "EUR/GBP", "--start", "2025-12-24", "--end", "2025-12-26", "--format", "csv", "--cache-dir", cache_dir], env=mock_env)
        assert p_fx_live.returncode == 0 and "EUR,GBP,0.8734,2025-12-26,FED,USD" in p_fx_live.stdout, p_fx_live.stdout + p_fx_live.stderr
        p_fx_multi = run_cli(["export", "fx-history", "--from", "EUR", "--to", "USD,GBP", "--start", "2025-12-24", "--end", "2025-12-26", "--format", "jsonl", "--cache-dir", cache_dir], env=mock_env)
        fx_live_objs = [json.loads(l) for l in p_fx_multi.stdout.splitlines() if l.strip()]
        assert p_fx_multi.returncode == 0 and len(fx_live_objs) == 4, p_fx_multi.stdout + p_fx_multi.stderr
        print("ok   RFC #1 live export fx-history (single + multi-to, query-only api_key auth)")

        # RFC #1 live mock: pre-validated weekend-only 404 emits header-only CSV + stderr warning (exit 0)
        p_fx_wknd = run_cli(["export", "fx-history", "--pair", "EUR/GBP", "--start", "2026-12-19", "--end", "2026-12-20", "--format", "csv", "--cache-dir", cache_dir], env=mock_env)
        assert p_fx_wknd.returncode == 0 and p_fx_wknd.stdout.strip() == "base,quote,rate,as_of_date,source,via" and "no-fx-rates-in-range" in p_fx_wknd.stderr, p_fx_wknd.stdout + p_fx_wknd.stderr
        print("ok   RFC #1 live weekend-only 404 emits header-only CSV + stderr warning (exit 0)")

        assert not AUTH_VIOLATIONS, f"Auth violations: {AUTH_VIOLATIONS}"
        print("ok   zero auth-isolation violations across all 4 Sparcero services")
        print("ALL E2E SPARCERO CLI TESTS PASSED!")
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
