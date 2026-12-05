def test_health_and_ready_and_public_summary(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"

    p = client.get("/api/v1/public/summary")
    assert p.status_code == 200
    assert p.json()["total_bonds"] >= 10


def test_bond_crud_and_pricing_flow(client, admin_headers):
    res = client.get("/api/v1/bonds", headers=admin_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] >= 10

    payload = {
        "isin": "TEST-API-BOND-01",
        "bond_name": "API Test Bond 5.0% 2032",
        "issuer_name": "API Test Issuer",
        "currency": "USD",
        "bond_type": "CORPORATE",
        "face_value": 100,
        "issue_date": "2026-01-15",
        "settlement_date": "2026-12-05",
        "maturity_date": "2032-01-15",
        "coupon_rate": 0.05,
        "coupon_frequency": 2,
        "coupon_type": "FIXED",
        "market_yield": 0.048,
        "day_count_convention": "30/360_US",
    }
    created = client.post("/api/v1/bonds", json=payload, headers=admin_headers)
    assert created.status_code == 201
    bond_id = created.json()["id"]

    priced = client.post("/api/v1/pricing/calculate", json={"bond_id": bond_id}, headers=admin_headers)
    assert priced.status_code == 200
    p_data = priced.json()
    assert float(p_data["dirty_price"]) > float(p_data["clean_price"])

    ytm_resp = client.post(
        "/api/v1/pricing/yield",
        json={"bond_id": bond_id, "target_price": float(p_data["clean_price"]), "price_type": "CLEAN"},
        headers=admin_headers,
    )
    assert ytm_resp.status_code == 200
    assert abs(ytm_resp.json()["ytm"] - 0.048) < 1e-5

    risk_resp = client.post("/api/v1/analytics/duration", json={"bond_id": bond_id}, headers=admin_headers)
    assert risk_resp.status_code == 200
    assert len(risk_resp.json()["shock_scenarios"]) == 8

    deleted = client.delete(f"/api/v1/bonds/{bond_id}", headers=admin_headers)
    assert deleted.status_code == 204


def test_invariant_11_portfolio_reconciliation(client, quant_headers):
    bonds = client.get("/api/v1/bonds", headers=quant_headers).json()["items"][:3]
    holdings = [{"bond_id": b["id"], "quantity": 100.0 * (i + 1)} for i, b in enumerate(bonds)]
    resp = client.post(
        "/api/v1/analytics/portfolio",
        json={"portfolio_name": "Reconcile Check", "save_portfolio": False, "holdings": holdings},
        headers=quant_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    sum_mv = sum(h["market_value"] for h in data["holdings"])
    assert abs(data["total_market_value"] - sum_mv) < 1e-6


def test_invariant_10_batch_csv_isolation(client, quant_headers):
    csv_text = (
        "isin,face_value,issue_date,settlement_date,maturity_date,coupon_rate,coupon_frequency,market_yield\n"
        "CSV-OK-1,100,2026-01-15,2026-12-05,2031-01-15,0.05,2,0.045\n"
        "CSV-BAD-1,-50,2026-01-15,2026-12-05,2031-01-15,0.05,2,0.045\n"
        "CSV-OK-2,1000,2026-01-15,2026-12-05,2034-01-15,0.06,2,0.055\n"
    )
    resp = client.post(
        "/api/v1/pricing/batch-csv",
        files={"file": ("test.csv", csv_text.encode("utf-8"), "text/csv")},
        headers=quant_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_records"] == 3
    assert body["successfully_priced"] == 2
    assert body["failed_calculations"] == 1
    assert body["results"][0]["status"] == "SUCCESS"
    assert body["results"][1]["status"] == "FAILED"
    assert body["results"][2]["status"] == "SUCCESS"


def test_market_curves_simulation_history_and_overview(client, quant_headers):
    curves = client.get("/api/v1/market/yield-curves", headers=quant_headers)
    assert curves.status_code == 200
    assert len(curves.json()) >= 4

    shock = client.post(
        "/api/v1/simulation/rate-shock",
        json={"bond_id": 1, "shock_bps": 100},
        headers=quant_headers,
    )
    assert shock.status_code == 200
    assert shock.json()["price_change"] < 0

    elast = client.post(
        "/api/v1/simulation/demand-elasticity",
        json={"base_price": 100.0, "base_demand": 5000.0, "price_change_pct": -2.0, "demand_change_pct": 3.0},
        headers=quant_headers,
    )
    assert elast.status_code == 200
    assert elast.json()["is_simulated"] is True

    overview = client.get("/api/v1/overview", headers=quant_headers)
    assert overview.status_code == 200
    assert overview.json()["total_bonds"] >= 10

    history = client.get("/api/v1/history", headers=quant_headers)
    assert history.status_code == 200
    assert len(history.json()) >= 1
