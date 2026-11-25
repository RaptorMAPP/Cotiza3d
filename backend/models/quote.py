"""
Modelo de datos SQLAlchemy para las cotizaciones multi-pieza en matriz3dlab.
Implementa una relación de uno a muchos (Parent-Child) entre Cotización y Piezas (CotizacionItem).
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship, synonym
from backend.database import Base


def get_utc_now() -> datetime:
    """Devuelve la fecha y hora UTC actual."""
    return datetime.now(timezone.utc)


class Cotizacion(Base):
    """
    Entidad principal (Parent Order) que representa un pedido o presupuesto formal.
    Agrupa múltiples piezas impresas en 3D, servicios de ingeniería CAD globales,
    condiciones de urgencia, despacho y totales en CLP.
    """

    __tablename__ = "cotizaciones"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    correlativo = Column(String(30), unique=True, index=True, nullable=False)
    correlative = synonym("correlativo")
    estado = Column(String(30), nullable=False, default="Emitida", index=True)
    status = synonym("estado")
    # Estados: Borrador, Emitida, Aprobada, Rechazada, Entregada

    # 1. Datos del Cliente
    cliente_nombre = Column(String(150), nullable=False, index=True)
    client_name = synonym("cliente_nombre")
    cliente_contacto = Column(String(100), nullable=True)                  # Instagram / WhatsApp
    cliente_email = Column(String(150), nullable=True)
    cliente_ciudad = Column(String(100), nullable=True)

    # 2. Modificadores y Servicios Globales
    servicio_tipo = Column(String(100), nullable=False, default="Solo impresión 3D")
    service_type_name = synonym("servicio_tipo")
    includes_printing = Column(Boolean, nullable=False, default=True)
    includes_design = Column(Boolean, nullable=False, default=False)
    horas_diseno_cad = Column(Float, nullable=False, default=0.0)

    urgencia = Column(String(100), nullable=False, default="Normal")
    urgency_name = synonym("urgencia")
    recargo_urgencia_percent = Column(Float, nullable=False, default=0.0)
    plazo_entrega_estimado = Column(String(150), nullable=False, default="3 a 5 días hábiles")

    metodo_entrega = Column(String(150), nullable=False, default="Retiro en taller (Buin)")
    delivery_method_name = synonym("metodo_entrega")
    embalaje_clp = Column(Float, nullable=False, default=0.0)

    ajuste_manual = Column(Float, nullable=False, default=0.0)             # Ajuste manual (+/- CLP)
    aplica_iva = Column(String(20), nullable=False, default="Sin IVA")     # "Con IVA" o "Sin IVA"
    iva_option = synonym("aplica_iva")
    notas = Column(Text, nullable=True)

    # 3. Snapshot de Tarifas Operacionales Aplicadas
    tarifa_hora_maquina = Column(Float, nullable=False, default=1000.0)
    tarifa_hora_cad = Column(Float, nullable=False, default=6000.0)
    margen_produccion_percent = Column(Float, nullable=False, default=30.0)
    merma_material_percent = Column(Float, nullable=False, default=10.0)
    tasa_iva_percent = Column(Float, nullable=False, default=19.0)
    dias_validez = Column(Integer, nullable=False, default=7)

    # 4. Agregados Totales Calculados
    total_piezas_unidades = Column(Integer, nullable=False, default=0)
    peso_total_gramos = Column(Float, nullable=False, default=0.0)
    tiempo_total_horas = Column(Float, nullable=False, default=0.0)

    subtotal_piezas_neto = Column(Float, nullable=False, default=0.0)
    subtotal_cad_neto = Column(Float, nullable=False, default=0.0)
    subtotal_hardware_neto = Column(Float, nullable=False, default=0.0)
    subtotal_operacional = Column(Float, nullable=False, default=0.0)
    recargo_urgencia_clp = Column(Float, nullable=False, default=0.0)

    total_neto = Column(Float, nullable=False, default=0.0)
    net_total = synonym("total_neto")
    iva_clp = Column(Float, nullable=False, default=0.0)
    total_final = Column(Float, nullable=False, default=0.0)
    final_total = synonym("total_final")

    # 5. Cierre Real de Producción (Liquidación de Costos Reales)
    horas_diseno_cad_reales = Column(Float, nullable=True, default=None)
    costo_envio_embalaje_real_clp = Column(Integer, nullable=True, default=None)

    # 6. Fechas de Auditoría
    created_at = Column(DateTime, default=get_utc_now, nullable=False)
    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now, nullable=False)

    # Relación 1 a N con piezas impresas en 3D
    items = relationship(
        "CotizacionItem",
        back_populates="cotizacion",
        cascade="all, delete-orphan",
        lazy="joined",
        order_by="CotizacionItem.id"
    )

    # Relación 1 a N con hardware e insumos adicionales
    hardware_items = relationship(
        "CotizacionHardware",
        back_populates="cotizacion",
        cascade="all, delete-orphan",
        lazy="joined",
        order_by="CotizacionHardware.id"
    )

    # Relación 1 a N con gastos reales post-entrega
    gastos = relationship(
        "GastoCotizacion",
        back_populates="cotizacion",
        cascade="all, delete-orphan",
        lazy="joined",
        order_by="GastoCotizacion.id"
    )

    # --- Métricas Financieras y Rentabilidad Real Neta ---
    @property
    def costo_teorico_produccion(self) -> int:
        """Costo teórico acumulado de piezas (material + máquina) más costo base de insumos/hardware."""
        total = 0.0
        for it in (self.items or []):
            costo_unit = getattr(it, "costo_produccion_unitario", 0.0) or (
                (getattr(it, "costo_material_unitario", 0.0) or 0.0) +
                (getattr(it, "costo_maquina_unitario", 0.0) or 0.0)
            )
            cant = getattr(it, "cantidad", 1) or 1
            total += costo_unit * cant
        for hw in (self.hardware_items or []):
            costo_unit = getattr(hw, "costo_unitario_clp", 0) or 0
            cant = getattr(hw, "cantidad", 1) or 1
            total += costo_unit * cant
        return int(round(total))

    @property
    def total_gastos_reales(self) -> int:
        """Suma de todos los gastos adicionales reales imputados a la orden."""
        return sum(int(g.monto or 0) for g in (self.gastos or []))

    @property
    def horas_cad_reales_efectivas(self) -> float:
        """Horas reales de modelado CAD o fallback a las estimadas."""
        if self.horas_diseno_cad_reales is not None:
            return round(float(self.horas_diseno_cad_reales), 2)
        return round(float(self.horas_diseno_cad or 0.0), 2)

    @property
    def costo_embalaje_real_efectivo(self) -> int:
        """Costo real incurrido en embalaje o flete, o fallback al estimado."""
        if self.costo_envio_embalaje_real_clp is not None:
            return int(self.costo_envio_embalaje_real_clp)
        return int(round(self.embalaje_clp or 0))

    @property
    def tiene_cierre_real(self) -> bool:
        """Indica si la orden tiene métricas reales de producción registradas."""
        if self.horas_diseno_cad_reales is not None or self.costo_envio_embalaje_real_clp is not None:
            return True
        for it in (self.items or []):
            if it.gramos_reales_totales is not None or it.horas_impresion_reales_totales is not None:
                return True
        return False

    @property
    def costo_real_produccion(self) -> int:
        """
        Costo real de producción acumulado:
        Filamento Real + Máquina Real + Hardware Real + Embalaje Real.
        """
        costo_mat = sum(it.costo_material_real for it in (self.items or []))
        tarifa_maq = float(self.tarifa_hora_maquina or 1000.0)
        costo_maq = sum(it.horas_impresion_reales_efectivas * tarifa_maq for it in (self.items or []))
        costo_hw = sum(int(hw.costo_unitario_clp or 0) * int(hw.cantidad or 1) for hw in (self.hardware_items or []))
        costo_emb = self.costo_embalaje_real_efectivo
        return int(round(costo_mat + costo_maq + costo_hw + costo_emb))

    @property
    def ganancia_real_neta(self) -> int:
        """
        Ganancia real neta líquida = Total Neto Cobrado - (Costo Real Producción + Gastos Adicionales Reales).
        Si no hay cierre real cargado aún, se calcula sobre el costo teórico presupuestado.
        """
        neto_cobrado = float(self.total_neto or 0.0)
        costo_prod = self.costo_real_produccion if self.tiene_cierre_real else (
            self.costo_teorico_produccion + int(round(self.embalaje_clp or 0))
        )
        return int(round(neto_cobrado - (costo_prod + self.total_gastos_reales)))

    @property
    def margen_real_efectivo(self) -> float:
        """Margen real efectivo = (Ganancia Real Neta / Total Neto Cobrado) * 100."""
        neto_cobrado = float(self.total_neto or 0.0)
        if neto_cobrado <= 0:
            return 0.0
        return round((float(self.ganancia_real_neta) / neto_cobrado) * 100.0, 1)

    @property
    def reconciliation(self) -> dict:
        """Resumen completo de conciliación estimado vs. real para vistas y plantillas."""
        from backend.services.quote_analytics_service import QuoteAnalyticsService
        return QuoteAnalyticsService.calculate_reconciliation(self)

    # --- Propiedades de compatibilidad hacia atrás ---
    @property
    def client_name(self) -> str:
        return self.cliente_nombre

    @property
    def instagram_whatsapp(self) -> str:
        return self.cliente_contacto or ""

    @property
    def client_email(self) -> str:
        return self.cliente_email or ""

    @property
    def client_city(self) -> str:
        return self.cliente_ciudad or ""

    @property
    def status(self) -> str:
        return self.estado

    @property
    def service_type_name(self) -> str:
        return self.servicio_tipo

    @property
    def urgency_name(self) -> str:
        return self.urgencia

    @property
    def delivery_method_name(self) -> str:
        return self.metodo_entrega

    @property
    def packaging_cost(self) -> float:
        return self.embalaje_clp

    @property
    def manual_adjustment(self) -> float:
        return self.ajuste_manual

    @property
    def iva_option(self) -> str:
        return self.aplica_iva

    @property
    def estimated_turnaround(self) -> str:
        return self.plazo_entrega_estimado

    @property
    def validity_days(self) -> int:
        return self.dias_validez

    @property
    def final_total(self) -> float:
        return self.total_final

    @property
    def net_total(self) -> float:
        return self.total_neto

    @property
    def part_description(self) -> str:
        if self.items:
            names = [it.nombre_pieza for it in self.items if it.nombre_pieza]
            return ", ".join(names) if names else "Sin descripción"
        return "Sin descripción"

    def __repr__(self) -> str:
        return f"<Cotizacion {self.correlative} - {self.cliente_nombre} - ${int(self.total_final):,} CLP - {self.estado}>"


class CotizacionItem(Base):
    """
    Entidad de detalle (Child Part Entity) que representa una pieza específica en la cotización.
    Registra sus dimensiones de producción, material, post-proceso y costos analíticos unitarios.
    """

    __tablename__ = "cotizacion_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    cotizacion_id = Column(Integer, ForeignKey("cotizaciones.id", ondelete="CASCADE"), nullable=False, index=True)

    # Atributos específicos de la pieza
    nombre_pieza = Column(String(200), nullable=False)
    material = Column(String(100), nullable=False, default="PLA+")
    material_cost_per_kg = Column(Float, nullable=False, default=15000.0)
    material_difficulty_factor = Column(Float, nullable=False, default=1.00)

    gramos_por_pieza = Column(Float, nullable=False, default=0.0)
    horas_impresion_por_pieza = Column(Float, nullable=False, default=0.0)
    cantidad = Column(Integer, nullable=False, default=1)

    post_proceso = Column(String(100), nullable=False, default="Ninguno")
    tarifa_post_proceso = Column(Float, nullable=False, default=0.0)

    # Costos calculados de la línea
    costo_material_unitario = Column(Float, nullable=False, default=0.0)
    costo_maquina_unitario = Column(Float, nullable=False, default=0.0)
    costo_produccion_unitario = Column(Float, nullable=False, default=0.0)
    precio_impresion_unitario_base = Column(Float, nullable=False, default=0.0)
    descuento_porcentaje = Column(Float, nullable=False, default=0.0)
    descuento_monto = Column(Float, nullable=False, default=0.0)
    precio_impresion_neto_total = Column(Float, nullable=False, default=0.0)
    costo_post_proceso_total = Column(Float, nullable=False, default=0.0)
    subtotal_pieza_neto = Column(Float, nullable=False, default=0.0)

    # Métricas reales de consumo (Cierre Real de Producción)
    gramos_reales_totales = Column(Float, nullable=True, default=None)
    horas_impresion_reales_totales = Column(Float, nullable=True, default=None)

    # Relación inversa
    cotizacion = relationship("Cotizacion", back_populates="items")

    @property
    def peso_subtotal_gramos(self) -> float:
        """Peso total acumulado para la cantidad de piezas."""
        return round((self.gramos_por_pieza or 0.0) * (self.cantidad or 1), 2)

    @property
    def tiempo_subtotal_horas(self) -> float:
        """Tiempo total acumulado para la cantidad de piezas."""
        return round((self.horas_impresion_por_pieza or 0.0) * (self.cantidad or 1), 2)

    @property
    def gramos_reales_efectivos(self) -> float:
        """Gramos reales registrados o fallback al peso estimado total."""
        if self.gramos_reales_totales is not None:
            return round(float(self.gramos_reales_totales), 2)
        return self.peso_subtotal_gramos

    @property
    def horas_impresion_reales_efectivas(self) -> float:
        """Horas reales de máquina registradas o fallback al tiempo estimado total."""
        if self.horas_impresion_reales_totales is not None:
            return round(float(self.horas_impresion_reales_totales), 2)
        return self.tiempo_subtotal_horas

    @property
    def costo_material_real(self) -> float:
        """
        Costo real de filamento consumido: (gramos_reales / 1000) * precio_kg.
        No aplica factor de dificultad ni merma porcentual nuevamente porque
        los gramos reales ya reflejan el filamento físico efectivamente gastado.
        """
        return round((self.gramos_reales_efectivos / 1000.0) * (self.material_cost_per_kg or 15000.0), 2)

    def __repr__(self) -> str:
        return f"<CotizacionItem #{self.id} '{self.nombre_pieza}' x{self.cantidad} ({self.material})>"


class CotizacionHardware(Base):
    """
    Entidad de Hardware e Insumos Adicionales (Child Hardware Entity) vinculada a la cotización.
    Permite cotizar componentes no impresos (pernería, insertos roscados M3/M4, switches, elásticos, imanes, etc.)
    con margen comercial opcional sobre el costo unitario.
    """

    __tablename__ = "cotizacion_hardware"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    cotizacion_id = Column(Integer, ForeignKey("cotizaciones.id", ondelete="CASCADE"), nullable=False, index=True)

    nombre_insumo = Column(String(200), nullable=False)
    cantidad = Column(Integer, nullable=False, default=1)
    costo_unitario_clp = Column(Integer, nullable=False, default=0)
    aplicar_margen = Column(Boolean, nullable=False, default=True)
    precio_unitario_venta_clp = Column(Integer, nullable=False, default=0)
    subtotal_neto_clp = Column(Integer, nullable=False, default=0)

    # Relación inversa
    cotizacion = relationship("Cotizacion", back_populates="hardware_items")

    def __repr__(self) -> str:
        return f"<CotizacionHardware #{self.id} '{self.nombre_insumo}' x{self.cantidad} (${self.subtotal_neto_clp} CLP)>"


# Importar y re-exportar GastoCotizacion desde submódulo modular
from backend.models.expense import GastoCotizacion, QuoteExpense

# Alias para compatibilidad de importaciones
Quote = Cotizacion
QuoteItem = CotizacionItem
QuoteHardware = CotizacionHardware

