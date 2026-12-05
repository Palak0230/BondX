"""
Locust load test for BondX REST API endpoints.

Run headless:
    locust -f benchmarks/load_test.py --host http://localhost:8000 --headless -u 50 -r 10 -t 30s
"""

from locust import HttpUser, between, task


SAMPLE_PRICE_PAYLOAD = {
    "term_sheet": {
        "face_value": 100.0,
        "redemption_value": 100.0,
        "issue_date": "2026-02-15",
        "settlement_date": "2026-12-05",
        "maturity_date": "2036-02-15",
        "coupon_rate": 0.0425,
        "coupon_frequency": 2,
        "coupon_type": "FIXED",
        "day_count_convention": "ACT/ACT_ICMA",
        "business_day_convention": "MODIFIED_FOLLOWING",
        "payment_calendar": "US_GOVT",
        "amortization_type": "BULLET",
    },
    "market_yield": 0.044,
    "persist_history": False,
}


class BondXApiUser(HttpUser):
    wait_time = between(0.05, 0.25)
    headers: dict[str, str] = {}

    def on_start(self):
        resp = self.client.post(
            "/api/v1/auth/login",
            json={"email": "quant@bondx.io", "password": "Quant@BondX2026"},
        )
        if resp.status_code == 200:
            token = resp.json().get("access_token", "")
            self.headers = {"Authorization": f"Bearer {token}"}

    @task(5)
    def price_inline_bond(self):
        self.client.post("/api/v1/pricing/calculate", json=SAMPLE_PRICE_PAYLOAD, headers=self.headers)

    @task(2)
    def list_bonds(self):
        self.client.get("/api/v1/bonds?page=1&page_size=20", headers=self.headers)

    @task(2)
    def duration_analytics(self):
        self.client.post("/api/v1/analytics/duration", json=SAMPLE_PRICE_PAYLOAD, headers=self.headers)

    @task(1)
    def yield_curves(self):
        self.client.get("/api/v1/market/yield-curves", headers=self.headers)
