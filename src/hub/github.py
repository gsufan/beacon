"""Read-only GitHub client: issues and recent commits of a repository (metadata, not code)."""

import re
from typing import Optional

import httpx

from hub.board import github_column

API = "https://api.github.com"
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_ISSUE_REF = re.compile(r"(?<![\w/])#(\d+)\b")


class GitHubError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def normalize_repo(value: str) -> str:
    """'owner/name' from 'owner/name' or a github.com URL."""
    value = value.strip().removesuffix(".git").rstrip("/")
    value = re.sub(r"^(https?://)?(www\.)?github\.com/", "", value)
    if not REPO_RE.match(value):
        raise ValueError("El repositorio de GitHub debe tener la forma «dueño/nombre».")
    return value


def issue_refs(message: str) -> list[int]:
    """Issue numbers a commit message mentions (#123)."""
    return sorted({int(n) for n in _ISSUE_REF.findall(message)})


class GitHubClient:
    def __init__(self, token: Optional[str], transport: Optional[httpx.BaseTransport] = None):
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "beacon-hub"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._http = httpx.Client(base_url=API, headers=headers, timeout=15, transport=transport)

    def _get(self, path: str, params: Optional[dict] = None):
        return self._call("GET", path, params=params)

    def _call(self, method: str, path: str, **kw):
        try:
            res = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise GitHubError(f"No se pudo conectar con GitHub: {e}") from e
        if res.status_code == 404:
            raise GitHubError("GitHub no encontró el repositorio o el recurso (¿el token tiene acceso?).", 404)
        if res.status_code in (401, 403):
            raise GitHubError("GitHub rechazó el acceso: revisa el token de la organización (para comentar necesita permiso de escritura en issues) o el límite de consultas.", 502)
        if res.status_code >= 400:
            raise GitHubError(f"GitHub respondió {res.status_code}.")
        return res.json()

    @staticmethod
    def _issue(raw: dict) -> dict:
        return {
            "id": str(raw["number"]), "ref": f"#{raw['number']}", "source": "github",
            "number": raw["number"],
            "title": raw["title"],
            "body": (raw.get("body") or "")[:8000],
            "state": raw["state"],
            "url": raw["html_url"],
            "author": (raw.get("user") or {}).get("login"),
            "assignees": [a["login"] for a in raw.get("assignees") or []],
            "labels": [lb["name"] for lb in raw.get("labels") or []],
            "updated_at": raw.get("updated_at"),
            "comments": raw.get("comments", 0),
        }

    def issues(self, repo: str, assignee: Optional[str] = None, state: str = "open", limit: int = 50) -> list[dict]:
        params = {"state": state, "per_page": min(limit, 100), "sort": "updated"}
        if assignee:
            params["assignee"] = assignee
        raw = self._get(f"/repos/{repo}/issues", params)
        return [self._issue(i) for i in raw if "pull_request" not in i][:limit]  # this endpoint also returns PRs

    def issue(self, repo: str, number: int) -> dict:
        return self._issue(self._get(f"/repos/{repo}/issues/{number}"))

    def board(self, repo: str) -> dict:
        """The open milestone that ends first is the sprint; open issues without a milestone are the product backlog.
        Without milestones, the board shows the open issues."""
        def listed(params: dict) -> list[dict]:
            items = [self._issue(i) for i in self._get(f"/repos/{repo}/issues", {"per_page": 100, **params}) if "pull_request" not in i]
            for i in items:
                i["column"] = github_column(i)
            return items

        milestones = self._get(f"/repos/{repo}/milestones", {"state": "open", "sort": "due_on", "direction": "asc", "per_page": 20})
        if not milestones:
            return {"sprint": None, "type": "kanban", "issues": listed({"state": "open", "sort": "updated"}), "backlog": []}
        m = milestones[0]
        sprint = {"name": m["title"], "start": None, "end": m.get("due_on"), "goal": (m.get("description") or "")[:500], "url": m.get("html_url")}
        return {"sprint": sprint, "type": "scrum", "issues": listed({"milestone": m["number"], "state": "all"}),
                "backlog": listed({"milestone": "none", "state": "open"})}

    def commits(self, repo: str, limit: int = 30, author: Optional[str] = None) -> list[dict]:
        params = {"per_page": min(limit, 100)}
        if author:
            params["author"] = author
        out = []
        for c in self._get(f"/repos/{repo}/commits", params)[:limit]:
            message = c["commit"]["message"]
            out.append({
                "sha": c["sha"][:7],
                "message": message.split("\n", 1)[0][:200],
                "author": (c.get("author") or {}).get("login") or c["commit"]["author"]["name"],
                "login": (c.get("author") or {}).get("login"),
                "date": c["commit"]["author"]["date"],
                "url": c["html_url"],
                "issues": issue_refs(message),
            })
        return out

    def login_for_name(self, repo: str, name: str) -> Optional[str]:
        """GitHub login of the person who appears as `name` in the repository's commits (commit search), or None."""
        clean = name.replace('"', "").strip()
        if not clean:
            return None
        found = self._get("/search/commits", {"q": f'repo:{repo} author-name:"{clean}"', "per_page": 1})
        for item in found.get("items") or []:
            if (item.get("commit") or {}).get("author", {}).get("name", "").strip().lower() == clean.lower():
                return (item.get("author") or {}).get("login")
        return None

    def comment(self, repo: str, number: int, body: str) -> str:
        """Comments on an issue; needs a token with write access to issues. Returns the comment's address."""
        return self._call("POST", f"/repos/{repo}/issues/{number}/comments", json={"body": body[:60000]}).get("html_url", "")
