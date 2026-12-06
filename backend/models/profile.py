"""
Modelo ORM para el Perfil Local del Taller / Empresa (Onboarding y Preferencias Globales).
"""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String
from backend.database import Base


def _utc_now() -> datetime:
    """Retorna la marca de tiempo UTC actual."""
    return datetime.now(timezone.utc)


class UserProfile(Base):
    """
    Configuración de identidad corporativa, administrador local, moneda, idioma
    y factor de estimación volumétrica STL para instancias auto-alojadas.
    """

    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    brand_name = Column(String(150), nullable=False, default="Cotiza3D")
    admin_name = Column(String(150), nullable=False, default="Administrador")
    admin_email = Column(String(150), nullable=False, default="contacto@mitaller3d.com")
    password_hash = Column(String(255), nullable=True)
    require_login = Column(Boolean, nullable=False, default=False)
    logo_path = Column(String(255), nullable=True, default=None)
    currency_code = Column(String(10), nullable=False, default="CLP")
    default_language = Column(String(5), nullable=False, default="es")
    infill_factor = Column(Float, nullable=False, default=0.35)
    setup_completed = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<UserProfile '{self.brand_name}' ({self.currency_code}/{self.default_language})>"


# Alias semántico de configuración empresarial
EmpresaConfig = UserProfile
