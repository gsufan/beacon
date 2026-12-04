"""Validation errors in plain Spanish, shared by Beacon Hub and Beacon Local.

FastAPI rejects invalid input with a list of technical messages in English. This turns them into one sentence per
field that names the field and its limit, so the interface can show it as it is."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# Fields people type, with the article, as they appear in the sentence. Unknown fields fall back to their name.
LABELS = {
    "name": "El nombre", "org_name": "El nombre de la organización", "email": "El correo", "password": "La contraseña",
    "code": "El código de invitación", "question": "La pregunta", "answer": "La respuesta", "comment": "El comentario",
    "title": "El título", "why": "El motivo", "link": "El enlace", "files": "La lista de archivos", "content": "El documento",
    "trace": "El error", "file_path": "La ruta del archivo", "start_line": "La línea inicial", "end_line": "La línea final",
    "base": "La rama base", "person": "La persona", "targets": "La lista de funciones", "id": "El identificador",
    "repo_url": "La URL del repositorio", "repo_path": "La ruta del repositorio", "host": "La dirección del servidor",
    "github_login": "El usuario de GitHub", "jira_user": "El usuario de Jira", "github_repo": "El repositorio de GitHub",
    "jira_project": "La clave del proyecto de Jira", "seats": "La cantidad de cupos", "url": "La dirección",
    "site": "El sitio de Jira", "token": "El token", "webhook": "El webhook de Slack", "text": "El texto",
    "body": "El texto", "llm_num_ctx": "La ventana de contexto", "top_k": "La cantidad de fragmentos",
    "names": "La lista de personas", "issues": "La lista de issues", "commits": "La lista de commits",
}
# What a valid value looks like, for fields with a format.
FORMATS = {
    "github_login": "solo letras, números y guiones, hasta 39 caracteres",
    "id": "letras, números, «.», «_» o «-», hasta 64, empezando con letra o número",
    "language": "«es» o «en»",
}


def _label(loc) -> str:
    field = next((str(p) for p in reversed(loc) if isinstance(p, str)), "")
    return LABELS.get(field, f"El campo «{field}»" if field else "La solicitud"), field


def message(error: dict) -> str:
    label, field = _label(error.get("loc", ()))
    kind, ctx = error.get("type", ""), error.get("ctx") or {}
    if kind == "missing":
        return f"Falta {label[0].lower() + label[1:]}."
    if kind == "string_too_short":
        n = ctx.get("min_length", 1)
        return f"{label} no puede quedar en blanco." if n <= 1 else f"{label} debe tener al menos {n} caracteres."
    if kind == "string_too_long":
        return f"{label} admite hasta {ctx.get('max_length')} caracteres."
    if kind == "too_long":
        return f"{label} admite como máximo {ctx.get('max_length')} elementos."
    if kind == "too_short":
        return f"{label} necesita al menos {ctx.get('min_length')} elemento(s)."
    if kind in ("greater_than_equal", "greater_than"):
        return f"{label} debe ser al menos {ctx.get('ge', ctx.get('gt'))}."
    if kind in ("less_than_equal", "less_than"):
        return f"{label} debe ser como máximo {ctx.get('le', ctx.get('lt'))}."
    if kind in ("int_parsing", "int_type", "int_from_float"):
        return f"{label} debe ser un número entero."
    if kind == "string_pattern_mismatch":
        hint = FORMATS.get(field)
        return f"{label} tiene un formato no válido" + (f": {hint}." if hint else ".")
    if kind == "json_invalid":
        return "La solicitud no es un JSON válido."
    if kind == "value_error":
        return str(ctx.get("error") or error.get("msg", "")).removeprefix("Value error, ")
    return f"{label} no es válido."


def install(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _spanish(request: Request, exc: RequestValidationError):
        msgs = list(dict.fromkeys(message(e) for e in exc.errors()))
        return JSONResponse({"detail": " ".join(msgs)}, status_code=422)
