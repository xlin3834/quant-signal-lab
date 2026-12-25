from backend.app.live import comparable_open_interest


def test_gate_contracts_convert_to_usd_near_coin_venues():
    mark = 50000.0
    bitget = comparable_open_interest(
        "bitget",
        "BTCUSDT",
        {"open_interest_base": 39000.0, "mark_price": mark, "oi_unit": "base_coin"},
    )
    gate_legacy = comparable_open_interest(
        "gate",
        "BTCUSDT",
        {"open_interest_base": 775_579_156.0, "mark_price": mark},
    )
    assert bitget is not None and gate_legacy is not None
    assert gate_legacy["raw_unit"] == "张合约"
    assert gate_legacy["base_unit"] == "BTC"
    # 775,579,156 contracts * 0.0001 BTC = 77,557.9156 BTC
    assert abs(gate_legacy["open_interest_base"] - 77557.9156) < 1e-4
    assert abs(gate_legacy["open_interest_usd"] - 77557.9156 * mark) < 1.0
    # Converted Gate notional must be the same order of magnitude as Bitget, not 10,000x larger.
    assert gate_legacy["open_interest_usd"] < bitget["open_interest_usd"] * 5


def test_okx_uses_published_usd_notional():
    row = comparable_open_interest(
        "okx",
        "BTCUSDT",
        {
            "open_interest_base": 3_394_688.96,
            "open_interest_usd": 1_687_907_244.69,
            "mark_price": 49700.0,
        },
    )
    assert row is not None
    assert row["raw_unit"] == "张合约"
    assert row["open_interest_usd"] == 1_687_907_244.69
    assert row["open_interest_base"] is not None
    assert 30_000 < row["open_interest_base"] < 40_000


def test_hyperliquid_coin_quantity_times_mark():
    row = comparable_open_interest(
        "hyperliquid",
        "BTCUSDT",
        {"open_interest_base": 48000.0, "mark_price": 50000.0, "oi_unit": "base_coin"},
    )
    assert row is not None
    assert row["open_interest_usd"] == 2_400_000_000.0
    assert row["raw_unit"] == "BTC"
