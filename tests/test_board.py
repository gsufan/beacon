"""Board in Beacon Hub: product backlog, sprint backlog and Kanban columns read from Jira or GitHub, and the sprint's
progress posted to Slack. Beacon reads the board and never moves cards."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from hub import board as B  # noqa: E402
from hub.app import Hub, create_app  # noqa: E402
from hub.github import GitHubClient  # noqa: E402
from hub.jira import JiraClient  # noqa: E402
from hub.slack import SlackClient  # noqa: E402

JIRA_SITE = "https://acme.atlassian.net"
WEBHOOK = "https://hooks.slack.com/services/T000/B000/XXXX"


def _jira_issue(key, title, category):
    return {"key": key, "fields": {"summary": title, "status": {"name": category, "statusCategory": {"key": category}},
                                   "assignee": None, "labels": []}}


def _gh_issue(number, title, state="open", labels=(), pr=False):
    raw = {"number": number, "title": title, "state": state, "html_url": f"https://github.com/acme/api/issues/{number}",
           "labels": [{"name": lb} for lb in labels], "assignees": []}
    if pr:
        raw["pull_request"] = {}
    return raw


class Tracker:
    def __init__(self, jira_type="scrum", milestones=True, sprints=True):
        self.requests, self.jira_type, self.milestones, self.sprints = [], jira_type, milestones, sprints

    def jira(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/rest/agile/1.0/board":
            assert request.url.params["projectKeyOrId"] == "BEAC"
            return httpx.Response(200, json={"values": [{"id": 3, "name": "Tablero BEAC", "type": self.jira_type}]})
        if path == "/rest/agile/1.0/board/3/sprint":
            if not self.sprints:
                return httpx.Response(400, json={"errorMessages": ["The board does not support sprints"]})
            return httpx.Response(200, json={"values": [{"id": 9, "name": "Sprint 7", "startDate": "2026-11-23T12:00:00Z",
                                                         "endDate": "2026-12-03T12:00:00Z", "goal": "Cerrar el informe"}]})
        if path == "/rest/agile/1.0/sprint/9/issue":
            return httpx.Response(200, json={"issues": [_jira_issue("BEAC-1", "Login", "done"),
                                                        _jira_issue("BEAC-2", "Exportar", "indeterminate"),
                                                        _jira_issue("BEAC-3", "Tablero", "new")]})
        if path == "/rest/agile/1.0/board/3/backlog":
            return httpx.Response(200, json={"issues": [_jira_issue("BEAC-8", "Modo oscuro", "new")]})
        if path == "/rest/agile/1.0/board/3/issue":
            return httpx.Response(200, json={"issues": [_jira_issue("BEAC-2", "Exportar", "indeterminate")]})
        return httpx.Response(404, json={})

    def github(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path, params = request.url.path, request.url.params
        if path == "/repos/acme/api/milestones":
            if not self.milestones:
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=[{"number": 4, "title": "Sprint 7", "due_on": "2026-12-03T08:00:00Z",
                                              "description": "Cerrar el informe", "html_url": "https://github.com/acme/api/milestone/4"}])
        if path == "/repos/acme/api/issues":
            if params.get("milestone") == "4":
                return httpx.Response(200, json=[_gh_issue(1, "Login", "closed"), _gh_issue(2, "Exportar", labels=["en curso"]),
                                                 _gh_issue(3, "Tablero"), _gh_issue(5, "PR", pr=True)])
            if params.get("milestone") == "none":
                return httpx.Response(200, json=[_gh_issue(8, "Modo oscuro")])
            return httpx.Response(200, json=[_gh_issue(2, "Exportar", labels=["In Progress"]), _gh_issue(3, "Tablero")])
        return httpx.Response(404, json={})


def _env(tmp_path, tracker):
    sent = []

    class SyncSlack(SlackClient):
        def send(self, text):
            sent.append(text)

    hub = Hub(tmp_path,
              github_factory=lambda token: GitHubClient(token, transport=httpx.MockTransport(tracker.github)),
              jira_factory=lambda site, email, token: JiraClient(site, email, token, transport=httpx.MockTransport(tracker.jira)),
              slack_factory=lambda webhook: SyncSlack(webhook))
    client = TestClient(create_app(hub))
    res = client.post("/signup", json={"org_name": "Acme", "name": "Ana Admin", "email": "ana@acme.cl", "password": "secreta123"})
    return client, {"Authorization": f"Bearer {res.json()['session']}"}, sent


def _member(client, admin, roles):
    code = client.post("/invitations", json={"email": "diego@acme.cl"}, headers=admin).json()["code"]
    res = client.post("/invitations/accept", json={"code": code, "name": "Diego Muñoz", "password": "secreta123"})
    client.put(f"/projects/api/members/{res.json()['user']['sub']}", json={"roles": roles}, headers=admin)
    login = client.post("/auth/login", json={"email": "diego@acme.cl", "password": "secreta123"})
    return {"Authorization": f"Bearer {login.json()['session']}"}


def test_jira_scrum_board_has_sprint_columns_and_backlog(tmp_path):
    client, admin, _ = _env(tmp_path, Tracker())
    client.put("/org/jira", json={"site": JIRA_SITE, "email": "bot@acme.cl", "token": "tok"}, headers=admin)
    client.post("/projects", json={"id": "api", "name": "API", "jira_project": "BEAC"}, headers=admin)
    dev = _member(client, admin, ["developer"])
    board = client.get("/projects/api/board", headers=dev).json()
    assert board["source"] == "jira" and board["sprint"]["name"] == "Sprint 7" and board["sprint"]["goal"] == "Cerrar el informe"
    assert {c: [i["ref"] for i in board["columns"][c]] for c in B.COLUMNS} == {"todo": ["BEAC-3"], "doing": ["BEAC-2"], "done": ["BEAC-1"]}
    assert [i["ref"] for i in board["backlog"]] == ["BEAC-8"]
    assert board["summary"]["progress"] == 33 and board["summary"]["backlog"] == 1


def test_jira_kanban_board_has_no_sprint(tmp_path):
    client, admin, _ = _env(tmp_path, Tracker(jira_type="kanban"))
    client.put("/org/jira", json={"site": JIRA_SITE, "email": "bot@acme.cl", "token": "tok"}, headers=admin)
    client.post("/projects", json={"id": "api", "name": "API", "jira_project": "BEAC"}, headers=admin)
    board = client.get("/projects/api/board", headers=admin).json()
    assert board["sprint"] is None and board["type"] == "kanban" and [i["ref"] for i in board["columns"]["doing"]] == ["BEAC-2"]


def test_jira_team_managed_board_uses_its_sprints(tmp_path):
    client, admin, _ = _env(tmp_path, Tracker(jira_type="simple"))
    client.put("/org/jira", json={"site": JIRA_SITE, "email": "bot@acme.cl", "token": "tok"}, headers=admin)
    client.post("/projects", json={"id": "api", "name": "API", "jira_project": "BEAC"}, headers=admin)
    board = client.get("/projects/api/board", headers=admin).json()
    assert board["sprint"]["name"] == "Sprint 7" and [i["ref"] for i in board["backlog"]] == ["BEAC-8"]
    # Without sprints enabled, the same board is shown as Kanban.
    client, admin, _ = _env(tmp_path / "sin-sprints", Tracker(jira_type="simple", sprints=False))
    client.put("/org/jira", json={"site": JIRA_SITE, "email": "bot@acme.cl", "token": "tok"}, headers=admin)
    client.post("/projects", json={"id": "api", "name": "API", "jira_project": "BEAC"}, headers=admin)
    board = client.get("/projects/api/board", headers=admin).json()
    assert board["sprint"] is None and board["type"] == "kanban"


def test_github_milestone_is_the_sprint_and_labels_set_the_column(tmp_path):
    tracker = Tracker()
    client, admin, _ = _env(tmp_path, tracker)
    client.post("/projects", json={"id": "api", "name": "API", "github_repo": "acme/api"}, headers=admin)
    board = client.get("/projects/api/board", headers=admin).json()
    assert board["source"] == "github" and board["sprint"]["name"] == "Sprint 7"
    assert {c: [i["ref"] for i in board["columns"][c]] for c in B.COLUMNS} == {"todo": ["#3"], "doing": ["#2"], "done": ["#1"]}
    assert [i["ref"] for i in board["backlog"]] == ["#8"]  # pull requests are left out
    # Beacon only reads: no request changes the tracker.
    assert all(r.method == "GET" for r in tracker.requests)


def test_github_without_milestones_shows_the_open_issues(tmp_path):
    client, admin, _ = _env(tmp_path, Tracker(milestones=False))
    client.post("/projects", json={"id": "api", "name": "API", "github_repo": "acme/api"}, headers=admin)
    board = client.get("/projects/api/board", headers=admin).json()
    assert board["sprint"] is None and [i["ref"] for i in board["columns"]["doing"]] == ["#2"] and board["backlog"] == []


def test_sprint_progress_goes_to_slack_only_for_those_who_lead(tmp_path):
    client, admin, sent = _env(tmp_path, Tracker())
    client.post("/projects", json={"id": "api", "name": "API", "github_repo": "acme/api"}, headers=admin)
    assert client.post("/projects/api/board/slack", headers=admin).status_code == 409  # Slack is not connected yet
    client.put("/org/slack", json={"webhook": WEBHOOK}, headers=admin)
    dev = _member(client, admin, ["developer"])
    assert client.post("/projects/api/board/slack", headers=dev).status_code == 403
    dev_id = client.post("/auth/refresh", headers=dev).json()["user"]["sub"]
    client.put(f"/projects/api/members/{dev_id}", json={"roles": ["developer", "tech_lead"]}, headers=admin)  # now also tech lead
    lead = {"Authorization": f"Bearer {client.post('/auth/refresh', headers=dev).json()['session']}"}
    assert client.post("/projects/api/board/slack", headers=lead).status_code == 200
    assert "Sprint 7" in sent[-1] and "Hecho 1 (33 %)" in sent[-1] and "#2 Exportar" in sent[-1]
    events = client.get("/audit", headers=admin).json()["events"]
    assert any(e["action"] == "avance del sprint enviado a Slack" for e in events)


def test_days_left_and_columns_helpers():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert B.days_left("2026-12-03T12:00:00Z", now) == 2 and B.days_left("2026-11-01T00:00:00Z", now) == 0
    assert B.days_left(None) is None and B.days_left("mañana") is None
    assert B.github_column({"state": "open", "labels": ["Review"]}) == B.DOING
    assert B.jira_column("desconocida") == B.TODO
    text = B.slack_text("API", {"sprint": None, "issues": [], "backlog": []}, B.summary({"issues": [], "backlog": []}))
    assert "tablero" in text and json.dumps(text)
