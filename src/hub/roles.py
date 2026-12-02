"""Roles per project (Scrum plus the rest of the company) and what each one may do. Shared by the Hub and Beacon Local.

A person may hold several roles in the same project, like tags: a tech lead who also develops has both, and may do
what either allows."""

PRODUCT_OWNER = "product_owner"
SCRUM_MASTER = "scrum_master"
TECH_LEAD = "tech_lead"      # the senior who reviews and corrects what the AI drafts
DEVELOPER = "developer"
QA = "qa"
SUPPORT = "support"          # answers customers: plain-language explanations, no code
PRODUCT = "product"          # analysts and designers: what the system does, in business terms
SECURITY = "security"        # reviews access and who did what
OBSERVER = "observer"        # management or stakeholders: plain language, no individual metrics
ROLES = (PRODUCT_OWNER, SCRUM_MASTER, TECH_LEAD, DEVELOPER, QA, SUPPORT, PRODUCT, SECURITY, OBSERVER)
LABELS = {PRODUCT_OWNER: "Product Owner", SCRUM_MASTER: "Scrum Master", TECH_LEAD: "Líder técnico", DEVELOPER: "Desarrollador",
          QA: "QA", SUPPORT: "Soporte", PRODUCT: "Producto", SECURITY: "Seguridad", OBSERVER: "Observador"}

# Collaborators: their answers are explained without code, they cannot use the code tools and they are not billed.
PLAIN_LANGUAGE = frozenset({SUPPORT, PRODUCT, OBSERVER})

# Actions on a project. The organization administrator may do all of them, plus everything that is not tied to a
# project (people, projects, license, model server, disk space).
ASK = "ask"                    # ask questions, read docs, see issues and team activity
CODE = "code"                  # tools that show or analyze code: where to start, impact, errors, history, review
SYNC = "sync"                  # sync the index and documentation, automatic watcher
VIEW_AUDIT = "view_audit"      # see who did what in the project
MANAGE_MEMBERS = "manage_members"  # assign role tags: only the organization administrator, who contracts the seats
LINK_REPO = "link_repo"        # change the GitHub repository linked to the project
VERIFY = "verify"              # correct and verify generated documentation and answers

PERMISSIONS = {
    PRODUCT_OWNER: {ASK, CODE, SYNC, VIEW_AUDIT, LINK_REPO},
    SCRUM_MASTER: {ASK, CODE, SYNC, VIEW_AUDIT},
    TECH_LEAD: {ASK, CODE, SYNC, VIEW_AUDIT, VERIFY},
    DEVELOPER: {ASK, CODE},
    QA: {ASK, CODE},
    SUPPORT: {ASK},
    PRODUCT: {ASK},
    SECURITY: {ASK, CODE, VIEW_AUDIT},
    OBSERVER: {ASK},
}


def role_list(value) -> list[str]:
    """A person's roles in a project, in canonical order. Accepts a list, a comma-separated text or a single role."""
    if not value:
        return []
    items = value.split(",") if isinstance(value, str) else value
    return [r for r in ROLES if r in items]


def encode(roles) -> str:
    return ",".join(role_list(roles))


def is_collaborator(roles) -> bool:
    """Only collaborator roles: answers without code, no code tools and no paid seat."""
    found = role_list(roles)
    return bool(found) and all(r in PLAIN_LANGUAGE for r in found)


def needs_seat(roles) -> bool:
    return any(r not in PLAIN_LANGUAGE for r in role_list(roles))


def actions_of(roles) -> set[str]:
    return set().union(*(PERMISSIONS[r] for r in role_list(roles))) if role_list(roles) else set()


def can(claims: dict, action: str, project_id: str | None = None) -> bool:
    """Whether the person in `claims` (session claims: admin, roles) may do `action` on `project_id`."""
    if claims.get("admin"):
        return True
    if project_id is None:
        return False
    return action in actions_of((claims.get("roles") or {}).get(project_id))
