from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_and_modules():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        body = h.json()
        assert body["status"] in {"ok", "degraded"}
        assert body["snapshot_bars_btc_1h"] > 0

        meta = client.get("/api/meta").json()
        assert "BTCUSDT" in meta["symbols"]
        assert meta["order_placement"] is False

        chart = client.get("/api/chart", params={"exchange": "bitget", "symbol": "BTCUSDT", "timeframe": "1h"})
        assert chart.status_code == 200
        assert len(chart.json()["bars"]) > 20

        ind = client.get("/api/indicators", params={"symbol": "ETHUSDT", "timeframe": "4h"})
        assert ind.status_code == 200
        assert ind.json()["latest"]["rsi14"] is not None

        of = client.get("/api/orderflow", params={"exchange": "bitget", "symbol": "BTCUSDT"})
        assert of.status_code == 200
        assert of.json()["summary"]["trade_count"] > 0

        st = client.get("/api/structure", params={"symbol": "BTCUSDT", "timeframe": "4h"})
        assert st.status_code == 200
        assert "events" in st.json()

        src = client.get("/api/sources")
        assert src.status_code == 200
        assert src.json()["intel_source_count"] >= 70
