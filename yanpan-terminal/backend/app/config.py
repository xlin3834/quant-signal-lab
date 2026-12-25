from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLED_DATA = ROOT / "data"

DATA_DIR = Path(os.environ.get("DATA_DIR", str(BUNDLED_DATA))).resolve()
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
REFRESH_SECONDS = int(os.environ.get("REFRESH_SECONDS", "60"))
ENABLE_LIVE_REFRESH = os.environ.get("ENABLE_LIVE_REFRESH", "1") != "0"

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "HYPEUSDT", "VVVUSDT"]
EXCHANGES = ["bitget", "okx", "gate", "hyperliquid"]
TIMEFRAMES = ["1h", "4h", "1d"]

FEE_RATE = 0.0005
SLIPPAGE_RATE = 0.0002

GATE_CONTRACT = {s: s.replace("USDT", "_USDT") for s in SYMBOLS}
OKX_INST = {s: s.replace("USDT", "-USDT-SWAP") for s in SYMBOLS}
HL_COIN = {s: s.replace("USDT", "") for s in SYMBOLS}

# Gate USDT perpetual quanto_multiplier from the public contract spec.
# Used only when the live contract endpoint is unavailable. total_size is contracts.
GATE_QUANTO = {
    "BTCUSDT": 0.0001,
    "ETHUSDT": 0.01,
    "SOLUSDT": 1.0,
    "BNBUSDT": 0.001,
    "XRPUSDT": 10.0,
    "DOGEUSDT": 10.0,
    "HYPEUSDT": 0.1,
    "VVVUSDT": 0.1,
}

TF_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
