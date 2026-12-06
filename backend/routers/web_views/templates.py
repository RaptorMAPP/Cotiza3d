"""
Configuración de plantillas Jinja2 y filtros globales bilingües para la capa Web de Cotiza3D.
"""

from datetime import timedelta
from pathlib import Path
from typing import Any
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context

from backend.services.i18n import I18nService
from backend.services.pdf_styles import format_clp

templates_path = Path(__file__).resolve().parent.parent.parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_path))


def _ctx_lang(ctx: Any) -> str:
    """Extrae el idioma resuelto desde el contexto de la solicitud actual."""
    req = ctx.get("request")
    state_lang = getattr(getattr(req, "state", None), "lang", None) if req else None
    if state_lang:
        return state_lang
    return I18nService.resolve_lang(req, "es")


def _ctx_currency(ctx: Any) -> str:
    """Extrae el código de moneda activa desde el perfil asociado a la solicitud."""
    req = ctx.get("request")
    profile = getattr(getattr(req, "state", None), "profile", None) if req else None
    return getattr(profile, "currency_code", "CLP") or "CLP"


@pass_context
def jinja_tr(ctx: Any, key: str) -> str:
    """Traduce una clave i18n en plantillas Jinja2 según el idioma activo."""
    return I18nService.translate(key, _ctx_lang(ctx))


@pass_context
def jinja_tr_status(ctx: Any, status_value: str) -> str:
    """Traduce etiquetas de estado comercial en plantillas Jinja2."""
    return I18nService.translate_status(status_value, _ctx_lang(ctx))


@pass_context
def jinja_format_money(ctx: Any, amount: Any) -> str:
    """Formatea un monto según la moneda configurada en el perfil del taller."""
    return I18nService.format_money(amount, _ctx_currency(ctx))


# Registrar filtros y globales en Jinja2
templates.env.filters["format_clp"] = jinja_format_money
templates.env.filters["format_raw_clp"] = format_clp
templates.env.globals["timedelta"] = timedelta
templates.env.globals["tr"] = jinja_tr
templates.env.globals["tr_status"] = jinja_tr_status
templates.env.globals["get_i18n_dicts"] = I18nService.get_all_dictionaries
