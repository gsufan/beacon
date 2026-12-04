"""Beacon Hub: the cloud side of Beacon. Organizations, people and Scrum roles, licenses with a free trial, the
audit trail and the team's tools (GitHub or Jira for the backlog, Slack for notices). It stores metadata only; source
code stays in Beacon Local.
"""

import os
import re
import time
from pathlib import Path
from typing import Annotated, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from core import paths
from hub import board as B
from hub import roles as R
from hub import validation
from hub.db import Database
from hub.github import GitHubClient, GitHubError, normalize_repo
from hub.jira import JiraClient, JiraError, normalize_project, normalize_site
from hub.slack import SlackClient, SlackError, normalize_webhook
from hub.security import (
    InvalidTokenError, hash_password, load_or_create_key, new_code, public_key_text, sign_token, verify_password, verify_token,
)

# Short sessions: a person who is deactivated loses access in minutes, not hours (the interface renews them).
SESSION_TTL = 15 * 60
# Licenses are leased: a browser license lasts a week at most, an installation's lease three days without contact.
LICENSE_LEASE = 7 * 86400
INSTANCE_LEASE = 3 * 86400
REFRESH_GRACE = 12 * 3600
LOGIN_MAX_FAILURES = 5        # failed sign-ins per account within LOGIN_WINDOW before it is locked for a while
LOGIN_WINDOW = 15 * 60
LOGIN_LOCK = 5 * 60


class LoginThrottle:
    """Limits password guessing per account. Counted per email, not per address: a team's sign-ins all reach the Hub
    from the same Beacon Local, so locking an address would lock the whole team. Kept in memory (one Hub process)."""

    def __init__(self):
        self._failures: dict = {}
        self._locked: dict = {}

    def wait(self, key: str) -> int:
        """Seconds left in the lock of this account, or 0."""
        left = int(self._locked.get(key, 0) - time.time())
        return max(left, 0)

    def failed(self, key: str) -> bool:
        """Counts a failure; True if it just locked the account."""
        now = time.time()
        recent = [t for t in self._failures.get(key, []) if now - t < LOGIN_WINDOW] + [now]
        if len(recent) >= LOGIN_MAX_FAILURES:
            self._failures.pop(key, None)
            self._locked[key] = now + LOGIN_LOCK
            return True
        self._failures[key] = recent
        return False

    def succeeded(self, key: str) -> None:
        self._failures.pop(key, None)
        self._locked.pop(key, None)


def _locked_out(seconds: int) -> HTTPException:
    minutes = max(1, -(-seconds // 60))
    return HTTPException(429, f"Demasiados intentos fallidos. Espera {minutes} minuto{'s' if minutes > 1 else ''} e inténtalo de nuevo.")
TRIAL_DAYS = 30
# Graduated prices: each paid user costs the price of their band, so the total never drops as a team grows. The plan
# (its support and deployment options) follows from the number of paid seats contracted.
PLANS = {
    "trial": {"label": "Prueba", "min_users": 1, "seats": 5, "price_per_user": 0},
    "equipo": {"label": "Equipo", "min_users": 1, "seats": 10, "price_per_user": 15000},
    "crecimiento": {"label": "Crecimiento", "min_users": 11, "seats": 40, "price_per_user": 12000},
    "empresa": {"label": "Empresa", "min_users": 41, "seats": 200, "price_per_user": 9000},  # more than 200 is quoted
}
MAX_SEATS = PLANS["empresa"]["seats"]
# The provider's side: monthly fixed costs (team, accounting and tools, the Hub's cloud) and, per customer, one hour of
# support and the payment gateway's fee (2.89 % plus VAT, on the amount charged with VAT). Values are estimates.
FIXED_COSTS = 2_060_000
SUPPORT_PER_CLIENT = 12_000
VAT = 0.19
GATEWAY_FEE = 0.0289
OPERATOR_TTL = 8 * 3600
ONLINE_WINDOW = 6 * 60  # an installation reports every 2 minutes
# Account events the provider sees; what each team does in Beacon Local is only counted, never listed.
COMMERCIAL_EVENTS = ("organización creada", "plan contratado", "instalación registrada", "instalación revocada",
                     "instalación borrada a distancia")


def plan_for(seats: int) -> str:
    return next(k for k, p in PLANS.items() if k != "trial" and seats <= p["seats"])


def monthly_total(seats: int) -> int:
    """Monthly price of the contracted seats, before VAT."""
    return sum(max(0, min(seats, p["seats"]) - p["min_users"] + 1) * p["price_per_user"]
               for k, p in PLANS.items() if k != "trial")


def contribution(total: int) -> int:
    """What a paying customer leaves each month after its support hour and the gateway's fee."""
    return round(total - SUPPORT_PER_CLIENT - total * (1 + VAT) * GATEWAY_FEE * (1 + VAT))


def _name_key(name: str) -> str:
    """How two names are compared: without case or extra spaces."""
    return " ".join(name.split()).casefold()


_PROJECT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")  # the same rule as Beacon Local
# Actions reported by Beacon Local that the team hears about in Slack (queries are not announced).
_NOTIFY_LOCAL = {"sincronización": ":arrows_counterclockwise:", "proyecto quitado de Beacon Local": ":wastebasket:",
                 "proyecto registrado en Beacon Local": ":new:"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOCAL_URL = re.compile(r"^https?://[A-Za-z0-9.\-\[\]:]+(/[^\s]*)?$")


def default_web_dir() -> Optional[Path]:
    """The public site and the customer portal: BEACON_HUB_WEB, or the site/ folder shipped with Beacon."""
    configured = os.environ.get("BEACON_HUB_WEB")
    path = Path(configured) if configured else paths.SITE
    return path if (path / "index.html").is_file() else None


class Hub:
    """State of one Hub instance: database, signing key and the GitHub client factory (replaceable in tests)."""

    def __init__(self, data_dir: Path, github_factory=None, jira_factory=None, slack_factory=None):
        self.db = Database(data_dir / "hub.sqlite3")
        self.key = load_or_create_key(data_dir / "hub_signing_key.pem")
        self.public_key = public_key_text(self.key)
        self.github_factory = github_factory or (lambda token: GitHubClient(token))
        self.people_logins: dict[tuple[str, str], Optional[str]] = {}  # (repo, name in git) -> GitHub login
        self.jira_factory = jira_factory or (lambda site, email, token: JiraClient(site, email, token))
        self.slack_factory = slack_factory or (lambda webhook: SlackClient(webhook))

    # --- tokens
    def roles_of(self, user: dict) -> dict:
        rows = self.db.query("SELECT project_id, role FROM memberships WHERE user_id = ?", (user["id"],))
        return {r["project_id"]: R.role_list(r["role"]) for r in rows}

    def session_claims(self, user: dict) -> dict:
        return {"typ": "session", "sub": user["id"], "org": user["org_id"], "name": user["name"], "email": user["email"],
                "admin": bool(user["is_admin"]), "github": user["github_login"], "roles": self.roles_of(user),
                "exp": int(time.time()) + SESSION_TTL}

    def license_token(self, org: dict, lease: int = LICENSE_LEASE) -> str:
        """The organization's license, leased: it expires at the end of the paid period or after `lease`, whichever is
        first, so a customer who stops paying (or whose license is revoked) stops working within days."""
        now = int(time.time())
        return sign_token(self.key, {"typ": "license", "org": org["id"], "org_name": org["name"], "plan": org["plan"],
                                     "seats": org["seats"], "iat": now, "exp": int(min(org["period_end"], now + lease))})

    def create_operator(self, email: str, name: str, password: str) -> None:
        """An account of the provider (Almenara), separate from customer accounts; it only sees the overview."""
        email = email.strip().lower()
        if not _EMAIL.match(email) or len(password) < 8:
            raise ValueError("Correo no válido o contraseña de menos de 8 caracteres.")
        self.db.execute("INSERT INTO operators (email, name, password_hash, created) VALUES (?,?,?,?) "
                        "ON CONFLICT (email) DO UPDATE SET name = excluded.name, password_hash = excluded.password_hash",
                        (email, name.strip(), hash_password(password), time.time()))

    def session_response(self, user: dict) -> dict:
        org = self.db.one("SELECT * FROM orgs WHERE id = ?", (user["org_id"],))
        claims = self.session_claims(user)
        return {"session": sign_token(self.key, claims), "license": self.license_token(org), "user": claims,
                "public_key": self.public_key}


# --- request bodies
# Limits of what people type; the portal and Beacon Local show the same ones next to each field.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
InstanceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
GitHubLogin = Annotated[str, StringConstraints(strip_whitespace=True, max_length=39, pattern=r"^$|^[A-Za-z0-9][A-Za-z0-9-]*$")]


class SignupBody(BaseModel):
    org_name: Name
    name: Name
    email: Email
    password: Password


class LoginBody(BaseModel):
    email: Email
    password: str = Field(..., min_length=1, max_length=128)


class InviteBody(BaseModel):
    email: Email


class AcceptBody(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: Name
    password: Password


class UserPatch(BaseModel):
    github_login: Optional[GitHubLogin] = None
    jira_user: Optional[Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]] = None
    is_admin: Optional[bool] = None
    active: Optional[bool] = None


class ProjectBody(BaseModel):
    id: str = Field(..., max_length=64)
    name: Name
    github_repo: Optional[str] = Field(None, max_length=200)
    jira_project: Optional[str] = Field(None, max_length=20)


class PeopleBody(BaseModel):
    names: list[str] = Field(..., min_length=1, max_length=20)


class ProjectPatch(BaseModel):
    name: Optional[Name] = None
    github_repo: Optional[str] = Field(None, max_length=200)
    jira_project: Optional[str] = Field(None, max_length=20)


class JiraBody(BaseModel):
    site: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=200)
    token: str = Field(default="", max_length=300)


class SlackBody(BaseModel):
    webhook: str = Field(default="", max_length=300)


class CommentBody(BaseModel):
    body: str = Field(..., min_length=1, max_length=20000)


class SlackMessage(BaseModel):
    text: str = Field(..., min_length=1, max_length=3500)


class MemberBody(BaseModel):
    roles: Optional[list[str]] = Field(None, max_length=9)  # one or more roles, like tags
    role: Optional[str] = None  # a single role, as older interfaces send it


class AuditBody(BaseModel):
    project_id: Optional[str] = None
    action: str = Field(..., min_length=1, max_length=60)
    detail: str = Field(default="", max_length=500)


class GitHubBody(BaseModel):
    token: str = Field(default="", max_length=200)


class PlanBody(BaseModel):
    seats: int = Field(..., ge=1, le=MAX_SEATS)


class LocalUrlBody(BaseModel):
    url: str = Field(default="", max_length=200)


class VerificationBody(BaseModel):
    kind: str = Field(..., pattern="^(doc|answer)$")
    ref: str = Field(..., min_length=1, max_length=500)
    digest: str = Field(..., pattern="^[0-9a-f]{64}$")


class InstanceRegister(BaseModel):
    name: InstanceName
    personal: bool = False


class Heartbeat(BaseModel):
    instance_id: str
    secret: str
    version: str = Field(default="", max_length=40)


def create_app(hub: Hub, web_dir: Optional[Path] = None) -> FastAPI:
    app = FastAPI(title="Beacon Hub", docs_url="/api/docs", redoc_url=None)
    db = hub.db
    throttle = LoginThrottle()
    validation.install(app)

    def current(authorization: str = Header(default="")) -> dict:
        token = authorization.removeprefix("Bearer ").strip()
        try:
            claims = verify_token(hub.public_key, token, "session")
        except InvalidTokenError as e:
            raise HTTPException(401, f"Sesión inválida: {e}")
        user = db.one("SELECT * FROM users WHERE id = ? AND active = 1", (claims["sub"],))
        if not user:
            raise HTTPException(401, "La cuenta no existe o fue desactivada.")
        user["roles"] = hub.roles_of(user)
        user["admin"] = bool(user["is_admin"])
        return user

    def admin(user: dict = Depends(current)) -> dict:
        if not user["admin"]:
            raise HTTPException(403, "Solo un administrador de la organización puede hacer esto.")
        return user

    def project_of(org_id: int, project_id: str) -> dict:
        project = db.one("SELECT * FROM projects WHERE org_id = ? AND id = ?", (org_id, project_id))
        if not project:
            raise HTTPException(404, f"El proyecto '{project_id}' no existe en la organización.")
        return project

    def require(user: dict, action: str, project_id: str) -> None:
        if not R.can(user, action, project_id):
            raise HTTPException(403, "Tu rol en este proyecto no permite esta acción.")

    def paid_users(org_id: int) -> set[int]:
        """Active people who take a paid seat: administrators and anyone with at least one role that works with code.
        People who only have collaborator roles, or none yet, are free."""
        paid = {r["id"] for r in db.query("SELECT id FROM users WHERE org_id = ? AND active = 1 AND is_admin = 1", (org_id,))}
        rows = db.query("SELECT m.user_id, m.role FROM memberships m JOIN users u ON u.id = m.user_id "
                        "WHERE m.org_id = ? AND u.active = 1", (org_id,))
        return paid | {r["user_id"] for r in rows if R.needs_seat(r["role"])}

    def require_seat(org_id: int, user_id: int) -> None:
        """Refuses a change that would give `user_id` a paid seat when none is left."""
        paid = paid_users(org_id)
        if user_id not in paid and len(paid) >= db.one("SELECT seats FROM orgs WHERE id = ?", (org_id,))["seats"]:
            raise HTTPException(402, "No quedan cupos pagados. Un administrador puede agregar cupos en el plan, o la persona "
                                     "puede participar como colaboradora (Soporte, Producto u Observador), sin costo.")

    def org_summary(org: dict) -> dict:
        seats_used = len(paid_users(org["id"]))
        active = db.one("SELECT COUNT(*) AS n FROM users WHERE org_id = ? AND active = 1", (org["id"],))["n"]
        return {"id": org["id"], "name": org["name"], "plan": org["plan"], "plan_label": PLANS[org["plan"]]["label"],
                "seats": org["seats"], "seats_used": seats_used, "free_users": active - seats_used,
                "monthly_total": 0 if org["plan"] == "trial" else monthly_total(org["seats"]),
                "period_end": org["period_end"],
                "days_left": max(0, int((org["period_end"] - time.time()) // 86400)),
                "expired": org["period_end"] < time.time(), "github_connected": bool(org["github_token"]),
                "jira_connected": bool(org["jira_token"]), "jira_site": org["jira_site"], "slack_connected": bool(org["slack_webhook"]),
                "local_url": org["local_url"]}

    def notify(org_id: int, text: str) -> None:
        """Team notice in the organization's Slack channel, if it set one up. Never blocks the action."""
        org = db.one("SELECT slack_webhook FROM orgs WHERE id = ?", (org_id,))
        if org and org["slack_webhook"]:
            hub.slack_factory(org["slack_webhook"]).send_later(text)

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"status": "ok"}

    @app.get("/public-key")
    def public_key():
        return {"public_key": hub.public_key}

    @app.get("/plans")
    def plans():
        return {"plans": [{"id": k, **v} for k, v in PLANS.items() if k != "trial"], "trial_days": TRIAL_DAYS}

    # --- accounts
    @app.post("/signup", status_code=201)
    def signup(body: SignupBody):
        email = body.email.strip().lower()
        if not _EMAIL.match(email):
            raise HTTPException(400, "Correo no válido.")
        now, password_hash = time.time(), hash_password(body.password)
        with db.transaction():
            if db.one("SELECT id FROM users WHERE email = ?", (email,)):
                raise HTTPException(409, "Ya existe una cuenta con ese correo.")
            org_id = db.execute("INSERT INTO orgs (name, plan, seats, period_end, created) VALUES (?,?,?,?,?)",
                                (body.org_name.strip(), "trial", PLANS["trial"]["seats"], now + TRIAL_DAYS * 86400, now))
            user_id = db.execute("INSERT INTO users (org_id, email, name, password_hash, is_admin, created) VALUES (?,?,?,?,1,?)",
                                 (org_id, email, " ".join(body.name.split()), password_hash, now))
            user = db.one("SELECT * FROM users WHERE id = ?", (user_id,))
            db.audit(org_id, user, "organización creada", detail=f"prueba de {TRIAL_DAYS} días")
        return hub.session_response(user)

    @app.post("/auth/login")
    def login(body: LoginBody):
        email = body.email.strip().lower()
        if wait := throttle.wait(email):
            raise _locked_out(wait)
        user = db.one("SELECT * FROM users WHERE email = ? AND active = 1", (email,))
        if not user or not verify_password(body.password, user["password_hash"]):
            if throttle.failed(email) and user:
                db.audit(user["org_id"], user, "inicio de sesión bloqueado", detail=f"{LOGIN_MAX_FAILURES} intentos fallidos")
            raise HTTPException(401, "Correo o contraseña incorrectos.")
        throttle.succeeded(email)
        db.audit(user["org_id"], user, "inicio de sesión")
        return hub.session_response(user)

    @app.post("/auth/refresh")
    def refresh(authorization: str = Header(default="")):
        """New session and license with the current roles and plan. Accepts a session that expired up to 12 hours ago,
        so a short session does not force a new login after a pause, but only while the person is still active."""
        try:
            claims = verify_token(hub.public_key, authorization.removeprefix("Bearer ").strip(), "session", leeway=REFRESH_GRACE)
        except InvalidTokenError as e:
            raise HTTPException(401, f"Sesión inválida: {e}")
        user = db.one("SELECT * FROM users WHERE id = ? AND active = 1", (claims["sub"],))
        if not user:
            raise HTTPException(401, "La cuenta no existe o fue desactivada.")
        return hub.session_response(user)

    @app.get("/me")
    def me(user: dict = Depends(current)):
        org = db.one("SELECT * FROM orgs WHERE id = ?", (user["org_id"],))
        return {"user": hub.session_claims(user), "org": org_summary(org)}

    @app.post("/invitations/accept", status_code=201)
    def accept_invitation(body: AcceptBody):
        password_hash = hash_password(body.password)
        with db.transaction():
            inv = db.one("SELECT * FROM invitations WHERE code = ? AND used = 0", (body.code.strip(),))
            if not inv:
                raise HTTPException(404, "La invitación no existe o ya se usó.")
            if db.one("SELECT id FROM users WHERE email = ?", (inv["email"],)):
                raise HTTPException(409, "Ya existe una cuenta con ese correo.")
            user_id = db.execute("INSERT INTO users (org_id, email, name, password_hash, created) VALUES (?,?,?,?,?)",
                                 (inv["org_id"], inv["email"], " ".join(body.name.split()), password_hash, time.time()))
            db.execute("UPDATE invitations SET used = 1 WHERE code = ?", (inv["code"],))
            user = db.one("SELECT * FROM users WHERE id = ?", (user_id,))
            db.audit(inv["org_id"], user, "invitación aceptada")
        notify(inv["org_id"], f":wave: {user['name']} se unió al equipo en Beacon.")
        return hub.session_response(user)

    # --- organization (administrator)
    @app.get("/org")
    def get_org(user: dict = Depends(current)):
        return org_summary(db.one("SELECT * FROM orgs WHERE id = ?", (user["org_id"],)))

    @app.post("/org/plan")
    def choose_plan(body: PlanBody, user: dict = Depends(admin)):
        """Contracts or renews paid seats; their number decides the plan and the price. A new or expired subscription, or
        the same seats, adds 30 days; changing the seats of an active one keeps its end date (a real gateway would charge
        the difference). There is no payment gateway: the payment is simulated and recorded."""
        with db.transaction():
            org = db.one("SELECT * FROM orgs WHERE id = ?", (user["org_id"],))
            used = len(paid_users(org["id"]))
            if body.seats < used:
                raise HTTPException(409, f"La organización tiene {used} personas que ocupan un cupo pagado. Contrata al menos {used} "
                                         "cupos, o cambia algunas a un rol de colaborador.")
            plan, total, now = plan_for(body.seats), monthly_total(body.seats), time.time()
            subscribed = org["plan"] != "trial" and org["period_end"] > now
            if not subscribed:
                period_end = now + 30 * 86400
            else:
                period_end = org["period_end"] + (30 * 86400 if body.seats == org["seats"] else 0)
            db.execute("UPDATE orgs SET plan = ?, seats = ?, period_end = ? WHERE id = ?", (plan, body.seats, period_end, org["id"]))
        db.audit(org["id"], user, "plan contratado", detail=f"{PLANS[plan]['label']}, {body.seats} cupos, ${f'{total:,}'.replace(',', '.')} al mes más IVA (pago simulado)")
        notify(org["id"], f":white_check_mark: Plan {PLANS[plan]['label']} activo en Beacon con {body.seats} cupos.")
        return hub.session_response(db.one("SELECT * FROM users WHERE id = ?", (user["id"],)))

    @app.put("/org/local-url")
    def set_local_url(body: LocalUrlBody, user: dict = Depends(admin)):
        """Address of the organization's Beacon Local on its own network; the portal links to it."""
        url = body.url.strip().rstrip("/")
        if url and not _LOCAL_URL.match(url):
            raise HTTPException(400, "Dirección no válida; debe empezar con http:// o https://.")
        db.execute("UPDATE orgs SET local_url = ? WHERE id = ?", (url or None, user["org_id"]))
        db.audit(user["org_id"], user, "dirección de Beacon Local actualizada", detail=url)
        return {"local_url": url or None}

    @app.put("/org/github")
    def set_github(body: GitHubBody, user: dict = Depends(admin)):
        db.execute("UPDATE orgs SET github_token = ? WHERE id = ?", (body.token.strip() or None, user["org_id"]))
        db.audit(user["org_id"], user, "token de GitHub actualizado" if body.token.strip() else "token de GitHub quitado")
        return {"github_connected": bool(body.token.strip())}

    @app.put("/org/jira")
    def set_jira(body: JiraBody, user: dict = Depends(admin)):
        if not body.token.strip():
            db.execute("UPDATE orgs SET jira_site = NULL, jira_email = NULL, jira_token = NULL WHERE id = ?", (user["org_id"],))
            db.audit(user["org_id"], user, "Jira desconectado")
            return {"jira_connected": False}
        try:
            site = normalize_site(body.site)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not _EMAIL.match(body.email.strip()):
            raise HTTPException(400, "Correo de Jira no válido.")
        db.execute("UPDATE orgs SET jira_site = ?, jira_email = ?, jira_token = ? WHERE id = ?",
                   (site, body.email.strip(), body.token.strip(), user["org_id"]))
        db.audit(user["org_id"], user, "Jira conectado", detail=site)
        return {"jira_connected": True}

    @app.put("/org/slack")
    def set_slack(body: SlackBody, user: dict = Depends(admin)):
        try:
            webhook = normalize_webhook(body.webhook) if body.webhook.strip() else None
        except ValueError as e:
            raise HTTPException(400, str(e))
        db.execute("UPDATE orgs SET slack_webhook = ? WHERE id = ?", (webhook, user["org_id"]))
        db.audit(user["org_id"], user, "Slack conectado" if webhook else "Slack desconectado")
        return {"slack_connected": bool(webhook)}

    @app.post("/org/slack/test")
    def test_slack(user: dict = Depends(admin)):
        org = db.one("SELECT slack_webhook, name FROM orgs WHERE id = ?", (user["org_id"],))
        if not org["slack_webhook"]:
            raise HTTPException(409, "La organización no tiene Slack conectado.")
        try:
            hub.slack_factory(org["slack_webhook"]).send(f":satellite_antenna: Beacon quedó conectado a este canal ({org['name']}).")
        except SlackError as e:
            raise HTTPException(502, str(e))
        return {"status": "ok"}

    # --- Beacon Local installations: registration, heartbeat with the lease, and remote revocation (wipe)
    @app.post("/instances", status_code=201)
    def register_instance(body: InstanceRegister, user: dict = Depends(current)):
        """Registers a Beacon Local. A shared server is registered by an administrator; a personal installation
        belongs to the person who registers it and is revoked when that person is deactivated."""
        if not body.personal and not user["admin"]:
            raise HTTPException(403, "Solo un administrador registra una instalación compartida.")
        name = " ".join(body.name.split())
        instance_id, secret = new_code(12), new_code(24)
        secret_hash = hash_password(secret)
        with db.transaction():
            taken = [r["name"] for r in db.query("SELECT name FROM instances WHERE org_id = ? AND revoked = 0", (user["org_id"],))]
            if _name_key(name) in {_name_key(t) for t in taken}:
                raise HTTPException(409, f"Ya hay una computadora activa llamada «{name}» en tu organización. Usa otro nombre, "
                                         f"por ejemplo con el lugar o la persona: «{name} (sala 2)».")
            db.execute("INSERT INTO instances (id, org_id, user_id, name, secret_hash, created, last_seen) VALUES (?,?,?,?,?,?,?)",
                       (instance_id, user["org_id"], user["id"] if body.personal else None, name,
                        secret_hash, time.time(), time.time()))
        db.audit(user["org_id"], user, "instalación registrada", detail=f"{name} ({'personal' if body.personal else 'compartida'})")
        return {"instance_id": instance_id, "secret": secret, "public_key": hub.public_key}

    @app.post("/instances/heartbeat")
    def instance_heartbeat(body: Heartbeat):
        """Called by Beacon Local every few minutes. Returns a signed status: the leased license, or the order to wipe."""
        inst = db.one("SELECT * FROM instances WHERE id = ?", (body.instance_id,))
        if not inst or not verify_password(body.secret, inst["secret_hash"]):
            raise HTTPException(401, "Instalación desconocida.")
        org = db.one("SELECT * FROM orgs WHERE id = ?", (inst["org_id"],))
        owner = db.one("SELECT active FROM users WHERE id = ?", (inst["user_id"],)) if inst["user_id"] else None
        revoked = bool(inst["revoked"]) or (owner is not None and not owner["active"])
        db.execute("UPDATE instances SET last_seen = ?, version = ? WHERE id = ?", (time.time(), body.version, inst["id"]))
        status = {"typ": "instance", "instance": inst["id"], "org": org["id"], "revoked": revoked,
                  "iat": int(time.time()), "exp": int(time.time()) + INSTANCE_LEASE}
        if revoked and not inst["wiped"]:
            db.execute("UPDATE instances SET wiped = 1 WHERE id = ?", (inst["id"],))
            db.audit(org["id"], None, "instalación borrada a distancia", detail=inst["name"])
        return {"status": sign_token(hub.key, status), "license": None if revoked else hub.license_token(org, INSTANCE_LEASE)}

    @app.get("/instances")
    def list_instances(user: dict = Depends(admin)):
        rows = db.query("SELECT i.id, i.name, i.user_id, u.name AS user_name, i.created, i.last_seen, i.revoked, i.wiped, i.version "
                        "FROM instances i LEFT JOIN users u ON u.id = i.user_id WHERE i.org_id = ? ORDER BY i.created",
                        (user["org_id"],))
        return {"instances": rows}

    @app.post("/instances/{instance_id}/revoke")
    def revoke_instance(instance_id: str, user: dict = Depends(admin)):
        inst = db.one("SELECT name FROM instances WHERE id = ? AND org_id = ?", (instance_id, user["org_id"]))
        if not inst:
            raise HTTPException(404, "Instalación no encontrada.")
        db.execute("UPDATE instances SET revoked = 1 WHERE id = ?", (instance_id,))
        db.audit(user["org_id"], user, "instalación revocada", detail=inst["name"])
        notify(user["org_id"], f":no_entry: La instalación {inst['name']} fue revocada; sus datos se borrarán en su próximo contacto.")
        return {"status": "ok"}

    @app.get("/users")
    def list_users(user: dict = Depends(current)):
        rows = db.query("SELECT id, email, name, is_admin, github_login, jira_user, active FROM users WHERE org_id = ? ORDER BY name",
                        (user["org_id"],))
        paid = paid_users(user["org_id"])
        rows = [{**r, "paid": r["id"] in paid} for r in rows]
        if not user["admin"]:  # the rest of the team sees names and GitHub logins, not emails; each person also sees their Jira user
            rows = [{k: r[k] for k in ("id", "name", "github_login", "active") + (("jira_user",) if r["id"] == user["id"] else ())}
                    for r in rows if r["active"]]
        return {"users": rows}

    @app.patch("/users/{user_id}")
    def patch_user(user_id: int, body: UserPatch, user: dict = Depends(current)):
        target = db.one("SELECT * FROM users WHERE id = ? AND org_id = ?", (user_id, user["org_id"]))
        if not target:
            raise HTTPException(404, "Usuario no encontrado.")
        if not user["admin"] and (user_id != user["id"] or body.is_admin is not None or body.active is not None):
            raise HTTPException(403, "Solo un administrador puede cambiar los datos de otra persona.")
        if user_id == user["id"] and (body.is_admin is False or body.active is False):
            raise HTTPException(400, "No puedes quitarte a ti mismo la administración ni desactivar tu cuenta.")
        changes = body.model_dump(exclude_none=True)
        becomes_active = target["active"] if body.active is None else body.active
        becomes_admin = target["is_admin"] if body.is_admin is None else body.is_admin
        with db.transaction():
            if becomes_active and becomes_admin:
                require_seat(user["org_id"], user_id)
            for field, value in changes.items():
                db.execute(f"UPDATE users SET {field} = ? WHERE id = ?", (value.strip() if isinstance(value, str) else int(value), user_id))
        db.audit(user["org_id"], user, "usuario modificado", detail=f"{target['name']}: {', '.join(changes)}")
        if body.active is False:
            # Offboarding: no roles left, and the installations on that person's own machine are wiped on their next contact.
            db.execute("DELETE FROM memberships WHERE org_id = ? AND user_id = ?", (user["org_id"], user_id))
            n = db.execute("UPDATE instances SET revoked = 1 WHERE org_id = ? AND user_id = ? AND revoked = 0", (user["org_id"], user_id))
            db.audit(user["org_id"], user, "baja de persona", detail=f"{target['name']}: roles quitados e instalaciones personales revocadas")
        return {"status": "ok"}

    @app.get("/invitations")
    def list_invitations(user: dict = Depends(admin)):
        return {"invitations": db.query("SELECT code, email, created FROM invitations WHERE org_id = ? AND used = 0 ORDER BY created DESC",
                                        (user["org_id"],))}

    @app.post("/invitations", status_code=201)
    def invite(body: InviteBody, user: dict = Depends(admin)):
        email = body.email.strip().lower()
        if not _EMAIL.match(email):
            raise HTTPException(400, "Correo no válido.")
        code = new_code()
        with db.transaction():
            if db.one("SELECT id FROM users WHERE email = ?", (email,)):
                raise HTTPException(409, "Ya existe una cuenta con ese correo.")
            if db.one("SELECT code FROM invitations WHERE org_id = ? AND email = ? AND used = 0", (user["org_id"], email)):
                raise HTTPException(409, "Ya hay una invitación pendiente para ese correo: está en la lista de invitaciones, con su código.")
            db.execute("INSERT INTO invitations (code, org_id, email, created_by, created) VALUES (?,?,?,?,?)",
                       (code, user["org_id"], email, user["id"], time.time()))
        db.audit(user["org_id"], user, "invitación enviada", detail=email)
        return {"code": code, "email": email}

    @app.delete("/invitations/{code}")
    def revoke_invitation(code: str, user: dict = Depends(admin)):
        db.execute("DELETE FROM invitations WHERE code = ? AND org_id = ? AND used = 0", (code, user["org_id"]))
        return {"status": "ok"}

    # --- projects and roles
    @app.get("/projects")
    def list_projects(user: dict = Depends(current)):
        rows = db.query("SELECT id, name, github_repo, jira_project FROM projects WHERE org_id = ? ORDER BY name", (user["org_id"],))
        if not user["admin"]:
            rows = [r for r in rows if r["id"] in user["roles"]]
        for r in rows:
            mine = R.role_list(user["roles"].get(r["id"]))
            r["roles"] = ["admin"] if user["admin"] and not mine else mine
            r["role"] = r["roles"][0] if r["roles"] else None  # kept for older interfaces
            r["members"] = db.query(
                "SELECT u.id, u.name, u.github_login, m.role FROM memberships m JOIN users u ON u.id = m.user_id "
                "WHERE m.org_id = ? AND m.project_id = ? ORDER BY u.name", (user["org_id"], r["id"]))
            for m in r["members"]:
                m["roles"] = R.role_list(m["role"])
                m["role"] = m["roles"][0] if m["roles"] else None
        return {"projects": rows}

    def same_name(org_id: int, name: str, except_id: Optional[str] = None) -> None:
        for row in db.query("SELECT id, name FROM projects WHERE org_id = ?", (org_id,)):
            if row["id"] != except_id and _name_key(row["name"]) == _name_key(name):
                raise HTTPException(409, f"Ya hay un proyecto llamado «{row['name']}» (identificador {row['id']}). Usa otro nombre.")

    @app.post("/projects", status_code=201)
    def create_project(body: ProjectBody, user: dict = Depends(admin)):
        if not _PROJECT_ID.match(body.id):
            raise HTTPException(400, "Identificador no válido: letras, números, «.», «_» o «-», hasta 64, empezando con letra o número.")
        try:
            repo = normalize_repo(body.github_repo) if body.github_repo else None
            jira_key = normalize_project(body.jira_project) if body.jira_project else None
        except ValueError as e:
            raise HTTPException(400, str(e))
        with db.transaction():
            if db.one("SELECT id FROM projects WHERE org_id = ? AND id = ?", (user["org_id"], body.id)):
                raise HTTPException(409, f"El proyecto '{body.id}' ya existe.")
            same_name(user["org_id"], body.name)
            db.execute("INSERT INTO projects (org_id, id, name, github_repo, jira_project, created) VALUES (?,?,?,?,?,?)",
                       (user["org_id"], body.id, " ".join(body.name.split()), repo, jira_key, time.time()))
        db.audit(user["org_id"], user, "proyecto creado", body.id, repo or jira_key or "")
        name = " ".join(body.name.split())
        notify(user["org_id"], f":new: Proyecto {name} agregado al equipo en Beacon.")
        return {"id": body.id, "name": name, "github_repo": repo, "jira_project": jira_key}

    @app.patch("/projects/{project_id}")
    def patch_project(project_id: str, body: ProjectPatch, user: dict = Depends(current)):
        project_of(user["org_id"], project_id)
        require(user, R.LINK_REPO, project_id)
        if body.github_repo is not None:
            try:
                repo = normalize_repo(body.github_repo) if body.github_repo.strip() else None
            except ValueError as e:
                raise HTTPException(400, str(e))
            db.execute("UPDATE projects SET github_repo = ? WHERE org_id = ? AND id = ?", (repo, user["org_id"], project_id))
            db.audit(user["org_id"], user, "repositorio de GitHub vinculado", project_id, repo or "ninguno")
        if body.jira_project is not None:
            try:
                key = normalize_project(body.jira_project) if body.jira_project.strip() else None
            except ValueError as e:
                raise HTTPException(400, str(e))
            db.execute("UPDATE projects SET jira_project = ? WHERE org_id = ? AND id = ?", (key, user["org_id"], project_id))
            db.audit(user["org_id"], user, "proyecto de Jira vinculado", project_id, key or "ninguno")
        if body.name:
            with db.transaction():
                same_name(user["org_id"], body.name, project_id)
                db.execute("UPDATE projects SET name = ? WHERE org_id = ? AND id = ?", (" ".join(body.name.split()), user["org_id"], project_id))
        return {"status": "ok"}

    @app.delete("/projects/{project_id}")
    def delete_project(project_id: str, user: dict = Depends(admin)):
        project_of(user["org_id"], project_id)
        db.execute("DELETE FROM memberships WHERE org_id = ? AND project_id = ?", (user["org_id"], project_id))
        db.execute("DELETE FROM projects WHERE org_id = ? AND id = ?", (user["org_id"], project_id))
        db.audit(user["org_id"], user, "proyecto eliminado", project_id)
        return {"status": "ok"}

    @app.put("/projects/{project_id}/members/{user_id}")
    def set_member(project_id: str, user_id: int, body: MemberBody, user: dict = Depends(current)):
        project_of(user["org_id"], project_id)
        require(user, R.MANAGE_MEMBERS, project_id)
        wanted = body.roles if body.roles is not None else ([body.role] if body.role else [])
        unknown = [r for r in wanted if r not in R.ROLES]
        if unknown or not wanted:
            raise HTTPException(400, f"Rol desconocido o vacío. Usa uno o más de: {', '.join(R.ROLES)}.")
        roles = R.role_list(wanted)
        target = db.one("SELECT * FROM users WHERE id = ? AND org_id = ? AND active = 1", (user_id, user["org_id"]))
        if not target:
            raise HTTPException(404, "Usuario no encontrado.")
        with db.transaction():
            if R.needs_seat(roles):
                require_seat(user["org_id"], user_id)
            db.execute("INSERT INTO memberships (org_id, project_id, user_id, role) VALUES (?,?,?,?) "
                       "ON CONFLICT (org_id, project_id, user_id) DO UPDATE SET role = excluded.role",
                       (user["org_id"], project_id, user_id, R.encode(roles)))
        labels = ", ".join(R.LABELS[r] for r in roles)
        db.audit(user["org_id"], user, "roles asignados", project_id, f"{target['name']}: {R.encode(roles)}")
        notify(user["org_id"], f":busts_in_silhouette: {target['name']} tiene ahora {'los roles' if len(roles) > 1 else 'el rol'} {labels} en {project_id}.")
        return {"status": "ok"}

    @app.delete("/projects/{project_id}/members/{user_id}")
    def remove_member(project_id: str, user_id: int, user: dict = Depends(current)):
        project_of(user["org_id"], project_id)
        require(user, R.MANAGE_MEMBERS, project_id)
        target = db.one("SELECT name FROM users WHERE id = ? AND org_id = ?", (user_id, user["org_id"]))
        db.execute("DELETE FROM memberships WHERE org_id = ? AND project_id = ? AND user_id = ?", (user["org_id"], project_id, user_id))
        db.audit(user["org_id"], user, "rol quitado", project_id, target["name"] if target else str(user_id))
        return {"status": "ok"}

    # --- audit
    @app.post("/audit", status_code=201)
    def post_audit(body: AuditBody, user: dict = Depends(current)):
        """Events that Beacon Local reports (queries, syncs, deletions). Without the question text or any code."""
        db.audit(user["org_id"], user, body.action, body.project_id, body.detail, source="local")
        if body.action in _NOTIFY_LOCAL:
            notify(user["org_id"], f"{_NOTIFY_LOCAL[body.action]} {user['name']}: {body.action} en {body.project_id or 'Beacon'}.")
        return {"status": "ok"}

    @app.get("/audit")
    def get_audit(project_id: Optional[str] = None, limit: int = 100, user: dict = Depends(current)):
        limit = max(1, min(limit, 500))
        if project_id:
            require(user, R.VIEW_AUDIT, project_id)
            rows = db.query("SELECT * FROM audit WHERE org_id = ? AND project_id = ? ORDER BY ts DESC LIMIT ?",
                            (user["org_id"], project_id, limit))
        elif user["admin"]:
            rows = db.query("SELECT * FROM audit WHERE org_id = ? ORDER BY ts DESC LIMIT ?", (user["org_id"], limit))
        else:
            visible = [p for p in user["roles"] if R.can(user, R.VIEW_AUDIT, p)]
            if not visible:
                raise HTTPException(403, "Tu rol no permite ver la auditoría.")
            marks = ",".join("?" * len(visible))
            rows = db.query(f"SELECT * FROM audit WHERE org_id = ? AND project_id IN ({marks}) ORDER BY ts DESC LIMIT ?",
                            (user["org_id"], *visible, limit))
        return {"events": rows}

    # --- GitHub (metadata of issues and commits)
    def github_for(user: dict, project_id: str):
        project = project_of(user["org_id"], project_id)
        require(user, R.ASK, project_id)
        if not project["github_repo"]:
            raise HTTPException(409, "El proyecto no tiene un repositorio de GitHub vinculado.")
        org = db.one("SELECT github_token FROM orgs WHERE id = ?", (user["org_id"],))
        return hub.github_factory(org["github_token"]), project["github_repo"]

    def github_call(fn):
        try:
            return fn()
        except GitHubError as e:
            raise HTTPException(e.status, str(e))

    def tracker_for(user: dict, project_id: str):
        """The project's backlog: Jira if it has a Jira project and the organization connected Jira, otherwise GitHub."""
        project = project_of(user["org_id"], project_id)
        require(user, R.ASK, project_id)
        org = db.one("SELECT * FROM orgs WHERE id = ?", (user["org_id"],))
        if project["jira_project"] and org["jira_token"]:
            return "jira", hub.jira_factory(org["jira_site"], org["jira_email"], org["jira_token"]), project["jira_project"]
        if project["github_repo"]:
            return "github", hub.github_factory(org["github_token"]), project["github_repo"]
        raise HTTPException(409, "El proyecto no tiene un backlog vinculado (repositorio de GitHub o proyecto de Jira).")

    def tracker_call(fn):
        try:
            return fn()
        except (GitHubError, JiraError) as e:
            raise HTTPException(e.status, str(e))

    def login_of(person: dict, source: str) -> Optional[str]:
        return person["jira_user"] if source == "jira" else person["github_login"]

    @app.get("/projects/{project_id}/issues")
    def project_issues(project_id: str, mine: bool = False, assignee_id: Optional[int] = None, state: str = "open",
                       user: dict = Depends(current)):
        """Open issues of the project's backlog: all, the person's own (mine) or another member's (assignee_id)."""
        source, client, where = tracker_for(user, project_id)
        person = user
        if assignee_id is not None:
            person = db.one("SELECT * FROM users WHERE id = ? AND org_id = ?", (assignee_id, user["org_id"]))
            if not person:
                raise HTTPException(404, "Usuario no encontrado.")
        login = login_of(person, source) if (mine or assignee_id is not None) else None
        if (mine or assignee_id is not None) and not login:
            return {"source": source, "where": where, "issues": [], "needs_login": True, "person": person["name"]}
        closed = state == "closed"
        if source == "github":
            issues = tracker_call(lambda: client.issues(where, assignee=login, state="closed" if closed else "open"))
        else:
            issues = tracker_call(lambda: client.issues(where, assignee=login, done=closed))
        return {"source": source, "where": where, "issues": issues, "person": person["name"] if assignee_id is not None else None}

    @app.get("/projects/{project_id}/issues/{ref}")
    def project_issue(project_id: str, ref: str, user: dict = Depends(current)):
        source, client, where = tracker_for(user, project_id)
        if source == "github":
            if not ref.lstrip("#").isdigit():
                raise HTTPException(400, "Número de issue de GitHub no válido.")
            return tracker_call(lambda: client.issue(where, int(ref.lstrip("#"))))
        return tracker_call(lambda: client.issue(ref))

    @app.post("/projects/{project_id}/issues/{ref}/comment")
    def comment_issue(project_id: str, ref: str, body: CommentBody, user: dict = Depends(current)):
        """Writes in the backlog: a comment on the issue (for example, Beacon's answer to «where do I start?»)."""
        source, client, where = tracker_for(user, project_id)
        text = body.body.strip() + f"\n\n— Publicado desde Beacon por {user['name']}"
        if source == "github":
            if not ref.lstrip("#").isdigit():
                raise HTTPException(400, "Número de issue de GitHub no válido.")
            url = tracker_call(lambda: client.comment(where, int(ref.lstrip("#")), text))
        else:
            url = tracker_call(lambda: client.comment(ref, text))
        db.audit(user["org_id"], user, "comentario en la issue", project_id, ref)
        return {"url": url}

    @app.get("/projects/{project_id}/board")
    def project_board(project_id: str, user: dict = Depends(current)):
        """Product backlog, sprint backlog and Kanban columns, read from Jira or GitHub. Beacon does not move cards."""
        source, client, where = tracker_for(user, project_id)
        data = tracker_call(lambda: client.board(where))
        return {"source": source, "where": where, **data, "columns": B.columns(data["issues"]), "summary": B.summary(data)}

    @app.post("/projects/{project_id}/board/slack")
    def board_to_slack(project_id: str, user: dict = Depends(current)):
        """Posts the sprint's progress in the team's Slack channel (Product Owner, Scrum Master or tech lead)."""
        project = project_of(user["org_id"], project_id)
        require(user, R.SYNC, project_id)
        org = db.one("SELECT slack_webhook FROM orgs WHERE id = ?", (user["org_id"],))
        if not org["slack_webhook"]:
            raise HTTPException(409, "La organización no tiene Slack conectado.")
        source, client, where = tracker_for(user, project_id)
        data = tracker_call(lambda: client.board(where))
        try:
            hub.slack_factory(org["slack_webhook"]).send(B.slack_text(project["name"], data, B.summary(data)))
        except SlackError as e:
            raise HTTPException(502, str(e))
        db.audit(user["org_id"], user, "avance del sprint enviado a Slack", project_id)
        return {"status": "ok"}

    @app.post("/projects/{project_id}/slack")
    def share_in_slack(project_id: str, body: SlackMessage, user: dict = Depends(current)):
        """Shares a message in the organization's Slack channel, on the person's explicit request."""
        project_of(user["org_id"], project_id)
        require(user, R.ASK, project_id)
        org = db.one("SELECT slack_webhook FROM orgs WHERE id = ?", (user["org_id"],))
        if not org["slack_webhook"]:
            raise HTTPException(409, "La organización no tiene Slack conectado.")
        try:
            hub.slack_factory(org["slack_webhook"]).send(f"*{user['name']}* compartió desde Beacon ({project_id}):\n{body.text}")
        except SlackError as e:
            raise HTTPException(502, str(e))
        db.audit(user["org_id"], user, "compartido en Slack", project_id)
        return {"status": "ok"}

    @app.post("/projects/{project_id}/verifications")
    def sign_verification(project_id: str, body: VerificationBody, user: dict = Depends(current)):
        """Signs that a tech lead verified a document or an answer. The Hub receives only a digest of the content,
        never the content; Beacon Local keeps the text and checks it against this signature."""
        project_of(user["org_id"], project_id)
        require(user, R.VERIFY, project_id)
        ts = time.time()
        db.execute("INSERT INTO verifications (org_id, project_id, kind, ref, digest, user_id, ts) VALUES (?,?,?,?,?,?,?)",
                   (user["org_id"], project_id, body.kind, body.ref, body.digest, user["id"], ts))
        db.audit(user["org_id"], user, "documento verificado" if body.kind == "doc" else "respuesta verificada", project_id, body.ref[:200])
        token = sign_token(hub.key, {"typ": "verification", "org": user["org_id"], "project": project_id, "kind": body.kind,
                                     "ref": body.ref, "digest": body.digest, "reviewer": user["name"], "iat": int(ts),
                                     "exp": int(ts) + 3650 * 86400})
        return {"token": token, "reviewer": user["name"]}

    @app.get("/projects/{project_id}/verifications/summary")
    def verification_summary(project_id: str, user: dict = Depends(current)):
        project_of(user["org_id"], project_id)
        require(user, R.ASK, project_id)
        rows = db.query("SELECT kind, COUNT(DISTINCT ref) AS n FROM verifications WHERE org_id = ? AND project_id = ? GROUP BY kind",
                        (user["org_id"], project_id))
        return {r["kind"]: r["n"] for r in rows}

    @app.get("/projects/{project_id}/github/issues")
    def github_issues(project_id: str, mine: bool = False, user: dict = Depends(current)):
        gh, repo = github_for(user, project_id)
        if mine and not user["github_login"]:
            return {"repo": repo, "issues": [], "needs_github_login": True}
        issues = github_call(lambda: gh.issues(repo, assignee=user["github_login"] if mine else None))
        return {"repo": repo, "issues": issues}

    @app.get("/projects/{project_id}/github/issues/{number}")
    def github_issue(project_id: str, number: int, user: dict = Depends(current)):
        gh, repo = github_for(user, project_id)
        return github_call(lambda: gh.issue(repo, number))

    @app.post("/projects/{project_id}/github/people")
    def github_people(project_id: str, body: PeopleBody, user: dict = Depends(current)):
        """GitHub logins of people known only by their name in git (to show their profile photo). Cached per repository;
        if GitHub stops answering (for example, its search limit), the rest is left unresolved and retried later."""
        gh, repo = github_for(user, project_id)
        out = {}
        for name in dict.fromkeys(n.strip()[:100] for n in body.names if n.strip()):
            key = (repo, name.lower())
            if key not in hub.people_logins:
                try:
                    hub.people_logins[key] = gh.login_for_name(repo, name)
                except GitHubError:
                    break  # the names left out are asked again later
            out[name] = hub.people_logins[key]
        return {"logins": out}

    @app.get("/projects/{project_id}/github/activity")
    def github_activity(project_id: str, author: Optional[str] = None, assignee_id: Optional[int] = None, user: dict = Depends(current)):
        gh, repo = github_for(user, project_id)
        if assignee_id is not None:
            person = db.one("SELECT github_login FROM users WHERE id = ? AND org_id = ?", (assignee_id, user["org_id"]))
            if not person:
                raise HTTPException(404, "Usuario no encontrado.")
            if not person["github_login"]:
                return {"repo": repo, "commits": [], "needs_login": True}
            author = person["github_login"]
        return {"repo": repo, "commits": github_call(lambda: gh.commits(repo, author=author))}

    # --- provider overview (Almenara): customers, revenue and installations; never code, questions or people's emails
    def operator(authorization: str = Header(default="")) -> dict:
        try:
            claims = verify_token(hub.public_key, authorization.removeprefix("Bearer ").strip(), "operator")
        except InvalidTokenError as e:
            raise HTTPException(401, f"Sesión inválida: {e}")
        op = db.one("SELECT id, email, name FROM operators WHERE id = ?", (claims["sub"],))
        if not op:
            raise HTTPException(401, "La cuenta de operador no existe.")
        return op

    @app.post("/ops/login")
    def ops_login(body: LoginBody):
        key = "ops:" + body.email.strip().lower()
        if wait := throttle.wait(key):
            raise _locked_out(wait)
        op = db.one("SELECT * FROM operators WHERE email = ?", (body.email.strip().lower(),))
        if not op or not verify_password(body.password, op["password_hash"]):
            throttle.failed(key)
            raise HTTPException(401, "Correo o contraseña incorrectos.")
        throttle.succeeded(key)
        token = sign_token(hub.key, {"typ": "operator", "sub": op["id"], "exp": int(time.time()) + OPERATOR_TTL})
        return {"session": token, "operator": {"name": op["name"], "email": op["email"]}}

    @app.get("/ops/overview")
    def ops_overview(op: dict = Depends(operator)):
        now = time.time()
        clients = []
        for org in db.query("SELECT * FROM orgs ORDER BY name"):
            s = org_summary(org)
            inst = db.query("SELECT last_seen, version FROM instances WHERE org_id = ? AND revoked = 0", (org["id"],))
            status = "expired" if s["expired"] else "trial" if org["plan"] == "trial" else "active"
            contact = db.one("SELECT name FROM users WHERE org_id = ? AND is_admin = 1 AND active = 1 ORDER BY id", (org["id"],))
            clients.append({
                "id": org["id"], "name": org["name"], "status": status, "plan_label": s["plan_label"], "seats": s["seats"],
                "seats_used": s["seats_used"], "free_users": s["free_users"], "created": org["created"],
                "monthly_total": s["monthly_total"] if status == "active" else 0,
                "contribution": contribution(s["monthly_total"]) if status == "active" else 0,
                "period_end": org["period_end"], "days_left": s["days_left"], "contact": contact["name"] if contact else "",
                "projects": db.one("SELECT COUNT(*) AS n FROM projects WHERE org_id = ?", (org["id"],))["n"],
                "instances": len(inst), "online": sum(1 for i in inst if i["last_seen"] and now - i["last_seen"] < ONLINE_WINDOW),
                "versions": sorted({i["version"] for i in inst if i["version"]}),
                "last_activity": db.one("SELECT MAX(ts) AS ts FROM audit WHERE org_id = ?", (org["id"],))["ts"],
                "uses_7d": db.one("SELECT COUNT(*) AS n FROM audit WHERE org_id = ? AND source = 'local' AND ts >= ?",
                                  (org["id"], now - 7 * 86400))["n"],
                "integrations": [n for n, on in (("GitHub", s["github_connected"]), ("Jira", s["jira_connected"]),
                                                 ("Slack", s["slack_connected"])) if on],
            })
        paying = [c for c in clients if c["status"] == "active"]
        mrr, margin = sum(c["monthly_total"] for c in paying), sum(c["contribution"] for c in paying)
        marks = ",".join("?" * len(COMMERCIAL_EVENTS))
        events = db.query(f"SELECT a.ts, a.action, a.detail, o.name AS org FROM audit a JOIN orgs o ON o.id = a.org_id "
                          f"WHERE a.action IN ({marks}) ORDER BY a.ts DESC LIMIT 30", COMMERCIAL_EVENTS)
        totals = {
            "paying": len(paying), "trials": sum(c["status"] == "trial" for c in clients),
            "expired": sum(c["status"] == "expired" for c in clients), "mrr": mrr, "contribution": margin,
            "fixed_costs": FIXED_COSTS, "result": margin - FIXED_COSTS,
            "seats_sold": sum(c["seats"] for c in paying), "seats_used": sum(c["seats_used"] for c in paying),
            "instances": sum(c["instances"] for c in clients), "online": sum(c["online"] for c in clients),
            "renewals_7d": sum(1 for c in paying if c["days_left"] <= 7),
            "break_even_15": -(-FIXED_COSTS // contribution(monthly_total(15))),
        }
        return {"operator": op["name"], "totals": totals, "clients": clients, "events": events}

    # Public site and customer portal, after every API route so they never shadow one.
    if web_dir:
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return app


def default_app() -> FastAPI:
    return create_app(Hub(Path(os.environ.get("BEACON_HUB_DATA", "hub-data"))), default_web_dir())
