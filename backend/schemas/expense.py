"""
Esquemas Pydantic para Gastos Reales y Rentabilidad Post-Entrega en matriz3dlab.
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class GastoCotizacionCreate(BaseModel):
    """Esquema para registrar un gasto real adicional sobre una cotización."""
    categoria: str = Field(
        default="Otros",
        description="Insumos adicionales / Ferretería, Comisión vendedor, Tercerización, Envíos / Fletes, Otros"
    )
    descripcion: str = Field(..., min_length=1, max_length=250, description="Detalle del gasto")
    monto: int = Field(..., ge=0, description="Monto en CLP")
    fecha: Optional[datetime] = None


class GastoCotizacionResponse(BaseModel):
    """Respuesta de gasto real persistido."""
    id: int
    cotizacion_id: int
    categoria: str
    descripcion: str
    monto: int
    fecha: datetime
    model_config = ConfigDict(from_attributes=True)


class RentabilidadResponse(BaseModel):
    """Auditoría de rentabilidad real vs costo presupuestado."""
    cotizacion_id: int
    correlativo: str
    cliente_nombre: str
    estado: str
    total_cobrado_neto: int
    total_cobrado_final: int
    costo_teorico_produccion: int
    total_gastos_reales: int
    ganancia_real_neta: int
    margen_real_efectivo: float
    gastos: List[GastoCotizacionResponse] = Field(default_factory=list)


class ItemActualsInput(BaseModel):
    """Métricas reales de producción para una pieza específica."""
    item_id: int
    gramos_reales_totales: Optional[float] = Field(None, ge=0.0, description="Gramos reales totales consumidos")
    horas_impresion_reales_totales: Optional[float] = Field(None, ge=0.0, description="Horas reales totales de máquina")


class CotizacionActualsInput(BaseModel):
    """Payload para registrar el cierre y conciliación real de producción."""
    horas_diseno_cad_reales: Optional[float] = Field(None, ge=0.0, description="Horas reales de modelado CAD dedicadas")
    costo_envio_embalaje_real_clp: Optional[int] = Field(None, ge=0, description="Costo real de flete o embalaje (CLP)")
    items: List[ItemActualsInput] = Field(default_factory=list, description="Lista de métricas por pieza")


class ReconciliationItemDetail(BaseModel):
    """Detalle de comparación estimado vs. real para una pieza."""
    item_id: int
    nombre_pieza: str
    material: str
    cantidad: int
    gramos_estimados: float
    gramos_reales: float
    costo_material_estimado: int
    costo_material_real: int
    horas_estimadas: float
    horas_reales: float
    costo_maquina_estimado: int
    costo_maquina_real: int


class ReconciliationResponse(BaseModel):
    """Resumen completo de liquidación y costos reales (Estimado vs. Real)."""
    cotizacion_id: int
    correlativo: str
    cliente_nombre: str
    estado: str
    total_cobrado_neto: int
    costo_produccion_estimado: int
    ganancia_estimada: int
    margen_estimado_pct: float
    costo_produccion_real: int
    gastos_extras_reales: int
    costo_total_real: int
    ganancia_real_liquida: int
    margen_real_pct: float
    variacion_ganancia: int
    es_ahorro: bool
    costo_cad_estimado: int
    costo_cad_real: int
    ganancia_real_con_cad: int
    ganancia_real_sin_cad: int
    esta_conciliada: bool
    items: List[ReconciliationItemDetail] = Field(default_factory=list)
    gastos: List[GastoCotizacionResponse] = Field(default_factory=list)

