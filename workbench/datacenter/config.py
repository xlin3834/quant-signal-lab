"""Drive root and the ten category folders. Detection lists children; it never creates folders."""
from __future__ import annotations

import os

ROOT_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_ROOT_FOLDER_ID", "19PDv_dGc7IOTmKIkFOgqjnG0ItDZ6DwM").strip()
ROOT_FOLDER_URL = f"https://drive.google.com/drive/folders/{ROOT_FOLDER_ID}"

# Known ids are a cross-check after listing. The listing is the source of truth.
CATEGORY_SPECS = (
    {"code": "01", "name": "01 原始行情与历史K线", "known_id": "1hY9fXLijpTFPshbE2uh9SYyobVI8nZb0"},
    {"code": "02", "name": "02 实时成交与订单簿", "known_id": "1yZop-9V73pnfXJTwzJvrOvp07nU4Xp6a"},
    {"code": "03", "name": "03 订单流与足迹数据", "known_id": "1k1iagUARr1_Sj0IEbiZcBEuyCYiIS0s2"},
    {"code": "04", "name": "04 合约持仓与资金费率", "known_id": "1qCYvPIKh9sNpH1TIWxhE8NhEHQFFgPU8"},
    {"code": "05", "name": "05 强平与流动性数据", "known_id": "1AkePl2YAM-qnaQk4JZjkrEQHKtfNJNto"},
    {"code": "06", "name": "06 交易信号与策略", "known_id": "1RltWomLRD2YiglOegNcv6rldDhsZ0dLI"},
    {"code": "07", "name": "07 回测与绩效统计", "known_id": "1hjimhK8xLHLt-dQsbCEEzSceqSG2dDDE"},
    {"code": "08", "name": "08 研究报告与论文", "known_id": "1IWC-6FruH6a1NdEem2mh5XOsls4tG_ZS"},
    {"code": "09", "name": "09 Signal Lab 源码与接口文档", "known_id": "1dsc5pML_KIM1Rb3es3_hBgU_D59NpNSD"},
    {"code": "10", "name": "10 数据质量与运行日志", "known_id": "1oE6QiFqIurCvdDHUfND1xCMZ3Y900WfT"},
)

FOLDER_MIME = "application/vnd.google-apps.folder"
CORE_SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT")
CANDLE_INTERVALS = ("15m", "1H")
BITGET_PRODUCT = "USDT-FUTURES"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
OAUTH_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
OAUTH_TOKEN = "https://oauth2.googleapis.com/token"
DRIVE_FILES = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
DRIVE_ABOUT = "https://www.googleapis.com/drive/v3/about"

ENV_CLIENT_ID = "GOOGLE_CLIENT_ID"
ENV_CLIENT_SECRET = "GOOGLE_CLIENT_SECRET"
ENV_REDIRECT_URI = "GOOGLE_REDIRECT_URI"
ENV_ROOT = "GOOGLE_DRIVE_ROOT_FOLDER_ID"


def oauth_client():
    return {
        "client_id": os.environ.get(ENV_CLIENT_ID, "").strip(),
        "client_secret": os.environ.get(ENV_CLIENT_SECRET, "").strip(),
        "redirect_uri": os.environ.get(ENV_REDIRECT_URI, "").strip(),
    }


def oauth_configured() -> bool:
    client = oauth_client()
    return bool(client["client_id"] and client["client_secret"] and client["redirect_uri"])
