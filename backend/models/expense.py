"""
Modelo de Datos para Gastos Reales de Cotización en matriz3dlab.
Permite registrar y auditar gastos reales para conciliar rentabilidad post-entrega.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base


def get_utc_now() -> datetime:
    """Devuelve la fecha y hora UTC actual."""
    return datetime.now(timezone.utc)


class GastoCotizacion(Base):
    """
    Entidad de Gasto Real Adicional asociado a una cotización.
    Permite auditar gastos reales (ferretería, insumos, fletes, comisiones o tercerización)
    y conciliar la rentabilidad real neta vs la calculada inicialmente.
    """

    __tablename__ = "cotizacion_gastos"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    cotizacion_id = Column(Integer, ForeignKey("cotizaciones.id", ondelete="CASCADE"), nullable=False, index=True)

    # Categorías: Insumos adicionales / Ferretería, Comisión vendedor, Tercerización, Envíos / Fletes, Otros
    categoria = Column(String(100), nullable=False, default="Otros")
    descripcion = Column(String(250), nullable=False)
    monto = Column(Integer, nullable=False, default=0)  # CLP
    fecha = Column(DateTime, default=get_utc_now, nullable=False)

    # Relación inversa
    cotizacion = relationship("Cotizacion", back_populates="gastos")

    def __repr__(self) -> str:
        return f"<GastoCotizacion #{self.id} Cotiz #{self.cotizacion_id} [{self.categoria}]: ${self.monto} CLP>"


QuoteExpense = GastoCotizacion
