"""
Controlador Web para el Asistente Inicial (/setup), Bloqueo Local Opcional (/login)
y Edición de Perfil Corporativo desde Parámetros.
"""

from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.profile import UserProfile
from backend.routers.web_views.templates import templates
from backend.schemas.profile import ProfileSetupInput, SUPPORTED_CURRENCIES, SUPPORTED_LANGUAGES
from backend.services.i18n import I18nService
from backend.services.profile_service import ProfileService

setup_router = APIRouter()
SESSION_COOKIE_NAME = "cotiza3d_session"


class SetupOnboardingRedirect(Exception):
    """Señaliza que una instalación limpia requiere completar /setup antes de operar."""


class LocalLoginRedirect(Exception):
    """Señaliza que el bloqueo local por contraseña está activo y requiere /login."""


def guard_and_attach_context(request: Request, db: Session = Depends(get_db)) -> None:
    """
    Verifica el resguardo de migración y autenticación opcional en rutas web,
    inyectando el perfil activo y el idioma resuelto en request.state.
    """
    guarded = ProfileService.ensure_migration_guard(db)
    if guarded is None and request.method == "GET":
        raise SetupOnboardingRedirect()

    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    if guarded is not None and not ProfileService.is_session_valid(session_token, guarded):
        raise LocalLoginRedirect()

    profile = guarded or ProfileService.get_active_profile(db)
    request.state.profile = profile
    request.state.lang = I18nService.resolve_lang(request, profile.default_language)


async def _process_logo_upload(logo_file: Optional[UploadFile]) -> Optional[str]:
    """Procesa de forma asíncrona la subida opcional de logotipo corporativo."""
    if not logo_file or not logo_file.filename:
        return None
    content = await logo_file.read()
    return ProfileService.save_logo_bytes(logo_file.filename, content)


def _apply_profile_cookies(response: RedirectResponse, profile: UserProfile) -> RedirectResponse:
    """Sincroniza cookies de idioma y sesión firmada tras configurar o editar el perfil."""
    response.set_cookie("app_lang", profile.default_language, max_age=31536000, path="/", samesite="lax")
    if profile.require_login and profile.password_hash:
        token = ProfileService.build_session_token(profile)
        response.set_cookie(SESSION_COOKIE_NAME, token, max_age=2592000, path="/", httponly=True, samesite="lax")
    else:
        response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return response


@setup_router.get("/setup", response_class=HTMLResponse)
def setup_view(request: Request, db: Session = Depends(get_db)):
    """Renderiza la pantalla de bienvenida e instalación inicial (/setup)."""
    existing = ProfileService.ensure_migration_guard(db)
    if existing and existing.require_login:
        token = request.cookies.get(SESSION_COOKIE_NAME)
        if not ProfileService.is_session_valid(token, existing):
            return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    profile = existing or ProfileService.get_active_profile(db)
    request.state.profile = profile
    request.state.lang = I18nService.resolve_lang(request, profile.default_language)
    return templates.TemplateResponse(
        request=request,
        name="setup.html",
        context={
            "profile": profile,
            "currencies": SUPPORTED_CURRENCIES,
            "languages": SUPPORTED_LANGUAGES,
            "active_tab": "setup",
            "page_title": "Configuración Inicial - Cotiza3D",
        }
    )


@setup_router.post("/setup")
async def submit_setup_form(
    request: Request,
    brand_name: str = Form("Cotiza3D"),
    admin_name: str = Form("Administrador"),
    admin_email: str = Form("admin@example.com"),
    password: Optional[str] = Form(None),
    require_login: bool = Form(False),
    currency_code: str = Form("CLP"),
    default_language: str = Form("es"),
    infill_factor: str = Form("0.35"),
    logo_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    """Guarda el perfil inicial del taller y redirige a la estación de cotización."""
    existing = db.query(UserProfile).order_by(UserProfile.id).first()
    if existing and existing.require_login:
        if not ProfileService.is_session_valid(request.cookies.get(SESSION_COOKIE_NAME), existing):
            return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    payload = ProfileSetupInput(
        brand_name=brand_name,
        admin_name=admin_name,
        admin_email=admin_email,
        password=password,
        require_login=require_login,
        currency_code=currency_code,
        default_language=default_language,
        infill_factor=infill_factor,
    )
    logo_path = await _process_logo_upload(logo_file)
    profile = ProfileService.upsert_profile(db, payload, logo_path=logo_path)
    redirect = RedirectResponse(url="/cotizador", status_code=status.HTTP_303_SEE_OTHER)
    return _apply_profile_cookies(redirect, profile)


@setup_router.get("/login", response_class=HTMLResponse)
def login_view(request: Request, error: Optional[str] = None, db: Session = Depends(get_db)):
    """Pantalla de desbloqueo local cuando require_login está habilitado."""
    profile = ProfileService.get_active_profile(db)
    request.state.profile = profile
    request.state.lang = I18nService.resolve_lang(request, profile.default_language)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "profile": profile,
            "login_error": error == "1",
            "active_tab": "login",
            "page_title": f"Acceso Local - {profile.brand_name}",
        }
    )


@setup_router.post("/login")
def submit_login_form(
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Verifica las credenciales del administrador local e inicia sesión firmada."""
    profile = ProfileService.ensure_migration_guard(db)
    if not profile:
        return RedirectResponse(url="/setup", status_code=status.HTTP_303_SEE_OTHER)

    email_ok = email.strip().lower() == (profile.admin_email or "").strip().lower()
    if not email_ok or not ProfileService.verify_password(password, profile.password_hash):
        return RedirectResponse(url="/login?error=1", status_code=status.HTTP_303_SEE_OTHER)

    redirect = RedirectResponse(url="/cotizador", status_code=status.HTTP_303_SEE_OTHER)
    return _apply_profile_cookies(redirect, profile)


@setup_router.post("/logout")
def logout_action():
    """Cierra la sesión local eliminando la cookie de autenticación."""
    redirect = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    redirect.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return redirect


@setup_router.post("/parametros/perfil", dependencies=[Depends(guard_and_attach_context)])
async def update_profile_from_parameters(
    brand_name: str = Form("Cotiza3D"),
    admin_name: str = Form("Administrador"),
    admin_email: str = Form("admin@example.com"),
    password: Optional[str] = Form(None),
    require_login: bool = Form(False),
    currency_code: str = Form("CLP"),
    default_language: str = Form("es"),
    infill_factor: str = Form("0.35"),
    remove_logo: bool = Form(False),
    logo_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    """Actualiza el perfil de marca, logotipo, moneda, idioma y factor STL desde Parámetros."""
    payload = ProfileSetupInput(
        brand_name=brand_name,
        admin_name=admin_name,
        admin_email=admin_email,
        password=password,
        require_login=require_login,
        currency_code=currency_code,
        default_language=default_language,
        infill_factor=infill_factor,
    )
    logo_path = await _process_logo_upload(logo_file)
    profile = ProfileService.upsert_profile(db, payload, logo_path=logo_path, remove_logo=remove_logo)
    redirect = RedirectResponse(url="/parametros?saved=1#perfil", status_code=status.HTTP_303_SEE_OTHER)
    return _apply_profile_cookies(redirect, profile)
