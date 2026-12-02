"""Product backlog, sprint backlog and Kanban columns built from the project's tracker (Jira or GitHub).

Beacon reads the board and never moves cards: the team keeps working in its tracker.
"""

import re
from datetime import datetime, timezone
from typing import Optional

TODO, DOING, DONE = "todo", "doing", "done"
COLUMNS = (TODO, DOING, DONE)
_DOING_LABEL = re.compile(r"in[ _-]?progress|doing|wip|review|en curso|en progreso|revisi[oó]n", re.I)
_JIRA_CATEGORY = {"new": TODO, "indeterminate": DOING, "done": DONE}


def github_column(issue: dict) -> str:
    """GitHub has no columns: closed is done, an «in progress» or «review» label is doing, the rest is to do."""
    if issue.get("state") == "closed":
        return DONE
    return DOING if any(_DOING_LABEL.search(lb) for lb in issue.get("labels") or []) else TODO


def jira_column(category_key: Optional[str]) -> str:
    return _JIRA_CATEGORY.get(category_key or "", TODO)


def columns(issues: list[dict]) -> dict:
    return {c: [i for i in issues if i.get("column") == c] for c in COLUMNS}


def days_left(end: Optional[str], now: Optional[datetime] = None) -> Optional[int]:
    if not end:
        return None
    try:
        when = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0, (when - (now or datetime.now(timezone.utc))).days)


def summary(data: dict, now: Optional[datetime] = None) -> dict:
    cols = columns(data["issues"])
    total = len(data["issues"])
    return {"todo": len(cols[TODO]), "doing": len(cols[DOING]), "done": len(cols[DONE]), "total": total,
            "progress": round(100 * len(cols[DONE]) / total) if total else 0, "backlog": len(data.get("backlog") or []),
            "days_left": days_left((data.get("sprint") or {}).get("end"), now)}


def slack_text(project_name: str, data: dict, s: dict) -> str:
    sprint = data.get("sprint")
    head = f":bar_chart: *{project_name}*: {sprint['name']}" if sprint else f":bar_chart: *{project_name}*: tablero"
    lines = [head]
    if sprint and sprint.get("goal"):
        lines.append(f"Objetivo: {sprint['goal']}")
    lines.append(f"Por hacer {s['todo']} · En curso {s['doing']} · Hecho {s['done']} ({s['progress']} %)")
    if s["days_left"] is not None:
        lines.append(f"Quedan {s['days_left']} días del sprint.")
    doing = columns(data["issues"])[DOING][:5]
    if doing:
        lines.append("En curso: " + "; ".join(f"{i['ref']} {i['title'][:60]}" for i in doing))
    if s["backlog"]:
        lines.append(f"Product backlog: {s['backlog']} issues sin sprint.")
    return "\n".join(lines)
