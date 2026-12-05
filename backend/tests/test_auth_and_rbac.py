from app.core.auth import decode_access_token, hash_password, verify_password


def test_password_hashing_and_verification():
    h = hash_password("StrongPass!2026")
    assert verify_password("StrongPass!2026", h) is True
    assert verify_password("WrongPass!2026", h) is False


def test_unauthenticated_requests_rejected_with_401(client):
    assert client.get("/api/v1/bonds").status_code == 401
    assert client.get("/api/v1/overview").status_code == 401
    assert client.post("/api/v1/pricing/calculate", json={"bond_id": 1}).status_code == 401


def test_register_and_login_flow(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "New.Analyst@BondX.io",
            "full_name": "New Analyst",
            "password": "AnalystPassword123",
            "requested_role": "QUANT_ANALYST",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["token_type"] == "bearer"
    assert len(data["access_token"].split(".")) == 3
    claims = decode_access_token(data["access_token"])
    assert claims["email"] == "new.analyst@bondx.io"
    assert claims["role"] == "QUANT_ANALYST"
    assert data["user"]["role"] == "QUANT_ANALYST"
    assert "pricing:execute" in data["user"]["permissions"]

    # Verify /auth/me works with the newly registered JWT
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new.analyst@bondx.io"

    # Log in using email and password and verify fresh JWT works on protected routes
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "new.analyst@bondx.io", "password": "AnalystPassword123"},
    )
    assert login_res.status_code == 200
    login_token = login_res.json()["access_token"]
    assert len(login_token.split(".")) == 3
    priced = client.post(
        "/api/v1/pricing/calculate",
        json={"bond_id": 1},
        headers={"Authorization": f"Bearer {login_token}"},
    )
    assert priced.status_code == 200

    # Self-escalation to ADMIN must be rejected by Pydantic Literal validation (422)
    esc = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@bondx.io",
            "full_name": "Attacker",
            "password": "Password1234",
            "requested_role": "ADMIN",
        },
    )
    assert esc.status_code == 422

    # Bad password fails with 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "new.analyst@bondx.io", "password": "wrong"},
    )
    assert bad_login.status_code == 401


def test_rbac_authorization_enforcement(client, viewer_headers, quant_headers, admin_headers):
    # VIEWER can read bonds, overview, cashflows, history
    assert client.get("/api/v1/bonds", headers=viewer_headers).status_code == 200
    assert client.get("/api/v1/overview", headers=viewer_headers).status_code == 200
    assert client.get("/api/v1/bonds/1/cashflows", headers=viewer_headers).status_code == 200

    # VIEWER is forbidden (403) from executing pricing mutations, creating bonds, or simulations
    assert client.post("/api/v1/pricing/calculate", json={"bond_id": 1}, headers=viewer_headers).status_code == 403
    assert client.post(
        "/api/v1/simulation/rate-shock",
        json={"bond_id": 1, "shock_bps": 50},
        headers=viewer_headers,
    ).status_code == 403

    # QUANT_ANALYST can price and simulate, but is forbidden (403) from ADMIN-only routes
    assert client.post("/api/v1/pricing/calculate", json={"bond_id": 1}, headers=quant_headers).status_code == 200
    assert client.delete("/api/v1/bonds/1", headers=quant_headers).status_code == 403
    assert client.get("/api/v1/auth/users", headers=quant_headers).status_code == 403
    assert client.post("/api/v1/benchmarks/run?workload_size=100", headers=quant_headers).status_code == 403

    # ADMIN can list users and update roles
    users_resp = client.get("/api/v1/auth/users", headers=admin_headers)
    assert users_resp.status_code == 200
    users = users_resp.json()
    viewer = next(u for u in users if u["email"] == "viewer@bondx.io")
    patched = client.patch(
        f"/api/v1/auth/users/{viewer['id']}/role",
        json={"role": "QUANT_ANALYST", "is_active": True},
        headers=admin_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["role"] == "QUANT_ANALYST"
    # Restore viewer role
    client.patch(
        f"/api/v1/auth/users/{viewer['id']}/role",
        json={"role": "VIEWER", "is_active": True},
        headers=admin_headers,
    )
