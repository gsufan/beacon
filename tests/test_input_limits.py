"""Limits of what people type: duplicates, blanks, lengths and formats, with messages in Spanish that name the field."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import git  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import core.api as api  # noqa: E402
from core import config, services, team  # noqa: E402
from hub import validation  # noqa: E402
from hub.app import Hub, create_app  # noqa: E402


@pytest.fixture
def hub(tmp_path):
    client = TestClient(create_app(Hub(tmp_path)))
    res = client.post("/signup", json={"org_name": "Acme", "name": "Admin", "email": "admin@acme.cl", "password": "secreta123"})
    client.admin = {"Authorization": f"Bearer {res.json()['session']}"}
    return client


def test_two_active_computers_cannot_share_a_name(hub):
    first = hub.post("/instances", json={"name": "Computadora del equipo"}, headers=hub.admin)
    assert first.status_code == 201
    # The same name with other case or extra spaces is the same name.
    dup = hub.post("/instances", json={"name": "  computadora   DEL equipo "}, headers=hub.admin)
    assert dup.status_code == 409 and "Ya hay una computadora activa llamada" in dup.json()["detail"]
    assert hub.post("/instances", json={"name": "Computadora del equipo (sala 2)"}, headers=hub.admin).status_code == 201
    # A revoked computer frees its name.
    hub.post(f"/instances/{first.json()['instance_id']}/revoke", headers=hub.admin)
    assert hub.post("/instances", json={"name": "Computadora del equipo"}, headers=hub.admin).status_code == 201


def test_computer_names_have_limits_explained_in_spanish(hub):
    blank = hub.post("/instances", json={"name": "   "}, headers=hub.admin)
    assert blank.status_code == 422 and blank.json()["detail"] == "El nombre debe tener al menos 2 caracteres."
    long = hub.post("/instances", json={"name": "x" * 61}, headers=hub.admin)
    assert long.json()["detail"] == "El nombre admite hasta 60 caracteres."


def test_an_email_gets_one_pending_invitation(hub):
    assert hub.post("/invitations", json={"email": "Diego@Acme.cl "}, headers=hub.admin).status_code in (200, 201)
    again = hub.post("/invitations", json={"email": "diego@acme.cl"}, headers=hub.admin)
    assert again.status_code == 409 and "invitación pendiente" in again.json()["detail"]
    assert hub.post("/invitations", json={"email": "admin@acme.cl"}, headers=hub.admin).status_code == 409  # already a member


def test_project_ids_follow_beacon_local_and_names_do_not_repeat(hub):
    assert hub.post("/projects", json={"id": "-api", "name": "API"}, headers=hub.admin).status_code == 400
    assert hub.post("/projects", json={"id": "api", "name": "API"}, headers=hub.admin).status_code == 201
    dup = hub.post("/projects", json={"id": "api2", "name": " api "}, headers=hub.admin)
    assert dup.status_code == 409 and "Ya hay un proyecto llamado «API»" in dup.json()["detail"]


def test_accounts_have_bounded_fields(hub):
    res = hub.post("/signup", json={"org_name": "Beta", "name": "Ana", "email": "ana@beta.cl", "password": "x" * 129})
    assert res.status_code == 422 and res.json()["detail"] == "La contraseña admite hasta 128 caracteres."
    short = hub.post("/signup", json={"org_name": "B", "name": "Ana", "email": "ana@beta.cl", "password": "corta"})
    assert "El nombre de la organización debe tener al menos 2 caracteres." in short.json()["detail"]
    assert "La contraseña debe tener al menos 8 caracteres." in short.json()["detail"]
    me = hub.get("/me", headers=hub.admin).json()["user"]
    bad = hub.patch(f"/users/{me['sub']}", json={"github_login": "no válido!"}, headers=hub.admin)
    assert bad.status_code == 422 and "solo letras, números y guiones" in bad.json()["detail"]
    assert hub.patch(f"/users/{me['sub']}", json={"github_login": "ana-rojas"}, headers=hub.admin).status_code == 200
    assert hub.patch(f"/users/{me['sub']}", json={"github_login": ""}, headers=hub.admin).status_code == 200  # clearing it


def test_validation_messages_name_the_field_and_the_limit():
    assert validation.message({"type": "missing", "loc": ("body", "question")}) == "Falta la pregunta."
    assert validation.message({"type": "string_too_short", "loc": ("body", "title"), "ctx": {"min_length": 3}}) == \
        "El título debe tener al menos 3 caracteres."
    assert validation.message({"type": "too_long", "loc": ("body", "files"), "ctx": {"max_length": 20}}) == \
        "La lista de archivos admite como máximo 20 elementos."
    assert validation.message({"type": "greater_than_equal", "loc": ("body", "seats"), "ctx": {"ge": 1}}) == \
        "La cantidad de cupos debe ser al menos 1."
    assert validation.message({"type": "string_too_short", "loc": ("body", "nuevo"), "ctx": {"min_length": 1}}) == \
        "El campo «nuevo» no puede quedar en blanco."


# --- Beacon Local ---

@pytest.fixture
def local(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("projects: []\n", encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_PATH", cfg)
    monkeypatch.setattr(services, "load_config", lambda: config.load_config(cfg))
    monkeypatch.setattr(services, "add_project", lambda entry: config.add_project(entry, cfg))
    monkeypatch.setattr(services, "ensure_project_dirs", lambda pid: None)
    monkeypatch.setattr(team, "hub_settings", lambda: None)
    repo = tmp_path / "repo"
    repo.mkdir()
    git.Repo.init(repo)
    return TestClient(api.app), str(repo), tmp_path


def test_local_projects_cannot_repeat_the_name_or_the_folder(local):
    client, repo, tmp_path = local
    ok = client.post("/projects", json={"id": "api", "name": "API", "source_type": "local", "repo_path": repo})
    assert ok.status_code in (200, 201), ok.text
    same_name = client.post("/projects", json={"id": "api2", "name": "api", "source_type": "local", "repo_path": repo})
    assert same_name.status_code == 409 and "Ya hay un proyecto llamado" in same_name.json()["detail"]
    same_repo = client.post("/projects", json={"id": "api2", "name": "Otra API", "source_type": "local", "repo_path": repo + "/"})
    assert same_repo.status_code == 409 and "Esa carpeta ya está registrada como 'api'" in same_repo.json()["detail"]


def test_local_validation_messages_are_in_spanish(local):
    client, repo, _ = local
    res = client.post("/projects", json={"id": "web", "name": "x", "source_type": "local", "repo_path": repo})
    assert res.status_code == 422 and res.json()["detail"] == "El nombre debe tener al menos 2 caracteres."
    res = client.post("/projects/web/query", json={"question": "a"})
    assert res.json()["detail"] == "La pregunta debe tener al menos 3 caracteres."


# --- Requests at the same time ---

def test_a_check_and_its_write_happen_as_one_step(tmp_path):
    """Without the transaction, both threads would see no row and insert one each."""
    import threading
    import time as _time
    from hub.db import Database
    db = Database(tmp_path / "hub.db")
    db.execute("INSERT INTO orgs (name, plan, seats, period_end, created) VALUES ('A', 'trial', 5, 0, 0)")

    def register():
        with db.transaction():
            if not db.one("SELECT id FROM instances WHERE name = 'Servidor'"):
                _time.sleep(0.05)  # the other thread tries in between
                db.execute("INSERT INTO instances (id, org_id, name, secret_hash, created) VALUES (?, 1, 'Servidor', 'x', 0)",
                           (threading.current_thread().name,))

    threads = [threading.Thread(target=register, name=f"t{i}") for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert db.one("SELECT COUNT(*) AS n FROM instances")["n"] == 1


def test_a_failed_check_leaves_nothing_half_written(tmp_path):
    from hub.db import Database
    db = Database(tmp_path / "hub.db")
    with pytest.raises(RuntimeError):
        with db.transaction():
            db.execute("INSERT INTO orgs (name, plan, seats, period_end, created) VALUES ('A', 'trial', 5, 0, 0)")
            raise RuntimeError("check failed")
    assert db.one("SELECT COUNT(*) AS n FROM orgs")["n"] == 0
    db.execute("INSERT INTO orgs (name, plan, seats, period_end, created) VALUES ('B', 'trial', 5, 0, 0)")  # still usable
    assert db.one("SELECT COUNT(*) AS n FROM orgs")["n"] == 1


def test_simultaneous_registrations_with_the_same_name_leave_one_computer(hub):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: hub.post("/instances", json={"name": "Servidor"}, headers=hub.admin).status_code, range(6)))
    assert sorted(codes) == [201] + [409] * 5


def test_an_invitation_is_accepted_once(hub):
    from concurrent.futures import ThreadPoolExecutor
    code = hub.post("/invitations", json={"email": "ana@acme.cl"}, headers=hub.admin).json()["code"]
    body = {"code": code, "name": "Ana", "password": "secreta123"}
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: hub.post("/invitations/accept", json=body).status_code, range(4)))
    assert codes.count(201) == 1 and all(c in (201, 404, 409) for c in codes)


def test_names_with_accents_compare_without_case(hub):
    assert hub.post("/instances", json={"name": "Computadora Ñuñoa"}, headers=hub.admin).status_code == 201
    assert hub.post("/instances", json={"name": "COMPUTADORA  ñuñoa"}, headers=hub.admin).status_code == 409
    assert hub.post("/projects", json={"id": "pagos", "name": "Módulo de Pagos"}, headers=hub.admin).status_code == 201
    assert hub.post("/projects", json={"id": "pagos2", "name": "módulo  de pagos"}, headers=hub.admin).status_code == 409


def test_the_organization_always_keeps_an_administrator(hub):
    me = hub.get("/me", headers=hub.admin).json()["user"]["sub"]
    res = hub.patch(f"/users/{me}", json={"is_admin": False}, headers=hub.admin)
    assert res.status_code == 400 and "No puedes quitarte" in res.json()["detail"]
    assert hub.patch(f"/users/{me}", json={"active": False}, headers=hub.admin).status_code == 400
