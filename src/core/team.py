"""Team mode: Beacon Local connected to a Beacon Hub.

The Hub signs each person's session (who they are and their roles in each project) and the organization's
license. Beacon Local pins the Hub's public key and verifies both on every request, without calling the Hub.
Questions are answered locally. The Hub receives activity metadata and the text that someone chooses to share
through an integration. Without a Hub configured, Beacon works on its own (standalone mode).
"""

import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from typing import Optional, Tuple

import httpx

from core import config as _config
from hub import roles as R
from hub.security import InvalidTokenError, verify_token

logger = logging.getLogger("beacon.team")

ADMIN = "admin"
_PROJECT_PATH = re.compile(r"^/projects/([^/]+)(/.*)?$")


class LicenseExpiredError(Exception):
    pass


@dataclass
class HubSettings:
    url: str
    public_key: str


def _raw_hub() -> dict:
    try:
        return (_config._read_yaml(_config.CONFIG_PATH) or {}).get("hub") or {}
    except (FileNotFoundError, OSError):
        return {}


def hub_url() -> Optional[str]:
    url = os.environ.get("BEACON_HUB_URL") or _raw_hub().get("url")
    return url.rstrip("/") if url else None


_pin_lock = threading.Lock()


def hub_settings() -> Optional[HubSettings]:
    """The Hub this instance trusts, or None in standalone mode. The first time, the public key is fetched and
    pinned in config.yaml; after that a different key is never accepted silently.
    """
    url = hub_url()
    if not url:
        return None
    key = os.environ.get("BEACON_HUB_PUBLIC_KEY") or _raw_hub().get("public_key")
    if key:
        return HubSettings(url, key)
    with _pin_lock:
        res = httpx.get(f"{url}/public-key", timeout=5)
        res.raise_for_status()
        key = res.json()["public_key"]
        with _config._editing(_config.CONFIG_PATH, missing_ok=True) as raw:
            raw.setdefault("hub", {})["public_key"] = key
            raw["hub"].setdefault("url", url)
    return HubSettings(url, key)


# Offline mode: while the Hub does not answer, sessions it already signed keep working for a few hours, so an outage
# of the Hub does not stop the team. Signing in, renewing roles and anything that goes through the Hub still need it.
OFFLINE_GRACE = 8 * 3600
_hub_down_since: Optional[float] = None


def mark_hub(reachable: bool) -> None:
    """Records the outcome of the last contact with the Hub (renewal, heartbeat or audit)."""
    global _hub_down_since
    if reachable:
        _hub_down_since = None
    elif _hub_down_since is None:
        _hub_down_since = time.time()
        logger.warning("Beacon Hub no responde: las sesiones vigentes se aceptan hasta %d horas más", OFFLINE_GRACE // 3600)


def hub_offline() -> bool:
    return _hub_down_since is not None


def verify_session(settings: HubSettings, authorization: str) -> dict:
    leeway = OFFLINE_GRACE if hub_offline() else 0
    return verify_token(settings.public_key, authorization.removeprefix("Bearer ").strip(), "session", leeway=leeway)


def verify_license(settings: HubSettings, license_token: str, org_id: int) -> dict:
    """Claims of the organization's license; LicenseExpiredError if it expired or belongs to another organization."""
    try:
        claims = verify_token(settings.public_key, license_token, "license")
    except InvalidTokenError as e:
        raise LicenseExpiredError("La licencia de la organización venció o no es válida. Un administrador puede "
                                  "renovarla en Equipo > Plan.") from e
    if claims.get("org") != org_id:
        raise LicenseExpiredError("La licencia no corresponde a tu organización.")
    return claims


# Project routes open to every role. The rest show or analyze code and require the CODE action.
_ASK_ROUTES = {("GET", "/health"), ("POST", "/query"), ("GET", "/docs"), ("GET", "/docs/tree"), ("GET", "/sync-status"),
               ("POST", "/feedback"), ("POST", "/issues/related")}


# Routes of the Local API and what they require: (action, project_id). ADMIN means the organization administrator.
def required_permission(method: str, path: str) -> Tuple[Optional[str], Optional[str]]:
    m = _PROJECT_PATH.match(path)
    if m:
        project_id, rest = m.group(1), m.group(2) or ""
        if method == "DELETE" and rest == "":
            return ADMIN, None
        if rest == "/clean":
            return ADMIN, None
        if rest in ("/sync", "/auto-watch") and method in ("POST", "PUT"):
            return R.SYNC, project_id
        if (rest == "/docs" and method == "PUT") or rest in ("/docs/verify", "/answers/verify") or (rest.startswith("/answers/") and method == "DELETE"):
            return R.VERIFY, project_id
        if rest.startswith("/decisions/") and method == "DELETE":
            return R.VERIFY, project_id
        if rest.startswith("/feedback") and not (rest == "/feedback" and method == "POST"):
            return R.VERIFY, project_id  # the review queue; voting only requires asking
        if rest in ("/knowledge", "/insights"):
            return R.VIEW_AUDIT, project_id
        return (R.ASK if (method, rest) in _ASK_ROUTES else R.CODE), project_id
    if path == "/projects":
        return (ADMIN, None) if method == "POST" else (None, None)  # the list is filtered by role in the endpoint
    if path.startswith("/config") or path in ("/system/browse-dirs", "/system/available-models", "/system/storage"):
        return ADMIN, None
    return None, None  # any person of the organization (model server status, providers, monitor)


def plain_language(claims: Optional[dict], project_id: str) -> bool:
    """Whether answers for this person must be explained without code (support, product, observers)."""
    if not claims or claims.get("admin"):
        return False
    return R.is_collaborator((claims.get("roles") or {}).get(project_id))


def allowed(claims: dict, action: Optional[str], project_id: Optional[str]) -> bool:
    if action is None:
        return True
    if action == ADMIN:
        return bool(claims.get("admin"))
    return R.can(claims, action, project_id)


# Events reported to the Hub's audit trail. Neither the question text nor any code is sent.
def audit_action(method: str, path: str) -> Optional[Tuple[str, Optional[str]]]:
    m = _PROJECT_PATH.match(path)
    project_id, rest = (m.group(1), m.group(2) or "") if m else (None, "")
    if method == "POST" and rest == "/query":
        return "consulta al código", project_id
    if method == "POST" and rest.startswith("/issues/") and rest.endswith("/start"):
        ref = rest.split("/")[2]
        return f"¿por dónde empiezo? (issue {'#' + ref if ref.isdigit() else ref})", project_id
    if method == "PUT" and rest == "/docs":
        return "documento corregido", project_id
    if method == "POST" and rest.startswith("/issues/") and rest.endswith("/plan"):
        return "plan de implementación", project_id
    if method == "POST" and rest == "/qa-plan":
        return "plan de pruebas", project_id
    if method == "POST" and rest == "/handover":
        return "resumen de traspaso", project_id
    if method == "POST" and rest == "/explain-error":
        return "error explicado", project_id
    if method == "POST" and rest == "/why":
        return "historia de un fragmento de código", project_id
    if method == "POST" and rest == "/standup":
        return "borrador del daily", project_id
    if method == "POST" and rest == "/review":
        return "revisión antes del pull request", project_id
    if method == "POST" and rest == "/sync":
        return "sincronización", project_id
    if method == "PUT" and rest == "/auto-watch":
        return "sincronización automática cambiada", project_id
    if method == "POST" and rest == "/clean":
        return "espacio liberado", project_id
    if method == "DELETE" and m and rest == "":
        return "proyecto quitado de Beacon Local", project_id
    if method == "POST" and path == "/projects":
        return "proyecto registrado en Beacon Local", None
    if method == "PUT" and path.startswith("/config"):
        return "servidor de modelos cambiado", None
    return None


def report(settings: HubSettings, authorization: str, action: str, project_id: Optional[str]) -> None:
    """Sends the event to the Hub in the background; if the Hub does not answer, it is logged locally."""
    def send():
        try:
            httpx.post(f"{settings.url}/audit", json={"action": action, "project_id": project_id},
                       headers={"Authorization": authorization}, timeout=5)
            mark_hub(True)
        except httpx.TransportError:
            mark_hub(False)
            logger.warning("no se pudo registrar en el Hub: %s (%s)", action, project_id)
        except httpx.HTTPError:
            logger.warning("no se pudo registrar en el Hub: %s (%s)", action, project_id)
    threading.Thread(target=send, daemon=True).start()


def issue_question(issue: dict, language: str) -> str:
    body = (issue.get("body") or "").strip()[:1500]
    ref = issue.get("ref") or f"#{issue.get('number')}"
    if language == "en":
        return (f"I have to work on this backlog task (issue {ref}).\nTitle: {issue['title']}\n"
                f"Description: {body or '(none)'}\n\nWhich parts of the code should I review to get started, and why? "
                "Name the specific files and functions.")
    return (f"Tengo que trabajar en esta tarea del backlog (issue {ref}).\nTítulo: {issue['title']}\n"
            f"Descripción: {body or '(sin descripción)'}\n\n¿Qué partes del código tengo que revisar para empezar, y por qué? "
            "Indica los archivos y las funciones concretas.")
