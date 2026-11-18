"""
Modelos de Datos para Parámetros Operacionales, Tarifas y Catálogos en matriz3dlab.
Almacena y gestiona tarifas generales, materiales, tipos de servicio, post-proceso, urgencia, entrega y descuentos.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, Text, DateTime
from backend.database import Base


def get_utc_now() -> datetime:
    """Devuelve la fecha y hora UTC actual."""
    return datetime.now(timezone.utc)


class GeneralRates(Base):
    """Tarifas operacionales generales del taller matriz3dlab."""

    __tablename__ = "general_rates"

    id = Column(Integer, primary_key=True, default=1)

    # Tarifas Horarias (CLP)
    tarifa_hora_maquina = Column(Float, nullable=False, default=1000.0)      # 1.000 CLP/h
    tarifa_hora_cad = Column(Float, nullable=False, default=6000.0)          # 6.000 CLP/h

    # Parámetros Financieros y de Riesgo
    margen_produccion = Column(Float, nullable=False, default=30.0)           # 30%
    merma_material = Column(Float, nullable=False, default=10.0)              # 10%
    costo_fijo_pedido = Column(Float, nullable=False, default=0.0)            # 0 CLP
    margen_minimo_aceptable = Column(Float, nullable=False, default=15.0)     # 15%
    tasa_iva = Column(Float, nullable=False, default=19.0)                    # 19%
    dias_validez_cotizacion = Column(Integer, nullable=False, default=7)      # 7 días

    # Folio y Correlativo
    folio_actual = Column(Integer, nullable=False, default=1001)

    # Información de la Empresa / Taller
    nombre_taller = Column(String(150), nullable=False, default="matriz3dlab")
    ubicacion_taller = Column(String(200), nullable=False, default="Buin, Región Metropolitana, Chile")
    rut_empresa = Column(String(30), nullable=True, default="76.987.654-3")
    correo_contacto = Column(String(150), nullable=True, default="contacto@matriz3dlab.cl")
    telefono_whatsapp = Column(String(50), nullable=True, default="+56 9 9876 5432")

    # Datos Bancarios Estructurados para Transferencias
    banco = Column(String(100), nullable=False, default="Banco de Chile")
    tipo_cuenta = Column(String(100), nullable=False, default="Cuenta Corriente")
    numero_cuenta = Column(String(100), nullable=False, default="123-45678-00")
    titular_cuenta = Column(String(150), nullable=False, default="matriz3dlab SpA")
    rut_titular = Column(String(30), nullable=False, default="76.987.654-3")
    correo_pagos = Column(String(150), nullable=False, default="pagos@matriz3dlab.cl")
    datos_transferencia = Column(
        Text,
        nullable=True,
        default="Banco de Chile | Cuenta Corriente: 123-45678-00 | RUT: 76.987.654-3 | matriz3dlab SpA | Enviar comprobante a pagos@matriz3dlab.cl"
    )

    @property
    def datos_transferencia_resumen(self) -> str:
        """Cadena formateada con los datos de transferencia bancaria del taller."""
        return (
            f"Banco: {self.banco} | {self.tipo_cuenta}: {self.numero_cuenta} | "
            f"Titular: {self.titular_cuenta} | RUT: {self.rut_titular} | Pagos: {self.correo_pagos}"
        )

    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now, nullable=False)


class Material(Base):
    """Catálogo de materiales y filamentos con precio por kg y factor de dificultad."""

    __tablename__ = "materials"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    cost_per_kg = Column(Float, nullable=False)            # CLP por kilo
    difficulty_factor = Column(Float, nullable=False, default=1.00)  # Multiplicador
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=get_utc_now, nullable=False)


class ServiceType(Base):
    """Tipos de servicio ofrecidos y sus componentes (impresión y/o diseño)."""

    __tablename__ = "service_types"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    includes_printing = Column(Boolean, nullable=False, default=True)
    includes_design = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, default=True, nullable=False)


class PostProcess(Base):
    """Opciones de post-procesado y acabado superficial por pieza."""

    __tablename__ = "post_processes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    cost_per_piece = Column(Float, nullable=False, default=0.0)  # CLP por pieza
    is_active = Column(Boolean, default=True, nullable=False)


class UrgencyOption(Base):
    """Opciones de urgencia, recargo porcentual y plazos estimados de entrega."""

    __tablename__ = "urgency_options"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    surcharge_percent = Column(Float, nullable=False, default=0.0)  # % de recargo
    estimated_turnaround = Column(String(150), nullable=False)      # Plazo estimado
    is_active = Column(Boolean, default=True, nullable=False)


class DeliveryMethod(Base):
    """Métodos de entrega y costos asociados de embalaje."""

    __tablename__ = "delivery_methods"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(150), nullable=False, unique=True)
    packaging_cost = Column(Float, nullable=False, default=0.0)    # CLP
    is_active = Column(Boolean, default=True, nullable=False)


class QuantityDiscount(Base):
    """Escala de descuentos por volumen de piezas."""

    __tablename__ = "quantity_discounts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    min_units = Column(Integer, nullable=False)
    max_units = Column(Integer, nullable=True)                     # Null para 50+
    discount_percent = Column(Float, nullable=False)               # % de descuento
    is_active = Column(Boolean, default=True, nullable=False)

