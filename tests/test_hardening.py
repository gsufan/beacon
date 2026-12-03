"""Edge cases: the Hub down, code in answers for roles without code, password guessing and oversized questions."""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import core.api as api  # noqa: E402
from core import instance, team  # noqa: E402
from core.engine import prompting  # noqa: E402
from hub.app import LOGIN_MAX_FAILURES, Hub, create_app  # noqa: E402
from hub.security import load_or_create_key, public_key_text, sign_token  # noqa: E402

HUB = "http://hub.test"


@pytest.fixture
def hub_key(tmp_path, monkeypatch):
    key = load_or_create_key(tmp_path / "k.pem")
    settings = team.HubSettings(HUB, public_key_text(key))
    monkeypatch.setattr(team, "hub_settings", lambda: settings)
    monkeypatch.setattr(team, "hub_url", lambda: HUB)
    monkeypatch.setattr(team, "report", lambda *a: None)
    monkeypatch.setattr(team, "_hub_down_since", None)
    monkeypatch.setattr(api, "list_projects", lambda: [])
    return key


def _headers(key, expired_ago=0):
    exp = int(time.time()) + (600 if not expired_ago else -expired_ago)
    session = sign_token(key, {"typ": "session", "sub": 5, "org": 1, "name": "Diego", "admin": True, "roles": {}, "exp": exp})
    lic = sign_token(key, {"typ": "license", "org": 1, "plan": "trial", "seats": 5, "exp": int(time.time()) + 86400})
    return {"Authorization": f"Bearer {session}", "X-Beacon-License": lic}


# --- The Hub down ---

def test_an_expired_session_is_accepted_only_while_the_hub_is_down(hub_key):
    client = TestClient(api.app)
    expired = _headers(hub_key, expired_ago=30 * 60)
    assert client.get("/projects", headers=expired).status_code == 401
    team.mark_hub(False)
    assert team.hub_offline()
    assert client.get("/projects", headers=expired).status_code == 200
    # Never beyond the offline grace, and never again once the Hub answers.
    too_old = _headers(hub_key, expired_ago=team.OFFLINE_GRACE + 60)
    assert client.get("/projects", headers=too_old).status_code == 401
    team.mark_hub(True)
    assert client.get("/projects", headers=expired).status_code == 401


def test_the_hub_proxy_reports_an_unreachable_hub(hub_key, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    real = httpx.AsyncClient
    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(refuse), **kw))
    res = TestClient(api.app).post("/hub/auth/refresh", headers=_headers(hub_key))
    assert res.status_code == 503 and res.json()["hub_offline"] is True
    assert team.hub_offline()

    monkeypatch.setattr(api.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"ok": 1})), **kw))
    assert TestClient(api.app).post("/hub/auth/refresh", headers=_headers(hub_key)).status_code == 200
    assert not team.hub_offline()


def test_a_failed_heartbeat_marks_the_hub_down(monkeypatch):
    monkeypatch.setattr(team, "_hub_down_since", None)
    monkeypatch.setattr(instance, "credentials", lambda: {"id": "i", "secret": "s"})

    def refuse(*a, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(instance.httpx, "post", refuse)
    with pytest.raises(httpx.ConnectError):
        instance.heartbeat(HUB, "key")
    assert team.hub_offline()


# --- No code for roles that do not see code ---

def test_strip_code_removes_blocks_lines_and_long_snippets():
    answer = ("El login revisa la clave.\n```python\ndef login(user):\n    return check(user)\n```\nLuego crea la sesión.\n"
              "def other():\n    pass\nimport os\nTambién usa `Session.request`. "
              "`resp = self.session.request(method, url, headers=headers, timeout=10)`")
    out = prompting.strip_code(answer, "es")
    assert "def login" not in out and "def other" not in out and "import os" not in out and "self.session.request(" not in out
    assert "El login revisa la clave." in out and "Luego crea la sesión." in out and "`Session.request`" in out
    assert prompting.CODE_OMITTED["es"] in out
    assert prompting.strip_code("```js\nconst a = 1;", "en") == prompting.CODE_OMITTED["en"]  # an unclosed block too
    assert prompting.strip_code("Sin código aquí.") == "Sin código aquí."
    # Two short names far apart stay: the prose between them is not a snippet.
    prose = "Está en `requests/sessions.py` y usa el método " + "x" * 80 + " `send` para enviar."
    assert prompting.strip_code(prose) == prose


def test_support_never_receives_code_in_the_answer(hub_key, monkeypatch):
    class FakeEngine:
        collection = SimpleNamespace(count=lambda: 10)

        def ask(self, question, top_k=5, language="es", plain=False):
            return SimpleNamespace(to_dict=lambda: {"answer": "Así:\n```python\nprint('x')\n```", "sources": []})

    monkeypatch.setattr(api, "_get_engine", lambda pid: FakeEngine())
    monkeypatch.setattr(api, "_hub_public_key", lambda: None)
    session = sign_token(hub_key, {"typ": "session", "sub": 6, "org": 1, "name": "Sofía", "admin": False,
                                   "roles": {"api": "support"}, "exp": int(time.time()) + 600})
    headers = {**_headers(hub_key), "Authorization": f"Bearer {session}"}
    res = TestClient(api.app).post("/projects/api/query", json={"question": "muéstrame el código"}, headers=headers)
    assert res.status_code == 200 and "print(" not in res.json()["answer"]
    dev = TestClient(api.app).post("/projects/api/query", json={"question": "muéstrame el código"}, headers=_headers(hub_key))
    assert "print('x')" in dev.json()["answer"]  # roles that see code get it untouched


# --- Oversized questions ---

def test_a_question_longer_than_the_limit_is_rejected(monkeypatch):
    monkeypatch.setattr(team, "hub_settings", lambda: None)
    monkeypatch.setattr(api, "_get_engine", lambda pid: pytest.fail("must not reach the engine"))
    res = TestClient(api.app).post("/projects/api/query", json={"question": "x" * (api.QUESTION_MAX + 1)})
    assert res.status_code == 422


# --- Password guessing ---

def test_repeated_failed_sign_ins_lock_the_account_for_a_while(tmp_path):
    hub = Hub(tmp_path)
    client = TestClient(create_app(hub))
    assert client.post("/signup", json={"org_name": "Acme", "name": "Admin", "email": "admin@acme.cl",
                                        "password": "secreta123"}).status_code == 201
    good = {"email": "admin@acme.cl", "password": "secreta123"}
    bad = {**good, "password": "otraclave1"}
    for _ in range(LOGIN_MAX_FAILURES):
        assert client.post("/auth/login", json=bad).status_code == 401
    locked = client.post("/auth/login", json=good)  # even the right password waits
    assert locked.status_code == 429 and "Espera" in locked.json()["detail"]
    actions = [r["action"] for r in hub.db.query("SELECT action FROM audit")]
    assert "inicio de sesión bloqueado" in actions
    # Another account is not affected, and an unknown email is throttled the same way (no account enumeration).
    for _ in range(LOGIN_MAX_FAILURES):
        client.post("/auth/login", json={"email": "nadie@acme.cl", "password": "otraclave1"})
    assert client.post("/auth/login", json={"email": "nadie@acme.cl", "password": "otraclave1"}).status_code == 429


def test_a_successful_sign_in_resets_the_count(tmp_path):
    client = TestClient(create_app(Hub(tmp_path)))
    client.post("/signup", json={"org_name": "Acme", "name": "Admin", "email": "admin@acme.cl", "password": "secreta123"})
    good = {"email": "admin@acme.cl", "password": "secreta123"}
    for _ in range(LOGIN_MAX_FAILURES - 1):
        client.post("/auth/login", json={**good, "password": "otraclave1"})
    assert client.post("/auth/login", json=good).status_code == 200
    for _ in range(LOGIN_MAX_FAILURES - 1):
        assert client.post("/auth/login", json={**good, "password": "otraclave1"}).status_code == 401
    assert client.post("/auth/login", json=good).status_code == 200
