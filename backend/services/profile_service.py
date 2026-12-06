"""
Servicio de Gestión del Perfil Local de Taller, Onboarding y Autenticación Opcional.
Incluye resguardo de migración no destructivo para bases de datos con cotizaciones previas.
"""

import hashlib
import hmac
import io
import secrets
from pathlib import Path
from typing import Any, Optional
from sqlalchemy.orm import Session

from backend.config import settings
from backend.logger import logger
from backend.models.profile import UserProfile
from backend.models.quote import Cotizacion
from backend.schemas.profile import ProfileSetupInput
from backend.services.parameter_service import ParameterService

ALLOWED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_LOGO_BYTES = 5 * 1024 * 1024


def _try_passlib_context() -> Any:
    """Obtiene el contexto bcrypt de passlib si se encuentra disponible en el entorno."""
    try:
        from passlib.context import CryptContext
        return CryptContext(schemes=["bcrypt"], deprecated="auto")
    except Exception:
        return None


class ProfileService:
    """Administra la configuración inicial (/setup), logotipo corporativo y bloqueo local opcional."""

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """Genera un hash seguro con passlib/bcrypt (o PBKDF2-SHA256 si bcrypt no está cargado)."""
        ctx = _try_passlib_context()
        if ctx is not None:
            try:
                return ctx.hash(plain_password)
            except Exception as exc:
                logger.debug("Fallback de passlib a PBKDF2 local: %s", exc)
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return f"pbkdf2_sha256${salt}${digest.hex()}"

    @staticmethod
    def verify_password(plain_password: str, password_hash: Optional[str]) -> bool:
        """Verifica una contraseña en texto plano contra el hash almacenado."""
        if not password_hash or not plain_password:
            return False
        if password_hash.startswith("pbkdf2_sha256$"):
            parts = password_hash.split("$")
            if len(parts) != 3:
                return False
            digest = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), parts[1].encode("utf-8"), 200_000)
            return hmac.compare_digest(digest.hex(), parts[2])
        ctx = _try_passlib_context()
        if ctx is not None:
            try:
                return bool(ctx.verify(plain_password, password_hash))
            except Exception:
                return False
        return False

    @staticmethod
    def build_session_token(profile: UserProfile) -> str:
        """Construye un token HMAC firmado para la cookie de bloqueo de sesión local."""
        payload = f"{profile.id}:{profile.admin_email}:{profile.password_hash or ''}"
        return hmac.new(settings.SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()

    @classmethod
    def is_session_valid(cls, token: Optional[str], profile: UserProfile) -> bool:
        """Comprueba si la cookie de sesión local coincide con el perfil activo."""
        if not profile.require_login or not profile.password_hash:
            return True
        if not token:
            return False
        expected = cls.build_session_token(profile)
        return hmac.compare_digest(token, expected)

    @staticmethod
    def _seed_silent_migration_profile(db: Session) -> UserProfile:
        """Crea silenciosamente un perfil por defecto cuando ya existen cotizaciones históricas."""
        rates = ParameterService.get_or_create_general_rates(db)
        profile = UserProfile(
            brand_name=rates.nombre_taller or "Cotiza3D",
            admin_name="Administrador",
            admin_email=rates.correo_contacto or "contacto@mitaller3d.com",
            require_login=False,
            currency_code=settings.CURRENCY_CODE or "CLP",
            default_language="es",
            infill_factor=0.35,
            setup_completed=True,
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
        logger.info("Resguardo de migración: UserProfile sembrado automáticamente para base de datos existente.")
        return profile

    @classmethod
    def ensure_migration_guard(cls, db: Session) -> Optional[UserProfile]:
        """
        Retorna el UserProfile activo o aplica el resguardo de migración:
        - Si ya existe UserProfile -> lo retorna.
        - Si UserProfile == 0 pero Cotizacion > 0 -> auto-siembra silenciosamente sin bloquear datos.
        - Si ambos son 0 -> retorna None para redirigir al asistente /setup.
        """
        existing = db.query(UserProfile).order_by(UserProfile.id).first()
        if existing:
            return existing
        if db.query(Cotizacion).count() > 0:
            return cls._seed_silent_migration_profile(db)
        return None

    @classmethod
    def get_active_profile(cls, db: Session) -> UserProfile:
        """Retorna el perfil persistido o una instancia temporal por defecto sin mutar la BD."""
        guarded = cls.ensure_migration_guard(db)
        if guarded:
            return guarded
        return UserProfile(
            brand_name="Cotiza3D",
            admin_name="Administrador",
            admin_email="contacto@mitaller3d.com",
            require_login=False,
            logo_path=cls.detect_existing_logo(),
            currency_code="CLP",
            default_language="es",
            infill_factor=0.35,
            setup_completed=False,
        )

    @staticmethod
    def detect_existing_logo() -> Optional[str]:
        """Verifica si existe un archivo logo.png persistido en el directorio de subidas."""
        logo_file = Path(settings.UPLOADS_DIR) / "logo.png"
        return "/uploads/logo.png" if logo_file.is_file() else None

    @staticmethod
    def save_logo_bytes(filename: str, content: bytes) -> Optional[str]:
        """Valida imagen subida y la persiste normalizada como PNG en ./uploads/logo.png."""
        if not filename or not content or len(content) > MAX_LOGO_BYTES:
            return None
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_LOGO_EXTENSIONS:
            return None
        uploads_dir = Path(settings.UPLOADS_DIR)
        uploads_dir.mkdir(parents=True, exist_ok=True)
        target = uploads_dir / "logo.png"
        try:
            from PIL import Image
            with Image.open(io.BytesIO(content)) as img:
                img.save(target, format="PNG")
        except Exception as exc:
            if ext != ".png":
                logger.warning("Imagen de logo inválida (%s): %s", filename, exc)
                return None
            target.write_bytes(content)
        return "/uploads/logo.png"

    @staticmethod
    def remove_logo_file() -> None:
        """Elimina el archivo de logotipo personalizado si existe en disco."""
        logo_file = Path(settings.UPLOADS_DIR) / "logo.png"
        if logo_file.is_file():
            logo_file.unlink()

    @staticmethod
    def _sync_rates_identity(db: Session, profile: UserProfile) -> None:
        """Sincroniza el nombre de marca y correo principal con las tarifas generales."""
        rates = ParameterService.get_or_create_general_rates(db)
        rates.nombre_taller = profile.brand_name
        rates.correo_contacto = profile.admin_email
        db.commit()

    @classmethod
    def upsert_profile(
        cls,
        db: Session,
        data: ProfileSetupInput,
        logo_path: Optional[str] = None,
        remove_logo: bool = False
    ) -> UserProfile:
        """Crea o actualiza el perfil del taller, contraseña opcional y logotipo corporativo."""
        profile = db.query(UserProfile).order_by(UserProfile.id).first()
        if not profile:
            profile = UserProfile()
            db.add(profile)

        profile.brand_name = data.brand_name.strip()
        profile.admin_name = data.admin_name.strip()
        profile.admin_email = data.admin_email.strip()
        profile.currency_code = data.currency_code
        profile.default_language = data.default_language
        profile.infill_factor = data.infill_factor
        profile.setup_completed = True

        if data.password and data.password.strip():
            profile.password_hash = cls.hash_password(data.password.strip())
        profile.require_login = bool(data.require_login and profile.password_hash)

        if remove_logo:
            cls.remove_logo_file()
            profile.logo_path = None
        elif logo_path:
            profile.logo_path = logo_path

        db.commit()
        db.refresh(profile)
        cls._sync_rates_identity(db, profile)
        logger.info("Perfil de taller actualizado: '%s' (%s/%s)", profile.brand_name, profile.currency_code, profile.default_language)
        return profile
