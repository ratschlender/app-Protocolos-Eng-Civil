"""Backend tests for Engenheiro de Campo IA."""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://fieldai-works.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

# Shared state across tests
STATE = {}


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def auth_headers(session):
    # Ensure seed first
    r = session.post(f"{API}/seed", timeout=60)
    assert r.status_code == 200, f"seed failed: {r.status_code} {r.text}"
    STATE["obra_id"] = r.json().get("obra_id")

    # Login
    r = session.post(f"{API}/auth/login", json={"email": "engenheiro@demo.com", "password": "demo123"}, timeout=30)
    assert r.status_code == 200, f"login failed: {r.text}"
    data = r.json()
    STATE["token"] = data["token"]
    STATE["user"] = data["user"]
    return {"Authorization": f"Bearer {data['token']}", "Content-Type": "application/json"}


# ---------- Seed ----------
class TestSeed:
    def test_seed_idempotent(self, session):
        r1 = session.post(f"{API}/seed", timeout=60)
        assert r1.status_code == 200
        d1 = r1.json()
        assert "obra_id" in d1
        r2 = session.post(f"{API}/seed", timeout=60)
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2.get("obra_id") == d1["obra_id"], "Seed should be idempotent"
        assert d2.get("already_seeded") is True


# ---------- Auth ----------
class TestAuth:
    def test_login_engenheiro(self, session):
        r = session.post(f"{API}/auth/login", json={"email": "engenheiro@demo.com", "password": "demo123"}, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert "token" in d and "user" in d
        assert d["user"]["email"] == "engenheiro@demo.com"
        assert d["user"]["role"] == "engenheiro"
        assert d["user"].get("obra_id") is not None

    def test_login_estagiario(self, session):
        r = session.post(f"{API}/auth/login", json={"email": "estagiario@demo.com", "password": "demo123"}, timeout=30)
        assert r.status_code == 200
        assert r.json()["user"]["role"] == "estagiario"

    def test_login_invalid(self, session):
        r = session.post(f"{API}/auth/login", json={"email": "engenheiro@demo.com", "password": "wrong"}, timeout=30)
        assert r.status_code == 401

    def test_register_new_user(self, session):
        email = f"test_{uuid.uuid4().hex[:8]}@demo.com"
        r = session.post(f"{API}/auth/register", json={
            "name": "Test User", "email": email, "password": "test1234", "role": "engenheiro"
        }, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "token" in d
        assert d["user"]["email"] == email
        # duplicate should fail
        r2 = session.post(f"{API}/auth/register", json={
            "name": "Dup", "email": email, "password": "x", "role": "engenheiro"
        }, timeout=30)
        assert r2.status_code == 400

    def test_me_endpoint(self, session, auth_headers):
        r = session.get(f"{API}/auth/me", headers=auth_headers, timeout=30)
        assert r.status_code == 200
        assert r.json()["email"] == "engenheiro@demo.com"

    def test_me_no_token(self, session):
        r = session.get(f"{API}/auth/me", timeout=30)
        # HTTPBearer returns 403 with auto_error, but code returns 401. Accept either.
        assert r.status_code in (401, 403)

    def test_dashboard_no_token(self, session):
        r = session.get(f"{API}/dashboard", timeout=30)
        assert r.status_code in (401, 403)


# ---------- Copilot ----------
class TestCopilot:
    def test_chat_and_history(self, session, auth_headers):
        sid = f"test-{uuid.uuid4().hex[:8]}"
        STATE["sid"] = sid
        r = session.post(f"{API}/copilot/chat", headers=auth_headers, json={
            "session_id": sid,
            "message": "Existe alguma não conformidade crítica aberta?"
        }, timeout=120)
        assert r.status_code == 200, r.text
        msg = r.json().get("message", "")
        assert isinstance(msg, str) and len(msg) > 10
        # Check for PT-BR content - AI should reference the critical NC (guarda-corpo)
        low = msg.lower()
        # accept any Portuguese words + reference to context
        assert any(k in low for k in ["não", "nao", "conformidade", "crítica", "critica", "guarda", "obra"]), f"Response not PT/context: {msg[:200]}"

        # history
        r2 = session.get(f"{API}/copilot/history/{sid}", headers=auth_headers, timeout=30)
        assert r2.status_code == 200
        msgs = r2.json()["messages"]
        assert len(msgs) >= 2
        roles = [m["role"] for m in msgs]
        assert "user" in roles and "assistant" in roles


# ---------- RDO ----------
class TestRDO:
    def test_rdo_create_and_list(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/rdo", headers=auth_headers, json={
            "obra_id": obra_id, "text": "TEST_RDO Concretagem executada",
            "weather": "ensolarado", "workers_count": 10
        }, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["text"].startswith("TEST_RDO")
        assert d["obra_id"] == obra_id
        STATE["rdo_id"] = d["id"]

        r2 = session.get(f"{API}/rdo", headers=auth_headers, timeout=30)
        assert r2.status_code == 200
        items = r2.json()["items"]
        assert any(it["id"] == d["id"] for it in items)


# ---------- Checklists ----------
class TestChecklists:
    def test_predefined_alvenaria(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/checklists/generate", headers=auth_headers, json={
            "service_type": "alvenaria", "obra_id": obra_id
        }, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert len(d["items"]) == 6, f"Expected 6 items, got {len(d['items'])}"
        titles = [i["title"] for i in d["items"]]
        assert "Prumo" in titles
        STATE["chk_id"] = d["id"]
        STATE["chk_item_id"] = d["items"][0]["id"]

    def test_custom_checklist_via_claude(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/checklists/generate", headers=auth_headers, json={
            "service_type": "pintura externa", "obra_id": obra_id
        }, timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["items"], list) and len(d["items"]) >= 1

    def test_update_item(self, session, auth_headers):
        cid = STATE["chk_id"]
        iid = STATE["chk_item_id"]
        r = session.post(f"{API}/checklists/{cid}/update-item", headers=auth_headers, json={
            "item_id": iid, "status": "ok", "note": "conferido"
        }, timeout=30)
        assert r.status_code == 200
        updated = r.json()
        # find updated item
        found = next(i for i in updated["items"] if i["id"] == iid)
        assert found["status"] == "ok"


# ---------- NC ----------
class TestNC:
    def test_create_list_resolve(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/nc", headers=auth_headers, json={
            "obra_id": obra_id, "title": "TEST_NC problema", "description": "desc",
            "severity": "alta", "location": "P5"
        }, timeout=30)
        assert r.status_code == 200
        nc_id = r.json()["id"]

        r2 = session.get(f"{API}/nc", headers=auth_headers, timeout=30)
        assert r2.status_code == 200
        assert any(x["id"] == nc_id for x in r2.json()["items"])

        r3 = session.post(f"{API}/nc/{nc_id}/resolve", headers=auth_headers, timeout=30)
        assert r3.status_code == 200

        r4 = session.get(f"{API}/nc", headers=auth_headers, timeout=30)
        found = next(x for x in r4.json()["items"] if x["id"] == nc_id)
        assert found["status"] == "resolvido"


# ---------- EPIs ----------
class TestEPIs:
    def test_create_and_list_with_alerts(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/epis", headers=auth_headers, json={
            "obra_id": obra_id, "worker_name": "TEST_João", "worker_company": "TEST",
            "worker_role": "Pedreiro", "epi_type": "Capacete",
            "delivery_date": "2026-01-01", "expiry_days": 10
        }, timeout=30)
        assert r.status_code == 200

        r2 = session.get(f"{API}/epis", headers=auth_headers, timeout=30)
        assert r2.status_code == 200
        items = r2.json()["items"]
        assert len(items) > 0
        for it in items:
            assert "days_to_expiry" in it and "alert" in it


# ---------- Quality ----------
class TestQuality:
    def test_create_and_list(self, session, auth_headers):
        obra_id = STATE["obra_id"]
        r = session.post(f"{API}/quality", headers=auth_headers, json={
            "obra_id": obra_id, "type": "FVS", "service": "TEST_Alvenaria",
            "location": "Pav 5", "result": "aprovado", "notes": "ok"
        }, timeout=30)
        assert r.status_code == 200
        assert r.json()["type"] == "FVS"

        r2 = session.get(f"{API}/quality", headers=auth_headers, timeout=30)
        assert r2.status_code == 200
        assert len(r2.json()["items"]) > 0


# ---------- Dashboard & Alerts ----------
class TestDashboard:
    def test_dashboard(self, session, auth_headers):
        r = session.get(f"{API}/dashboard", headers=auth_headers, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["obra"] is not None
        kpis = d["kpis"]
        for k in ["progress", "nc_open", "nc_critical", "epi_alerts", "quality_rate"]:
            assert k in kpis, f"Missing KPI {k}"
        assert kpis["nc_open"] >= 0
        assert kpis["nc_critical"] >= 1  # seed created 1 critical

    def test_alerts(self, session, auth_headers):
        r = session.get(f"{API}/alerts", headers=auth_headers, timeout=30)
        assert r.status_code == 200
        items = r.json()["items"]
        assert isinstance(items, list)
        # Should contain at least the seeded critical NC
        types = [a["type"] for a in items]
        assert "nc" in types
