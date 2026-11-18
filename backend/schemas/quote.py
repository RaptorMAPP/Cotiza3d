"""
Esquemas Pydantic para el Motor de Cotización Multi-Pieza (Parent-Child) y Registro Histórico.
Modela entradas técnicas de ítems, cálculo analítico en CLP y contratos REST para matriz3dlab.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict, computed_field


# ==================== ÍTEM / PIEZA INDIVIDUAL ====================

class ItemCalculationInput(BaseModel):
    """Parámetros de entrada para una pieza técnica individual."""
    nombre_pieza: str = Field(default="Pieza 1", min_length=1, max_length=200, description="Nombre o descripción de la pieza")
    material: str = Field(default="PLA+", description="Nombre del material en catálogo")
    gramos_por_pieza: float = Field(default=50.0, ge=0.0, description="Peso estimado en gramos por unidad")
    horas_impresion_por_pieza: float = Field(default=2.5, ge=0.0, description="Tiempo de impresión en horas por unidad")
    cantidad: int = Field(default=1, ge=1, description="Cantidad de unidades a fabricar")
    post_proceso: str = Field(default="Ninguno", description="Opción de acabado o post-procesado")


class ItemCalculationBreakdown(BaseModel):
    """Desglose pormenorizado de una pieza individual en CLP."""
    nombre_pieza: str
    material: str
    material_cost_per_kg: float
    material_difficulty_factor: float
    gramos_por_pieza: float
    horas_impresion_por_pieza: float
    cantidad: int
    post_proceso: str
    tarifa_post_proceso: float

    # Costos calculados unitarios
    costo_material_unitario: int
    costo_maquina_unitario: int
    costo_produccion_unitario: int
    precio_impresion_unitario_base: int

    # Descuento por escala de volumen de la pieza
    descuento_porcentaje: float
    descuento_monto: int
    precio_impresion_neto_total: int

    # Post-proceso y subtotal
    costo_post_proceso_total: int
    subtotal_pieza_neto: int

    # Totales acumulados de la pieza
    peso_subtotal_gramos: float
    tiempo_subtotal_horas: float

    model_config = ConfigDict(from_attributes=True)


# ==================== HARDWARE E INSUMOS ADICIONALES ====================

class HardwareCalculationInput(BaseModel):
    """Parámetros de entrada para un componente o insumo adicional de ferretería / ensamble."""
    nombre_insumo: str = Field(..., min_length=1, max_length=200, description="Descripción del insumo o hardware")
    cantidad: int = Field(default=1, ge=1, description="Cantidad de unidades")
    costo_unitario_clp: int = Field(default=0, ge=0, description="Costo unitario en CLP")
    aplicar_margen: bool = Field(default=True, description="Si es True, aplica margen de taller; si es False, pasa a costo directo")


class HardwareCalculationBreakdown(BaseModel):
    """Desglose pormenorizado de un insumo de hardware en CLP."""
    nombre_insumo: str
    cantidad: int
    costo_unitario_clp: int
    aplicar_margen: bool
    precio_unitario_venta_clp: int
    subtotal_neto_clp: int

    model_config = ConfigDict(from_attributes=True)


# ==================== ORDEN / COTIZACIÓN PADRE ====================

class OrderCalculationInput(BaseModel):
    """Parámetros de entrada para el cálculo global de una cotización con múltiples piezas y hardware."""
    cliente_nombre: Optional[str] = Field(default="", max_length=150)
    cliente_contacto: Optional[str] = Field(default="", max_length=100)
    cliente_email: Optional[str] = Field(default="", max_length=150)
    cliente_ciudad: Optional[str] = Field(default="Buin", max_length=100)

    servicio_tipo: str = Field(default="Solo impresión 3D", description="Tipo de servicio")
    horas_diseno_cad: float = Field(default=0.0, ge=0.0, description="Horas globales de modelado o ingeniería CAD")
    urgencia: str = Field(default="Normal", description="Opción de urgencia y plazo")
    metodo_entrega: str = Field(default="Retiro en taller (Buin)", description="Método de entrega o despacho")
    ajuste_manual: float = Field(default=0.0, description="Ajuste manual (+/- CLP)")
    aplica_iva: str = Field(default="Sin IVA", description="'Con IVA' o 'Sin IVA'")

    items: List[ItemCalculationInput] = Field(default_factory=list, description="Listado de piezas 3D a cotizar")
    hardware_items: List[HardwareCalculationInput] = Field(default_factory=list, description="Listado de hardware e insumos adicionales")


class OrderCalculationBreakdown(BaseModel):
    """Desglose financiero consolidado del pedido completo en CLP."""
    items: List[ItemCalculationBreakdown] = Field(default_factory=list)
    hardware_items: List[HardwareCalculationBreakdown] = Field(default_factory=list)

    # Métricas agregadas de producción 3D
    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float

    # Desglose financiero
    subtotal_piezas_neto: int
    subtotal_cad_neto: int
    subtotal_hardware_neto: int = 0
    subtotal_operacional: int

    urgencia_surcharge_percent: float
    recargo_urgencia_clp: int
    embalaje_clp: int
    ajuste_manual: int

    total_neto: int
    tasa_iva_percent: float
    iva_clp: int
    total_final: int
    aplica_iva: str
    plazo_entrega_estimado: str

    @computed_field
    @property
    def net_total(self) -> int:
        return self.total_neto

    @computed_field
    @property
    def final_total(self) -> int:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


# ==================== CONTRATOS REST Y PERSISTENCIA ====================

class CotizacionItemCreate(ItemCalculationInput):
    """Esquema de creación de un ítem dentro de la orden."""
    pass


class CotizacionHardwareCreate(HardwareCalculationInput):
    """Esquema de creación de un componente o hardware adicional dentro de la orden."""
    pass


class CotizacionCreate(BaseModel):
    """Datos para emitir y almacenar una cotización formal multi-pieza."""
    cliente_nombre: str = Field(..., min_length=2, max_length=150, description="Nombre del cliente")
    cliente_contacto: Optional[str] = Field(default=None, max_length=100, description="Instagram o WhatsApp")
    cliente_email: Optional[str] = Field(default=None, max_length=150, description="Correo electrónico")
    cliente_ciudad: Optional[str] = Field(default="Buin", max_length=100, description="Ciudad o Comuna")

    servicio_tipo: str = Field(default="Solo impresión 3D")
    horas_diseno_cad: float = Field(default=0.0, ge=0.0)
    urgencia: str = Field(default="Normal")
    metodo_entrega: str = Field(default="Retiro en taller (Buin)")
    ajuste_manual: float = Field(default=0.0)
    aplica_iva: str = Field(default="Sin IVA")
    estado: str = Field(default="Emitida", description="Borrador, Emitida, Aprobada, Rechazada, Entregada")
    notas: Optional[str] = None

    items: List[CotizacionItemCreate] = Field(..., min_length=1, description="Debe contener al menos una pieza 3D")
    hardware_items: List[CotizacionHardwareCreate] = Field(default_factory=list, description="Listado de componentes o hardware adicional")


class CotizacionStatusUpdate(BaseModel):
    """Esquema para actualizar el estado del pedido."""
    estado: str = Field(..., description="Nuevo estado: Borrador, Emitida, Aprobada, Rechazada, Entregada")


class GastoCotizacionCreate(BaseModel):
    """Esquema para registrar un gasto real adicional sobre una cotización."""
    categoria: str = Field(default="Otros", description="Insumos adicionales / Ferretería, Comisión vendedor, Tercerización, Envíos / Fletes, Otros")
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


class CotizacionItemResponse(ItemCalculationBreakdown):
    """Respuesta para una pieza persistida en base de datos."""
    id: int
    cotizacion_id: int


class CotizacionHardwareResponse(HardwareCalculationBreakdown):
    """Respuesta para un ítem de hardware persistido en base de datos."""
    id: int
    cotizacion_id: int


class CotizacionResponse(BaseModel):
    """Representación completa de la cotización persistida devuelta por la API."""
    id: int
    correlativo: str
    estado: str
    cliente_nombre: str
    cliente_contacto: Optional[str]
    cliente_email: Optional[str]
    cliente_ciudad: Optional[str]

    servicio_tipo: str
    includes_printing: bool
    includes_design: bool
    horas_diseno_cad: float
    urgencia: str
    recargo_urgencia_percent: float
    plazo_entrega_estimado: str
    metodo_entrega: str
    embalaje_clp: float
    ajuste_manual: float
    aplica_iva: str
    notas: Optional[str]

    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float

    subtotal_piezas_neto: float
    subtotal_cad_neto: float
    subtotal_hardware_neto: float = 0.0
    subtotal_operacional: float
    recargo_urgencia_clp: float
    total_neto: float
    iva_clp: float
    total_final: float

    dias_validez: int
    created_at: datetime
    updated_at: datetime

    items: List[CotizacionItemResponse] = Field(default_factory=list)
    hardware_items: List[CotizacionHardwareResponse] = Field(default_factory=list)
    gastos: List[GastoCotizacionResponse] = Field(default_factory=list)

    @computed_field
    @property
    def correlative(self) -> str:
        return self.correlativo

    @computed_field
    @property
    def status(self) -> str:
        return self.estado

    @computed_field
    @property
    def client_name(self) -> str:
        return self.cliente_nombre

    @computed_field
    @property
    def final_total(self) -> float:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


class CotizacionSummaryItem(BaseModel):
    """Resumen ligero para la tabla del Historial / Registro."""
    id: int
    correlativo: str
    created_at: datetime
    cliente_nombre: str
    cliente_contacto: Optional[str]
    servicio_tipo: str
    total_piezas_unidades: int
    peso_total_gramos: float
    tiempo_total_horas: float
    total_final: int
    estado: str
    piezas_resumen: str

    @computed_field
    @property
    def correlative(self) -> str:
        return self.correlativo

    @computed_field
    @property
    def status(self) -> str:
        return self.estado

    @computed_field
    @property
    def client_name(self) -> str:
        return self.cliente_nombre

    @computed_field
    @property
    def final_total(self) -> int:
        return self.total_final

    model_config = ConfigDict(from_attributes=True)


# --- Alias de compatibilidad hacia atrás ---
QuoteCalculationInput = OrderCalculationInput
QuoteCalculationBreakdown = OrderCalculationBreakdown
QuoteCreate = CotizacionCreate
QuoteStatusUpdate = CotizacionStatusUpdate
QuoteResponse = CotizacionResponse
QuoteSummaryItem = CotizacionSummaryItem
