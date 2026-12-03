"""Technical decisions recorded by the team: what was decided, why, a link to the issue or pull request where it was
discussed and the files it affects. Stored in Beacon Local and offered to the model when those files come up."""

import json
import time
import uuid
from pathlib import Path

MAX_ITEMS = 500
MAX_FILES = 20


class InvalidDecisionError(ValueError):
    pass


def _path(project_dir: Path) -> Path:
    return project_dir / "decisions.json"


def _load(project_dir: Path) -> list:
    try:
        return json.loads(_path(project_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(project_dir: Path, items: list) -> None:
    path = _path(project_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _clean_files(files: list) -> list:
    out = []
    for f in files:
        f = str(f).strip().replace("\\", "/")
        if ".." in f.split("/") or f.startswith("/") or ":" in f:
            raise InvalidDecisionError(f"Ruta no válida: {f}")
        while f.startswith("./"):
            f = f[2:]
        f = f.rstrip("/")
        if not f:
            continue
        if f not in out:
            out.append(f)
    if len(out) > MAX_FILES:
        raise InvalidDecisionError(f"Una decisión puede afectar como máximo {MAX_FILES} archivos o carpetas.")
    return out


def add(project_dir: Path, title: str, why: str, files: list, link: str = "", author: str = "") -> dict:
    title, why, link = title.strip(), why.strip(), link.strip()
    if not title or not why:
        raise InvalidDecisionError("La decisión necesita un título y el porqué.")
    if link and not link.startswith(("http://", "https://")):
        raise InvalidDecisionError("El enlace debe empezar con http:// o https://.")
    item = {"id": uuid.uuid4().hex[:12], "ts": time.time(), "title": title[:200], "why": why[:4000], "link": link[:500],
            "files": _clean_files(files), "author": author[:120]}
    items = _load(project_dir)
    items.append(item)
    _save(project_dir, items[-MAX_ITEMS:])
    return item


def list_all(project_dir: Path) -> list:
    return sorted(_load(project_dir), key=lambda d: -d["ts"])


def remove(project_dir: Path, decision_id: str) -> bool:
    items = _load(project_dir)
    kept = [d for d in items if d["id"] != decision_id]
    _save(project_dir, kept)
    return len(kept) != len(items)


def _covers(entry: str, path: str) -> bool:
    """A decision on a folder covers every file inside it."""
    return path == entry or path.startswith(entry.rstrip("/") + "/")


def for_files(project_dir: Path, paths: list, limit: int = 3) -> list:
    """The most recent decisions that affect any of these files."""
    found = [d for d in list_all(project_dir) if any(_covers(e, p) for e in d["files"] for p in paths)]
    return found[:limit]


def files_of(project_dir: Path) -> list:
    return [f for d in _load(project_dir) for f in d["files"]]
