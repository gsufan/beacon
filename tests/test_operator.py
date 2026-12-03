"""Beacon Hub: the provider's overview of its customers, revenue and installations."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from hub.app import FIXED_COSTS, Hub, contribution, create_app, monthly_total  # noqa: E402


@pytest.fixture
def client(tmp_path):
    hub = Hub(tmp_path)
    hub.create_operator("ops@almenara.test", "Operación Almenara", "operador123")
    c = TestClient(create_app(hub))
    c.hub = hub
    return c


def _customer(client, org, email):
    res = client.post("/signup", json={"org_name": org, "name": "Admin", "email": email, "password": "secreta123"})
    return {"Authorization": f"Bearer {res.json()['session']}"}


def _ops(client):
    res = client.post("/ops/login", json={"email": "ops@almenara.test", "password": "operador123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['session']}"}


def test_contribution_matches_the_business_model():
    # 15 seats: $210.000 − $12.000 of support − $8.594 of gateway fee.
    assert monthly_total(15) == 210_000 and contribution(210_000) == 189_406


def test_overview_counts_customers_revenue_and_installations(client):
    andes = _customer(client, "Constructora Andes", "admin@andes.test")
    _customer(client, "Ferretería Sur", "admin@sur.test")  # stays on trial
    client.post("/org/plan", json={"seats": 15}, headers=andes)
    client.post("/instances", json={"name": "Servidor"}, headers=andes)
    client.post("/audit", json={"action": "consulta al código", "project_id": "api", "detail": ""}, headers=andes)

    data = client.get("/ops/overview", headers=_ops(client)).json()
    t = data["totals"]
    assert (t["paying"], t["trials"], t["mrr"], t["seats_sold"], t["online"]) == (1, 1, 210_000, 15, 1)
    assert t["result"] == 189_406 - FIXED_COSTS and t["break_even_15"] == 11
    andes_row = next(c for c in data["clients"] if c["name"] == "Constructora Andes")
    assert andes_row["status"] == "active" and andes_row["uses_7d"] == 1 and andes_row["instances"] == 1
    assert {e["action"] for e in data["events"]} >= {"organización creada", "plan contratado", "instalación registrada"}
    # Only account events are listed: what a team asks in Beacon Local is counted, never shown.
    assert "consulta al código" not in {e["action"] for e in data["events"]}


def test_overview_is_only_for_operators(client):
    admin = _customer(client, "Constructora Andes", "admin@andes.test")
    assert client.get("/ops/overview", headers=admin).status_code == 401  # a customer session is not an operator one
    assert client.get("/ops/overview").status_code == 401
    assert client.post("/ops/login", json={"email": "ops@almenara.test", "password": "otra-clave"}).status_code == 401
    assert client.post("/ops/login", json={"email": "admin@andes.test", "password": "secreta123"}).status_code == 401
    ops = _ops(client)
    assert client.get("/me", headers=ops).status_code == 401  # and an operator session opens no customer account
