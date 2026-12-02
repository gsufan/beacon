"""Beacon Hub: accounts, Scrum roles, licenses with a trial, audit and the GitHub connection."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from hub import roles as R  # noqa: E402
from hub.app import MAX_SEATS, Hub, create_app, monthly_total, plan_for  # noqa: E402
from hub.github import GitHubClient, issue_refs, normalize_repo  # noqa: E402
from hub.security import InvalidTokenError, hash_password, verify_password, verify_token  # noqa: E402


def _fake_github(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/repos/acme/api/issues":
        issues = [
            {"number": 7, "title": "Login falla con tildes", "body": "Al ingresar «José»...", "state": "open",
             "html_url": "https://github.com/acme/api/issues/7", "user": {"login": "ana"},
             "assignees": [{"login": "ana"}], "labels": [{"name": "bug"}], "updated_at": "2026-11-25T10:00:00Z", "comments": 1},
            {"number": 8, "title": "Un PR", "pull_request": {}, "state": "open", "html_url": "x", "user": {"login": "b"}},
        ]
        if request.url.params.get("assignee") == "luis":
            issues = []
        return httpx.Response(200, json=issues)
    if path == "/repos/acme/api/issues/7":
        return httpx.Response(200, json={"number": 7, "title": "Login falla con tildes", "body": "Al ingresar «José»...",
                                         "state": "open", "html_url": "u", "user": {"login": "ana"}, "assignees": [], "labels": []})
    if path == "/repos/acme/api/commits":
        return httpx.Response(200, json=[{"sha": "abcdef1234", "html_url": "c",
                                          "commit": {"message": "fix: normaliza tildes (#7)\n\ndetalle",
                                                     "author": {"name": "Ana", "date": "2026-11-25T09:00:00Z"}},
                                          "author": {"login": "ana"}}])
    if path == "/search/commits":
        SEARCHES.append(request.url.params["q"])
        if "Ana Pérez" in request.url.params["q"]:
            return httpx.Response(200, json={"items": [{"commit": {"author": {"name": "Ana Pérez"}}, "author": {"login": "ana"}}]})
        if "Límite" in request.url.params["q"]:
            return httpx.Response(403, json={"message": "rate limit"})
        return httpx.Response(200, json={"items": []})
    return httpx.Response(404, json={})


SEARCHES: list = []


@pytest.fixture
def client(tmp_path):
    hub = Hub(tmp_path, github_factory=lambda token: GitHubClient(token, transport=httpx.MockTransport(_fake_github)))
    c = TestClient(create_app(hub))
    c.hub = hub
    return c


def _auth(res) -> dict:
    return {"Authorization": f"Bearer {res.json()['session']}"}


def _signup(client, email="admin@acme.cl"):
    res = client.post("/signup", json={"org_name": "Acme", "name": "Admin", "email": email, "password": "secreta123"})
    assert res.status_code == 201, res.text
    return res


def _invite(client, admin_headers, email, name):
    code = client.post("/invitations", json={"email": email}, headers=admin_headers).json()["code"]
    res = client.post("/invitations/accept", json={"code": code, "name": name, "password": "secreta123"})
    assert res.status_code == 201, res.text
    return res


def test_passwords_are_hashed_and_verified():
    stored = hash_password("una clave")
    assert "una clave" not in stored
    assert verify_password("una clave", stored) and not verify_password("otra", stored)


def test_signup_creates_an_admin_with_a_30_day_trial_and_a_leased_license(client):
    res = _signup(client)
    body = res.json()
    assert body["user"]["admin"] is True
    lic = verify_token(body["public_key"], body["license"], "license")
    assert lic["plan"] == "trial" and lic["seats"] == 5
    # The license is leased: one week at most, even though the trial lasts 30 days (it is renewed while active).
    assert 6 * 86400 < lic["exp"] - time.time() <= 7 * 86400
    assert client.get("/org", headers={"Authorization": f"Bearer {body['session']}"}).json()["days_left"] >= 29
    with pytest.raises(InvalidTokenError):  # a license is not a session
        verify_token(body["public_key"], body["license"], "session")


def test_login_rejects_a_wrong_password_and_duplicate_emails(client):
    _signup(client)
    assert client.post("/auth/login", json={"email": "admin@acme.cl", "password": "mala"}).status_code == 401
    assert client.post("/auth/login", json={"email": "ADMIN@acme.cl", "password": "secreta123"}).status_code == 200
    assert client.post("/signup", json={"org_name": "Otra", "name": "Xi", "email": "admin@acme.cl", "password": "secreta123"}).status_code == 409


def test_a_tampered_session_is_rejected(client):
    token = _signup(client).json()["session"]
    body, sig = token.split(".")
    assert client.get("/me", headers={"Authorization": f"Bearer {body}x.{sig}"}).status_code == 401


def test_paid_seats_are_limited_and_collaborators_are_free(client):
    admin = _auth(_signup(client))
    client.post("/projects", json={"id": "api", "name": "API"}, headers=admin)
    client.post("/projects", json={"id": "web", "name": "Web"}, headers=admin)
    ids = [_invite(client, admin, f"p{i}@acme.cl", f"Persona {i}").json()["user"]["sub"] for i in range(8)]
    put = lambda uid, role, project="api": client.put(f"/projects/{project}/members/{uid}", json={"role": role}, headers=admin)
    usage = lambda: tuple(client.get("/org", headers=admin).json()[k] for k in ("seats_used", "free_users"))
    assert usage() == (1, 8)  # people without a role are not billed
    assert all(put(uid, role).status_code == 200 for uid, role in zip(ids, ["developer", "qa", "tech_lead", "product_owner"]))
    assert usage() == (5, 4)  # the trial's five paid seats are taken (the administrator has one)
    assert put(ids[4], "developer").status_code == 402
    assert [put(uid, role).status_code for uid, role in zip(ids[4:7], ["support", "product", "observer"])] == [200] * 3
    assert usage() == (5, 4)
    assert put(ids[4], "developer", "web").status_code == 402  # one role with code is enough to need a seat
    assert put(ids[0], "qa").status_code == 200  # someone who already has a seat may change role
    assert client.patch(f"/users/{ids[7]}", json={"is_admin": True}, headers=admin).status_code == 402
    assert {u["id"] for u in client.get("/users", headers=admin).json()["users"] if not u["paid"]} == set(ids[4:])
    assert put(ids[0], "support").status_code == 200 and usage() == (4, 5)  # becoming a collaborator frees the seat
    assert put(ids[4], "developer").status_code == 200
    assert client.post("/invitations/accept", json={"code": "inventado", "name": "Xi", "password": "secreta123"}).status_code == 404


def test_a_reactivated_administrator_needs_a_seat(client):
    admin = _auth(_signup(client))
    uid = _invite(client, admin, "otra@acme.cl", "Otra Admin").json()["user"]["sub"]
    assert client.patch(f"/users/{uid}", json={"is_admin": True}, headers=admin).status_code == 200
    assert client.post("/org/plan", json={"seats": 1}, headers=admin).status_code == 409
    client.patch(f"/users/{uid}", json={"active": False}, headers=admin)
    assert client.post("/org/plan", json={"seats": 1}, headers=admin).status_code == 200
    assert client.patch(f"/users/{uid}", json={"active": True}, headers=admin).status_code == 402


def test_scrum_roles_decide_what_each_person_can_do(client):
    admin = _auth(_signup(client))
    po = _invite(client, admin, "po@acme.cl", "Paula PO")
    dev = _invite(client, admin, "dev@acme.cl", "Diego Dev")
    po_id, dev_id = po.json()["user"]["sub"], dev.json()["user"]["sub"]
    assert client.post("/projects", json={"id": "api", "name": "API", "github_repo": "https://github.com/acme/api"}, headers=admin).json()["github_repo"] == "acme/api"
    assert client.put(f"/projects/api/members/{po_id}", json={"role": "product_owner"}, headers=admin).status_code == 200
    po_h = _auth(client.post("/auth/login", json={"email": "po@acme.cl", "password": "secreta123"}))
    # Role tags are assigned by the administrator, who contracts the seats; not by the Product Owner nor a developer.
    assert client.put(f"/projects/api/members/{dev_id}", json={"role": "developer"}, headers=po_h).status_code == 403
    assert client.put(f"/projects/api/members/{dev_id}", json={"role": "developer"}, headers=admin).status_code == 200
    dev_h = _auth(client.post("/auth/login", json={"email": "dev@acme.cl", "password": "secreta123"}))
    assert client.put(f"/projects/api/members/{po_id}", json={"role": "developer"}, headers=dev_h).status_code == 403
    # Only the administrator creates or deletes projects.
    assert client.post("/projects", json={"id": "otro", "name": "Otro"}, headers=po_h).status_code == 403
    assert client.delete("/projects/api", headers=dev_h).status_code == 403
    # The developer sees the project with their role, not the emails of the team.
    projects = client.get("/projects", headers=dev_h).json()["projects"]
    assert [(p["id"], p["role"]) for p in projects] == [("api", "developer")]
    assert all("email" not in u for u in client.get("/users", headers=dev_h).json()["users"])
    # A role change reaches the session with /auth/refresh, without logging in again.
    client.put(f"/projects/api/members/{dev_id}", json={"role": "scrum_master"}, headers=admin)
    assert client.post("/auth/refresh", headers=dev_h).json()["user"]["roles"] == {"api": ["scrum_master"]}


def test_roles_are_tags_that_add_up(client):
    admin = _auth(_signup(client))
    lead = _invite(client, admin, "lead@acme.cl", "Lucía Lead")
    lead_id = lead.json()["user"]["sub"]
    client.post("/projects", json={"id": "api", "name": "API"}, headers=admin)
    # A tech lead who also programs holds both roles in the same project.
    res = client.put(f"/projects/api/members/{lead_id}", json={"roles": ["developer", "tech_lead"]}, headers=admin)
    assert res.status_code == 200
    lead_h = _auth(client.post("/auth/login", json={"email": "lead@acme.cl", "password": "secreta123"}))
    me = client.post("/auth/refresh", headers=lead_h).json()["user"]
    assert me["roles"] == {"api": ["tech_lead", "developer"]}
    assert R.can(me, R.VERIFY, "api") and R.can(me, R.CODE, "api") and not R.can(me, R.MANAGE_MEMBERS, "api")
    member = client.get("/projects", headers=admin).json()["projects"][0]["members"][0]
    assert member["roles"] == ["tech_lead", "developer"]
    # Support plus developer needs a seat; collaborator tags alone do not.
    assert R.needs_seat(["support", "developer"]) and not R.needs_seat(["support", "observer"])
    assert R.is_collaborator(["support", "product"]) and not R.is_collaborator(["support", "qa"])
    assert client.put(f"/projects/api/members/{lead_id}", json={"roles": []}, headers=admin).status_code == 400
    assert client.put(f"/projects/api/members/{lead_id}", json={"roles": ["developer", "jefe"]}, headers=admin).status_code == 400


def test_permission_matrix():
    dev = {"roles": {"api": R.DEVELOPER}}
    sm = {"roles": {"api": R.SCRUM_MASTER}}
    assert R.can(dev, R.ASK, "api") and not R.can(dev, R.SYNC, "api")
    assert R.can(sm, R.SYNC, "api") and not R.can(sm, R.MANAGE_MEMBERS, "api")
    assert not R.can(dev, R.ASK, "otro")
    assert R.can({"admin": True}, R.MANAGE_MEMBERS, "cualquiera")
    assert not R.can(dev, R.ASK)  # actions outside a project are for the administrator
    assert R.can({"roles": {"api": "developer,tech_lead"}}, R.VERIFY, "api")  # stored as comma-separated text
    assert R.can({"roles": {"api": [R.DEVELOPER, R.TECH_LEAD]}}, R.VERIFY, "api")


def test_audit_records_who_did_what_and_hides_it_from_developers(client):
    admin = _auth(_signup(client))
    dev = _invite(client, admin, "dev@acme.cl", "Diego Dev")
    client.post("/projects", json={"id": "api", "name": "API"}, headers=admin)
    client.put(f"/projects/api/members/{dev.json()['user']['sub']}", json={"role": "developer"}, headers=admin)
    dev_h = _auth(client.post("/auth/login", json={"email": "dev@acme.cl", "password": "secreta123"}))
    assert client.post("/audit", json={"project_id": "api", "action": "consulta"}, headers=dev_h).status_code == 201
    events = client.get("/audit?project_id=api", headers=admin).json()["events"]
    assert events[0]["action"] == "consulta" and events[0]["user_name"] == "Diego Dev" and events[0]["source"] == "local"
    assert client.get("/audit?project_id=api", headers=dev_h).status_code == 403


def test_contracting_seats_decides_the_plan_and_the_period(client):
    admin = _auth(_signup(client))
    assert client.get("/org", headers=admin).json()["monthly_total"] == 0  # the trial is free
    assert [client.post("/org/plan", json={"seats": n}, headers=admin).status_code for n in (0, MAX_SEATS + 1)] == [422, 422]
    res = client.post("/org/plan", json={"seats": 15}, headers=admin)
    lic = verify_token(res.json()["public_key"], res.json()["license"], "license")
    assert lic["plan"] == "crecimiento" and lic["seats"] == 15
    first = client.get("/org", headers=admin).json()
    assert (first["plan_label"], first["monthly_total"], first["expired"]) == ("Crecimiento", 210000, False)
    assert "15 cupos, $210.000 al mes" in client.get("/audit", headers=admin).json()["events"][0]["detail"]
    client.post("/org/plan", json={"seats": 41}, headers=admin)  # more seats: another plan, same end date
    changed = client.get("/org", headers=admin).json()
    assert (changed["plan"], changed["period_end"]) == ("empresa", first["period_end"])
    client.post("/org/plan", json={"seats": 41}, headers=admin)  # same seats: one more month
    assert client.get("/org", headers=admin).json()["period_end"] == first["period_end"] + 30 * 86400


def test_the_total_never_drops_as_a_team_grows():
    totals = [monthly_total(n) for n in range(1, MAX_SEATS + 1)]
    assert all(b > a for a, b in zip(totals, totals[1:]))
    assert [monthly_total(n) for n in (1, 5, 10, 11, 15, 39, 40, 41, 60)] == [
        15000, 75000, 150000, 162000, 210000, 498000, 510000, 519000, 690000]
    assert [plan_for(n) for n in (1, 10, 11, 40, 41, MAX_SEATS)] == ["equipo", "equipo", "crecimiento", "crecimiento", "empresa", "empresa"]


def test_github_issues_and_activity_are_metadata_of_the_linked_repository(client):
    admin = _auth(_signup(client))
    client.post("/projects", json={"id": "api", "name": "API"}, headers=admin)
    assert client.get("/projects/api/github/issues", headers=admin).status_code == 409  # no repository linked yet
    client.patch("/projects/api", json={"github_repo": "acme/api"}, headers=admin)
    issues = client.get("/projects/api/github/issues", headers=admin).json()["issues"]
    assert [i["number"] for i in issues] == [7]  # the pull request is left out
    assert client.get("/projects/api/github/issues?mine=true", headers=admin).json()["needs_github_login"] is True
    me = client.get("/me", headers=admin).json()["user"]["sub"]
    client.patch(f"/users/{me}", json={"github_login": "luis"}, headers=admin)
    assert client.get("/projects/api/github/issues?mine=true", headers=admin).json()["issues"] == []
    commit = client.get("/projects/api/github/activity", headers=admin).json()["commits"][0]
    assert commit["author"] == "ana" and commit["login"] == "ana" and commit["issues"] == [7] and commit["message"] == "fix: normaliza tildes (#7)"
    assert client.get("/projects/api/github/issues/7", headers=admin).json()["title"] == "Login falla con tildes"


def test_people_logins_come_from_commit_search_and_are_cached(client):
    admin = _auth(_signup(client))
    client.post("/projects", json={"id": "api", "name": "API", "github_repo": "acme/api"}, headers=admin)
    SEARCHES.clear()
    r = client.post("/projects/api/github/people", json={"names": ["Ana Pérez", "Nadie"]}, headers=admin).json()
    assert r["logins"] == {"Ana Pérez": "ana", "Nadie": None}
    client.post("/projects/api/github/people", json={"names": ["Ana Pérez"]}, headers=admin)
    assert len(SEARCHES) == 2  # the second request used the cache
    # if GitHub stops answering, the rest stays unresolved and is not cached as "no login"
    r = client.post("/projects/api/github/people", json={"names": ["Límite", "Otra"]}, headers=admin).json()
    assert r["logins"] == {}
    assert ("acme/api", "límite") not in client.hub.people_logins


def test_repository_names_and_issue_references():
    assert normalize_repo("https://github.com/acme/api.git") == "acme/api"
    with pytest.raises(ValueError):
        normalize_repo("no es un repo")
    assert issue_refs("fix #12 y #3, no a/b#9") == [3, 12]


def test_every_role_can_be_assigned_and_has_a_label(client):
    from hub import roles as R

    assert set(R.LABELS) == set(R.ROLES) and R.PLAIN_LANGUAGE <= set(R.ROLES)
    admin = _auth(_signup(client))
    uid = _invite(client, admin, "ana@acme.cl", "Ana").json()["user"]["sub"]
    client.post("/projects", json={"id": "api", "name": "API"}, headers=admin)
    for role in R.ROLES:
        assert client.put(f"/projects/api/members/{uid}", json={"role": role}, headers=admin).status_code == 200, role
    assert client.put(f"/projects/api/members/{uid}", json={"role": "jefe"}, headers=admin).status_code == 400


def test_hub_serves_the_site_and_portal_without_shadowing_the_api(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>sitio</h1>", encoding="utf-8")
    (web / "portal.html").write_text("<h1>portal</h1>", encoding="utf-8")
    c = TestClient(create_app(Hub(tmp_path / "data"), web))
    assert "sitio" in c.get("/").text
    assert "portal" in c.get("/portal.html").text
    assert c.get("/plans").json()["plans"]
    assert c.get("/org").status_code == 401


def test_admin_sets_the_beacon_local_address_shown_in_the_portal(client):
    admin = _auth(client.post("/signup", json={"org_name": "Acme", "name": "Ana", "email": "ana@acme.cl", "password": "secreto123"}))
    assert client.get("/org", headers=admin).json()["local_url"] is None
    assert client.put("/org/local-url", json={"url": "javascript:alert(1)"}, headers=admin).status_code == 400
    assert client.put("/org/local-url", json={"url": "http://beacon.acme.local:8000/"}, headers=admin).json() == {"local_url": "http://beacon.acme.local:8000"}
    assert client.get("/org", headers=admin).json()["local_url"] == "http://beacon.acme.local:8000"
