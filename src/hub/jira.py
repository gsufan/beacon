"""Jira Cloud client: issues of a project, comments on them and the board (REST API v3 and Jira Software, email + API token)."""

import re
from typing import Optional

import httpx

from hub.board import jira_column

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,19}$")
ISSUE_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,19}-\d+$")
_FIELDS = "summary,description,assignee,labels,updated,status,comment"


class JiraError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def normalize_site(url: str) -> str:
    url = url.strip().rstrip("/")
    if not re.match(r"^https://[A-Za-z0-9.-]+\.atlassian\.net$", url):
        raise ValueError("La dirección de Jira debe tener la forma https://<sitio>.atlassian.net.")
    return url


def normalize_project(key: str) -> str:
    key = key.strip().upper()
    if not KEY_RE.match(key):
        raise ValueError("La clave del proyecto de Jira debe ser como «BEAC» (letras mayúsculas y números).")
    return key


def adf_text(node) -> str:
    """Plain text of an Atlassian Document Format value (descriptions and comments)."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(adf_text(n) for n in node)
    if node.get("type") == "text":
        return node.get("text", "")
    inner = adf_text(node.get("content", []))
    return inner + ("\n" if node.get("type") in ("paragraph", "heading", "listItem", "codeBlock") else "")


def adf_doc(text: str) -> dict:
    return {"type": "doc", "version": 1, "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": line}]} if line else {"type": "paragraph", "content": []}
        for line in text.split("\n")
    ]}


class JiraClient:
    def __init__(self, site: str, email: str, token: str, transport: Optional[httpx.BaseTransport] = None):
        self.site = site
        self._http = httpx.Client(base_url=f"{site}/rest/api/3", auth=(email, token), timeout=15, transport=transport,
                                  headers={"Accept": "application/json", "User-Agent": "beacon-hub"})

    def _call(self, method: str, path: str, **kw):
        try:
            res = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise JiraError(f"No se pudo conectar con Jira: {e}") from e
        if res.status_code in (401, 403):
            raise JiraError("Jira rechazó el acceso: revisa el correo y el token de la organización.")
        if res.status_code == 404:
            raise JiraError("Jira no encontró el proyecto o la issue.", 404)
        if res.status_code >= 400:
            raise JiraError(f"Jira respondió {res.status_code}.")
        return res.json() if res.content else {}

    def _issue(self, raw: dict) -> dict:
        f = raw.get("fields", {})
        assignee = f.get("assignee") or {}
        return {
            "id": raw["key"], "ref": raw["key"], "source": "jira",
            "title": f.get("summary") or "", "body": adf_text(f.get("description")).strip()[:8000],
            "state": (f.get("status") or {}).get("name", ""), "url": f"{self.site}/browse/{raw['key']}",
            "assignees": [assignee["displayName"]] if assignee.get("displayName") else [],
            "labels": f.get("labels") or [], "updated_at": f.get("updated"),
            "comments": ((f.get("comment") or {}).get("total")) or 0,
        }

    def issues(self, project: str, assignee: Optional[str] = None, limit: int = 50, done: bool = False) -> list[dict]:
        jql = f'project = "{project}" AND statusCategory {"=" if done else "!="} Done'
        if assignee:
            safe = assignee.replace('"', "")
            jql += f' AND assignee = "{safe}"'
        data = self._call("GET", "/search/jql", params={"jql": jql + " ORDER BY updated DESC", "fields": _FIELDS, "maxResults": min(limit, 100)})
        return [self._issue(i) for i in data.get("issues", [])]

    def issue(self, key: str) -> dict:
        if not ISSUE_KEY_RE.match(key):
            raise JiraError("Clave de issue de Jira no válida.", 400)
        return self._issue(self._call("GET", f"/issue/{key}", params={"fields": _FIELDS}))

    def comment(self, key: str, text: str) -> str:
        if not ISSUE_KEY_RE.match(key):
            raise JiraError("Clave de issue de Jira no válida.", 400)
        data = self._call("POST", f"/issue/{key}/comment", json={"body": adf_doc(text)})
        return f"{self.site}/browse/{key}?focusedCommentId={data.get('id', '')}"

    def _agile(self, path: str, **params) -> dict:
        return self._call("GET", f"{self.site}/rest/agile/1.0{path}", params=params)

    def _card(self, raw: dict) -> dict:
        card = self._issue(raw)
        status = (raw.get("fields") or {}).get("status") or {}
        card["column"] = jira_column((status.get("statusCategory") or {}).get("key"))
        return card

    def board(self, project: str) -> dict:
        """The project's board: with a Scrum board, the active sprint and the backlog; with a Kanban board, the cards
        that are not done or were finished in the last two weeks."""
        boards = self._agile("/board", projectKeyOrId=project, maxResults=20).get("values", [])
        if not boards:
            raise JiraError("El proyecto de Jira no tiene un tablero (Scrum o Kanban).", 404)
        b = next((x for x in boards if x.get("type") == "scrum"), None) or next((x for x in boards if x.get("type") != "kanban"), boards[0])
        page = {"fields": _FIELDS, "maxResults": 100}
        active = None
        if b.get("type") != "kanban":
            # Team-managed boards report type "simple" and may or may not have sprints enabled.
            try:
                active = self._agile(f"/board/{b['id']}/sprint", state="active").get("values", [])
            except JiraError:
                if b.get("type") == "scrum":
                    raise
        if active is None:
            raw = self._agile(f"/board/{b['id']}/issue", jql="statusCategory != Done OR resolved >= -14d", **page)
            return {"sprint": None, "type": "kanban", "board": b.get("name"), "issues": [self._card(i) for i in raw.get("issues", [])], "backlog": []}
        sprint, issues = None, []
        if active:
            s = active[0]
            sprint = {"name": s.get("name", ""), "start": s.get("startDate"), "end": s.get("endDate"), "goal": (s.get("goal") or "")[:500],
                      "url": f"{self.site}/jira/software/projects/{project}/boards/{b['id']}"}
            issues = [self._card(i) for i in self._agile(f"/sprint/{s['id']}/issue", **page).get("issues", [])]
        backlog = self._agile(f"/board/{b['id']}/backlog", jql="statusCategory != Done", **page).get("issues", [])
        return {"sprint": sprint, "type": "scrum", "board": b.get("name"), "issues": issues, "backlog": [self._card(i) for i in backlog]}
