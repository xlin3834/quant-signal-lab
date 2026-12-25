#!/usr/bin/env python3
"""Fetch longer real public futures history for backtests.

Snapshot 1h/4h windows are short (about 12 / 42 days). This script pulls
closed public candles and funding from Gate.io, Bitget, OKX and Hyperliquid
and writes them under data/history/. No API keys. No simulated prices.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "history"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "HYPEUSDT", "VVVUSDT"]
GATE = {s: s.replace("USDT", "_USDT") for s in SYMBOLS}
OKX = {s: s.replace("USDT", "-USDT-SWAP") for s in SYMBOLS}
HL = {s: s.replace("USDT", "") for s in SYMBOLS}

UA = {"User-Agent": "yanpan-terminal/1.0 (research; public market data)"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_json(url: str, data: bytes | None = None, retries: int = 4):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, **({"Content-Type": "application/json"} if data else {})})
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.6 * (2 ** i))
    raise RuntimeError(f"GET failed {url}: {last}")


def drop_forming(rows: list[dict], tf_ms: int, now_ms: int) -> list[dict]:
    return [r for r in rows if int(r["open_time_ms"]) + tf_ms <= now_ms]


TF_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def fetch_gate(symbol: str, timeframe: str) -> list[dict]:
    interval = {"1h": "1h", "4h": "4h", "1d": "1d"}[timeframe]
    url = (
        "https://api.gateio.ws/api/v4/futures/usdt/candlesticks?"
        + urllib.parse.urlencode({"contract": GATE[symbol], "interval": interval, "limit": 2000})
    )
    raw = get_json(url)
    rows = []
    for item in raw:
        ts = int(item["t"]) * 1000
        rows.append({
            "exchange": "gate",
            "symbol": symbol,
            "timeframe": timeframe,
            "open_time_ms": ts,
            "open": float(item["o"]),
            "high": float(item["h"]),
            "low": float(item["l"]),
            "close": float(item["c"]),
            "volume_base": float(item.get("v") or 0),
            "volume_quote": float(item.get("sum") or 0),
        })
    rows.sort(key=lambda r: r["open_time_ms"])
    return rows


def fetch_bitget(symbol: str, timeframe: str, pages: int = 12) -> list[dict]:
    gran = {"1h": "1H", "4h": "4H", "1d": "1D"}[timeframe]
    end = None
    seen = {}
    for _ in range(pages):
        params = {
            "symbol": symbol,
            "productType": "USDT-FUTURES",
            "granularity": gran,
            "limit": "200",
        }
        if end is not None:
            params["endTime"] = str(end)
        url = "https://api.bitget.com/api/v2/mix/market/history-candles?" + urllib.parse.urlencode(params)
        payload = get_json(url)
        data = payload.get("data") or []
        if not data:
            break
        oldest = None
        for item in data:
            ts = int(item[0])
            oldest = ts if oldest is None else min(oldest, ts)
            seen[ts] = {
                "exchange": "bitget",
                "symbol": symbol,
                "timeframe": timeframe,
                "open_time_ms": ts,
                "open": float(item[1]),
                "high": float(item[2]),
                "low": float(item[3]),
                "close": float(item[4]),
                "volume_base": float(item[5]),
                "volume_quote": float(item[6]) if len(item) > 6 else 0.0,
            }
        if oldest is None:
            break
        end = oldest - 1
        time.sleep(0.12)
        if len(data) < 200:
            break
    return [seen[k] for k in sorted(seen)]


def fetch_okx(symbol: str, timeframe: str, pages: int = 15) -> list[dict]:
    bar = {"1h": "1H", "4h": "4H", "1d": "1D"}[timeframe]
    after = None
    seen = {}
    for _ in range(pages):
        params = {"instId": OKX[symbol], "bar": bar, "limit": "100"}
        if after is not None:
            params["after"] = str(after)
        url = "https://www.okx.com/api/v5/market/history-candles?" + urllib.parse.urlencode(params)
        payload = get_json(url)
        data = payload.get("data") or []
        if not data:
            break
        oldest = None
        for item in data:
            ts = int(item[0])
            oldest = ts if oldest is None else min(oldest, ts)
            seen[ts] = {
                "exchange": "okx",
                "symbol": symbol,
                "timeframe": timeframe,
                "open_time_ms": ts,
                "open": float(item[1]),
                "high": float(item[2]),
                "low": float(item[3]),
                "close": float(item[4]),
                "volume_base": float(item[6]) if len(item) > 6 else float(item[5]),
                "volume_quote": float(item[7]) if len(item) > 7 else 0.0,
            }
        if oldest is None:
            break
        after = oldest
        time.sleep(0.12)
        if len(data) < 100:
            break
    return [seen[k] for k in sorted(seen)]


def fetch_hl(symbol: str, timeframe: str) -> list[dict]:
    now = int(time.time() * 1000)
    span = {"1h": 2000, "4h": 2000, "1d": 800}[timeframe]
    start = now - span * TF_MS[timeframe]
    body = json.dumps({
        "type": "candleSnapshot",
        "req": {"coin": HL[symbol], "interval": timeframe, "startTime": start, "endTime": now},
    }).encode()
    raw = get_json("https://api.hyperliquid.xyz/info", data=body)
    rows = []
    for item in raw or []:
        rows.append({
            "exchange": "hyperliquid",
            "symbol": symbol,
            "timeframe": timeframe,
            "open_time_ms": int(item["t"]),
            "open": float(item["o"]),
            "high": float(item["h"]),
            "low": float(item["l"]),
            "close": float(item["c"]),
            "volume_base": float(item.get("v") or 0),
            "volume_quote": 0.0,
        })
    rows.sort(key=lambda r: r["open_time_ms"])
    return rows


def fetch_funding_bitget(symbol: str) -> list[dict]:
    rows = []
    for page in range(1, 8):
        url = "https://api.bitget.com/api/v2/mix/market/history-fund-rate?" + urllib.parse.urlencode({
            "symbol": symbol,
            "productType": "USDT-FUTURES",
            "pageSize": "100",
            "pageNo": str(page),
        })
        payload = get_json(url)
        data = payload.get("data") or []
        if not data:
            break
        for item in data:
            rows.append({
                "exchange": "bitget",
                "symbol": symbol,
                "funding_time_ms": int(item["fundingTime"]),
                "funding_rate": float(item["fundingRate"]),
            })
        if len(data) < 100:
            break
        time.sleep(0.12)
    uniq = {r["funding_time_ms"]: r for r in rows}
    return [uniq[k] for k in sorted(uniq)]


def fetch_funding_okx(symbol: str) -> list[dict]:
    rows = []
    after = None
    for _ in range(8):
        params = {"instId": OKX[symbol], "limit": "100"}
        if after is not None:
            params["after"] = str(after)
        url = "https://www.okx.com/api/v5/public/funding-rate-history?" + urllib.parse.urlencode(params)
        payload = get_json(url)
        data = payload.get("data") or []
        if not data:
            break
        oldest = None
        for item in data:
            ts = int(item["fundingTime"])
            oldest = ts if oldest is None else min(oldest, ts)
            rows.append({
                "exchange": "okx",
                "symbol": symbol,
                "funding_time_ms": ts,
                "funding_rate": float(item.get("realizedRate") or item.get("fundingRate") or 0),
            })
        if oldest is None or len(data) < 100:
            break
        after = oldest
        time.sleep(0.12)
    uniq = {r["funding_time_ms"]: r for r in rows}
    return [uniq[k] for k in sorted(uniq)]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    now_ms = int(time.time() * 1000)
    report = {
        "fetched_at_utc": utc_now(),
        "note": "Public REST only. Forming candles dropped. No API keys.",
        "klines": [],
        "funding": [],
        "errors": [],
    }
    fetchers = [
        ("gate", fetch_gate),
        ("bitget", fetch_bitget),
        ("okx", fetch_okx),
        ("hyperliquid", fetch_hl),
    ]
    all_klines = []
    for exchange, fn in fetchers:
        for symbol in SYMBOLS:
            for tf in ("1h", "4h", "1d"):
                try:
                    rows = drop_forming(fn(symbol, tf), TF_MS[tf], now_ms)
                    all_klines.extend(rows)
                    report["klines"].append({
                        "exchange": exchange,
                        "symbol": symbol,
                        "timeframe": tf,
                        "rows": len(rows),
                        "start_ms": rows[0]["open_time_ms"] if rows else None,
                        "end_ms": rows[-1]["open_time_ms"] if rows else None,
                        "source": f"{exchange} public REST",
                    })
                    print(f"OK {exchange} {symbol} {tf} {len(rows)}", flush=True)
                except Exception as exc:  # noqa: BLE001
                    report["errors"].append({"exchange": exchange, "symbol": symbol, "timeframe": tf, "error": str(exc)})
                    print(f"FAIL {exchange} {symbol} {tf}: {exc}", flush=True)
                time.sleep(0.08)

    funding = []
    for symbol in SYMBOLS:
        for name, fn in (("bitget", fetch_funding_bitget), ("okx", fetch_funding_okx)):
            try:
                rows = fn(symbol)
                funding.extend(rows)
                report["funding"].append({
                    "exchange": name,
                    "symbol": symbol,
                    "rows": len(rows),
                    "start_ms": rows[0]["funding_time_ms"] if rows else None,
                    "end_ms": rows[-1]["funding_time_ms"] if rows else None,
                })
                print(f"OK funding {name} {symbol} {len(rows)}", flush=True)
            except Exception as exc:  # noqa: BLE001
                report["errors"].append({"exchange": name, "symbol": symbol, "kind": "funding", "error": str(exc)})
                print(f"FAIL funding {name} {symbol}: {exc}", flush=True)

    (OUT / "klines.json").write_text(json.dumps(all_klines, separators=(",", ":")))
    (OUT / "funding.json").write_text(json.dumps(funding, separators=(",", ":")))
    (OUT / "fetch_report.json").write_text(json.dumps(report, indent=2))
    print("wrote", OUT, "klines", len(all_klines), "funding", len(funding), "errors", len(report["errors"]))


if __name__ == "__main__":
    main()
