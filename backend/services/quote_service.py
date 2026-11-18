"""
Capa de Servicio para la Gestión, Persistencia y Exportación de Cotizaciones Multi-Pieza en matriz3dlab.
Orquesta correlativos secuenciales (COT-YYYY-MM-XXX), creación relacional de piezas,
filtros avanzados en historial y exportación a planilla CSV.
"""

import csv
import io
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, desc

from backend.models.quote import Cotizacion, CotizacionItem, CotizacionHardware, GastoCotizacion
from backend.models.parameters import (
    GeneralRates,
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod,
    QuantityDiscount
)
from backend.schemas.quote import (
    OrderCalculationInput,
    OrderCalculationBreakdown,
    CotizacionCreate,
    ItemCalculationInput,
    HardwareCalculationInput
)
from backend.services.calculator import QuotingEngine
from backend.services.parameter_service import ParameterService
from backend.logger import logger


class QuoteService:
    """Orquesta las operaciones de cotización multi-pieza y persistencia en base de datos."""

    @classmethod
    def resolve_order_parameters(
        cls,
        db: Session,
        inp: OrderCalculationInput
    ) -> Tuple[GeneralRates, ServiceType, UrgencyOption, DeliveryMethod, Dict[str, Material], Dict[str, PostProcess], List[QuantityDiscount]]:
        """Recupera los catálogos y tarifas necesarios para el cálculo consolidado."""
        rates = ParameterService.get_or_create_general_rates(db)

        # 1. Tipo de servicio
        service = db.query(ServiceType).filter(ServiceType.name == inp.servicio_tipo).first()
        if not service:
            service = db.query(ServiceType).first()
        if not service:
            service = ServiceType(name=inp.servicio_tipo, includes_printing=True, includes_design=False)

        # 2. Urgencia
        urgency = db.query(UrgencyOption).filter(UrgencyOption.name == inp.urgencia).first()
        if not urgency:
            urgency = db.query(UrgencyOption).first()
        if not urgency:
            urgency = UrgencyOption(name=inp.urgencia, surcharge_percent=0.0, estimated_turnaround="3 a 5 días hábiles")

        # 3. Método de entrega
        delivery = db.query(DeliveryMethod).filter(DeliveryMethod.name == inp.metodo_entrega).first()
        if not delivery:
            delivery = db.query(DeliveryMethod).first()
        if not delivery:
            delivery = DeliveryMethod(name=inp.metodo_entrega, packaging_cost=0.0)

        # 4. Mapas de Materiales y Post-Procesos
        all_materials = ParameterService.list_materials(db, active_only=False)
        materials_map = {m.name: m for m in all_materials}

        all_posts = ParameterService.list_post_processes(db)
        posts_map = {p.name: p for p in all_posts}

        # 5. Escala de descuentos
        discounts = ParameterService.list_quantity_discounts(db)

        return rates, service, urgency, delivery, materials_map, posts_map, discounts

    @classmethod
    def calculate_from_input(cls, db: Session, inp: OrderCalculationInput) -> OrderCalculationBreakdown:
        """Calcula el desglose financiero integral de la cotización multi-pieza sin persistir."""
        rates, service, urgency, delivery, materials_map, posts_map, discounts = cls.resolve_order_parameters(db, inp)

        return QuotingEngine.compute_order(
            order=inp,
            rates=rates,
            service=service,
            urgency=urgency,
            delivery=delivery,
            materials_map=materials_map,
            post_procs_map=posts_map,
            discounts=discounts
        )

    @classmethod
    def generate_next_correlative(cls, db: Session) -> str:
        """
        Genera el correlativo oficial secuencial en formato COT-YYYY-MM-XXX
        garantizando unicidad y actualizando el folio del taller.
        """
        rates = ParameterService.get_or_create_general_rates(db)
        now = datetime.now()
        year = now.year
        month = f"{now.month:02d}"

        next_folio = rates.folio_actual
        correlative = f"COT-{year}-{month}-{next_folio}"

        # Verificar colisión si existiera
        existing = db.query(Cotizacion).filter(Cotizacion.correlativo == correlative).first()
        while existing:
            next_folio += 1
            correlative = f"COT-{year}-{month}-{next_folio}"
            existing = db.query(Cotizacion).filter(Cotizacion.correlativo == correlative).first()

        rates.folio_actual = next_folio + 1
        db.commit()

        return correlative

    @classmethod
    def create_quote(cls, db: Session, quote_in: CotizacionCreate) -> Cotizacion:
        """
        Crea y persiste una cotización formal multi-pieza con sus líneas de detalle (CotizacionItem).
        """
        # 1. Obtener cálculo matemático exacto
        order_calc_in = OrderCalculationInput(
            cliente_nombre=quote_in.cliente_nombre,
            cliente_contacto=quote_in.cliente_contacto,
            cliente_email=quote_in.cliente_email,
            cliente_ciudad=quote_in.cliente_ciudad,
            servicio_tipo=quote_in.servicio_tipo,
            horas_diseno_cad=quote_in.horas_diseno_cad,
            urgencia=quote_in.urgencia,
            metodo_entrega=quote_in.metodo_entrega,
            ajuste_manual=quote_in.ajuste_manual,
            aplica_iva=quote_in.aplica_iva,
            items=[ItemCalculationInput(**it.model_dump()) for it in quote_in.items],
            hardware_items=[HardwareCalculationInput(**hw.model_dump()) for hw in (quote_in.hardware_items or [])]
        )

        breakdown = cls.calculate_from_input(db, order_calc_in)
        rates = ParameterService.get_or_create_general_rates(db)
        service = db.query(ServiceType).filter(ServiceType.name == quote_in.servicio_tipo).first()
        includes_printing = service.includes_printing if service else True
        includes_design = service.includes_design if service else False

        # 2. Generar correlativo secuencial
        correlative = cls.generate_next_correlative(db)

        # 3. Instanciar Entidad Padre (Cotizacion)
        cotizacion = Cotizacion(
            correlativo=correlative,
            estado=quote_in.estado or "Emitida",
            cliente_nombre=quote_in.cliente_nombre.strip(),
            cliente_contacto=quote_in.cliente_contacto.strip() if quote_in.cliente_contacto else None,
            cliente_email=quote_in.cliente_email.strip() if quote_in.cliente_email else None,
            cliente_ciudad=quote_in.cliente_ciudad.strip() if quote_in.cliente_ciudad else "Buin",
            servicio_tipo=quote_in.servicio_tipo,
            includes_printing=includes_printing,
            includes_design=includes_design,
            horas_diseno_cad=quote_in.horas_diseno_cad,
            urgencia=quote_in.urgencia,
            recargo_urgencia_percent=breakdown.urgencia_surcharge_percent,
            plazo_entrega_estimado=breakdown.plazo_entrega_estimado,
            metodo_entrega=quote_in.metodo_entrega,
            embalaje_clp=breakdown.embalaje_clp,
            ajuste_manual=breakdown.ajuste_manual,
            aplica_iva=quote_in.aplica_iva,
            notas=quote_in.notas,
            tarifa_hora_maquina=rates.tarifa_hora_maquina,
            tarifa_hora_cad=rates.tarifa_hora_cad,
            margen_produccion_percent=rates.margen_produccion,
            merma_material_percent=rates.merma_material,
            tasa_iva_percent=rates.tasa_iva,
            dias_validez=rates.dias_validez_cotizacion,
            total_piezas_unidades=breakdown.total_piezas_unidades,
            peso_total_gramos=breakdown.peso_total_gramos,
            tiempo_total_horas=breakdown.tiempo_total_horas,
            subtotal_piezas_neto=breakdown.subtotal_piezas_neto,
            subtotal_cad_neto=breakdown.subtotal_cad_neto,
            subtotal_hardware_neto=breakdown.subtotal_hardware_neto,
            subtotal_operacional=breakdown.subtotal_operacional,
            recargo_urgencia_clp=breakdown.recargo_urgencia_clp,
            total_neto=breakdown.total_neto,
            iva_clp=breakdown.iva_clp,
            total_final=breakdown.total_final
        )

        db.add(cotizacion)
        db.flush()  # Obtener cotizacion.id

        # 4. Instanciar Entidades Hijas de Piezas 3D (CotizacionItem)
        for it_b in breakdown.items:
            item_entity = CotizacionItem(
                cotizacion_id=cotizacion.id,
                nombre_pieza=it_b.nombre_pieza,
                material=it_b.material,
                material_cost_per_kg=it_b.material_cost_per_kg,
                material_difficulty_factor=it_b.material_difficulty_factor,
                gramos_por_pieza=it_b.gramos_por_pieza,
                horas_impresion_por_pieza=it_b.horas_impresion_por_pieza,
                cantidad=it_b.cantidad,
                post_proceso=it_b.post_proceso,
                tarifa_post_proceso=it_b.tarifa_post_proceso,
                costo_material_unitario=it_b.costo_material_unitario,
                costo_maquina_unitario=it_b.costo_maquina_unitario,
                costo_produccion_unitario=it_b.costo_produccion_unitario,
                precio_impresion_unitario_base=it_b.precio_impresion_unitario_base,
                descuento_porcentaje=it_b.descuento_porcentaje,
                descuento_monto=it_b.descuento_monto,
                precio_impresion_neto_total=it_b.precio_impresion_neto_total,
                costo_post_proceso_total=it_b.costo_post_proceso_total,
                subtotal_pieza_neto=it_b.subtotal_pieza_neto
            )
            db.add(item_entity)

        # 5. Instanciar Entidades Hijas de Hardware e Insumos (CotizacionHardware)
        for hw_b in breakdown.hardware_items:
            hw_entity = CotizacionHardware(
                cotizacion_id=cotizacion.id,
                nombre_insumo=hw_b.nombre_insumo,
                cantidad=hw_b.cantidad,
                costo_unitario_clp=hw_b.costo_unitario_clp,
                aplicar_margen=hw_b.aplicar_margen,
                precio_unitario_venta_clp=hw_b.precio_unitario_venta_clp,
                subtotal_neto_clp=hw_b.subtotal_neto_clp
            )
            db.add(hw_entity)

        db.commit()
        db.refresh(cotizacion)

        logger.info(
            "Cotización multi-pieza formal emitida: %s | Cliente: %s | Piezas: %d (%d un.) | Insumos: %d | Total: $%d CLP",
            cotizacion.correlativo,
            cotizacion.cliente_nombre,
            len(cotizacion.items),
            cotizacion.total_piezas_unidades,
            len(cotizacion.hardware_items),
            int(cotizacion.total_final)
        )

        return cotizacion

    @classmethod
    def get_by_id(cls, db: Session, quote_id: int) -> Optional[Cotizacion]:
        """Obtiene una cotización por su ID primario con carga ansiosa de piezas, hardware y gastos."""
        return (
            db.query(Cotizacion)
            .options(
                joinedload(Cotizacion.items),
                joinedload(Cotizacion.hardware_items),
                joinedload(Cotizacion.gastos)
            )
            .filter(Cotizacion.id == quote_id)
            .first()
        )

    @classmethod
    def get_by_correlative(cls, db: Session, correlative: str) -> Optional[Cotizacion]:
        """Obtiene una cotización por su folio correlativo único con carga ansiosa de relaciones."""
        return (
            db.query(Cotizacion)
            .options(
                joinedload(Cotizacion.items),
                joinedload(Cotizacion.hardware_items),
                joinedload(Cotizacion.gastos)
            )
            .filter(Cotizacion.correlativo == correlative)
            .first()
        )

    @classmethod
    def list_quotes(
        cls,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        skip: int = 0,
        limit: int = 200
    ) -> List[Cotizacion]:
        """Recupera la lista de cotizaciones con filtros combinados y carga ansiosa de relaciones."""
        query = db.query(Cotizacion).options(
            joinedload(Cotizacion.items),
            joinedload(Cotizacion.hardware_items),
            joinedload(Cotizacion.gastos)
        )

        if status and status.strip():
            query = query.filter(Cotizacion.estado == status.strip())

        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Cotizacion.cliente_nombre.ilike(term),
                    Cotizacion.cliente_contacto.ilike(term),
                    Cotizacion.cliente_ciudad.ilike(term),
                    Cotizacion.correlativo.ilike(term)
                )
            )

        if date_from and date_from.strip():
            try:
                dt_from = datetime.strptime(date_from.strip(), "%Y-%m-%d")
                query = query.filter(Cotizacion.created_at >= dt_from)
            except ValueError:
                pass

        if date_to and date_to.strip():
            try:
                dt_to = datetime.strptime(date_to.strip(), "%Y-%m-%d").replace(hour=23, minute=59, second=59)
                query = query.filter(Cotizacion.created_at <= dt_to)
            except ValueError:
                pass

        return query.order_by(desc(Cotizacion.id)).offset(skip).limit(limit).all()

    @classmethod
    def update_quote(cls, db: Session, quote_id: int, quote_in: CotizacionCreate) -> Cotizacion:
        """
        Actualiza una cotización existente manteniendo su folio correlativo original,
        recalculando todos los agregados financieros y sustituyendo la lista de piezas técnicas.
        """
        cotizacion = cls.get_by_id(db, quote_id)
        if not cotizacion:
            raise ValueError(f"Cotización #{quote_id} no encontrada para actualización.")

        order_calc_in = OrderCalculationInput(
            cliente_nombre=quote_in.cliente_nombre,
            cliente_contacto=quote_in.cliente_contacto,
            cliente_email=quote_in.cliente_email,
            cliente_ciudad=quote_in.cliente_ciudad,
            servicio_tipo=quote_in.servicio_tipo,
            horas_diseno_cad=quote_in.horas_diseno_cad,
            urgencia=quote_in.urgencia,
            metodo_entrega=quote_in.metodo_entrega,
            ajuste_manual=quote_in.ajuste_manual,
            aplica_iva=quote_in.aplica_iva,
            items=[ItemCalculationInput(**it.model_dump()) for it in quote_in.items],
            hardware_items=[HardwareCalculationInput(**hw.model_dump()) for hw in (quote_in.hardware_items or [])]
        )

        breakdown = cls.calculate_from_input(db, order_calc_in)
        rates = ParameterService.get_or_create_general_rates(db)
        service = db.query(ServiceType).filter(ServiceType.name == quote_in.servicio_tipo).first()
        includes_printing = service.includes_printing if service else True
        includes_design = service.includes_design if service else False

        # Actualizar datos cabecera preservando el correlativo original
        cotizacion.cliente_nombre = quote_in.cliente_nombre.strip()
        cotizacion.cliente_contacto = quote_in.cliente_contacto.strip() if quote_in.cliente_contacto else None
        cotizacion.cliente_email = quote_in.cliente_email.strip() if quote_in.cliente_email else None
        cotizacion.cliente_ciudad = quote_in.cliente_ciudad.strip() if quote_in.cliente_ciudad else "Buin"
        cotizacion.servicio_tipo = quote_in.servicio_tipo
        cotizacion.includes_printing = includes_printing
        cotizacion.includes_design = includes_design
        cotizacion.horas_diseno_cad = quote_in.horas_diseno_cad
        cotizacion.urgencia = quote_in.urgencia
        cotizacion.recargo_urgencia_percent = breakdown.urgencia_surcharge_percent
        cotizacion.plazo_entrega_estimado = breakdown.plazo_entrega_estimado
        cotizacion.metodo_entrega = quote_in.metodo_entrega
        cotizacion.embalaje_clp = breakdown.embalaje_clp
        cotizacion.ajuste_manual = breakdown.ajuste_manual
        cotizacion.aplica_iva = quote_in.aplica_iva
        if quote_in.estado:
            cotizacion.estado = quote_in.estado
        cotizacion.notas = quote_in.notas

        cotizacion.tarifa_hora_maquina = rates.tarifa_hora_maquina
        cotizacion.tarifa_hora_cad = rates.tarifa_hora_cad
        cotizacion.margen_produccion_percent = rates.margen_produccion
        cotizacion.merma_material_percent = rates.merma_material
        cotizacion.tasa_iva_percent = rates.tasa_iva
        cotizacion.dias_validez = rates.dias_validez_cotizacion

        cotizacion.total_piezas_unidades = breakdown.total_piezas_unidades
        cotizacion.peso_total_gramos = breakdown.peso_total_gramos
        cotizacion.tiempo_total_horas = breakdown.tiempo_total_horas
        cotizacion.subtotal_piezas_neto = breakdown.subtotal_piezas_neto
        cotizacion.subtotal_cad_neto = breakdown.subtotal_cad_neto
        cotizacion.subtotal_hardware_neto = breakdown.subtotal_hardware_neto
        cotizacion.subtotal_operacional = breakdown.subtotal_operacional
        cotizacion.recargo_urgencia_clp = breakdown.recargo_urgencia_clp
        cotizacion.total_neto = breakdown.total_neto
        cotizacion.iva_clp = breakdown.iva_clp
        cotizacion.total_final = breakdown.total_final
        cotizacion.updated_at = datetime.now(timezone.utc)

        # Eliminar ítems y hardware existentes y recrear
        db.query(CotizacionItem).filter(CotizacionItem.cotizacion_id == cotizacion.id).delete()
        db.query(CotizacionHardware).filter(CotizacionHardware.cotizacion_id == cotizacion.id).delete()
        db.flush()

        for it_b in breakdown.items:
            item_entity = CotizacionItem(
                cotizacion_id=cotizacion.id,
                nombre_pieza=it_b.nombre_pieza,
                material=it_b.material,
                material_cost_per_kg=it_b.material_cost_per_kg,
                material_difficulty_factor=it_b.material_difficulty_factor,
                gramos_por_pieza=it_b.gramos_por_pieza,
                horas_impresion_por_pieza=it_b.horas_impresion_por_pieza,
                cantidad=it_b.cantidad,
                post_proceso=it_b.post_proceso,
                tarifa_post_proceso=it_b.tarifa_post_proceso,
                costo_material_unitario=it_b.costo_material_unitario,
                costo_maquina_unitario=it_b.costo_maquina_unitario,
                costo_produccion_unitario=it_b.costo_produccion_unitario,
                precio_impresion_unitario_base=it_b.precio_impresion_unitario_base,
                descuento_porcentaje=it_b.descuento_porcentaje,
                descuento_monto=it_b.descuento_monto,
                precio_impresion_neto_total=it_b.precio_impresion_neto_total,
                costo_post_proceso_total=it_b.costo_post_proceso_total,
                subtotal_pieza_neto=it_b.subtotal_pieza_neto
            )
            db.add(item_entity)

        for hw_b in breakdown.hardware_items:
            hw_entity = CotizacionHardware(
                cotizacion_id=cotizacion.id,
                nombre_insumo=hw_b.nombre_insumo,
                cantidad=hw_b.cantidad,
                costo_unitario_clp=hw_b.costo_unitario_clp,
                aplicar_margen=hw_b.aplicar_margen,
                precio_unitario_venta_clp=hw_b.precio_unitario_venta_clp,
                subtotal_neto_clp=hw_b.subtotal_neto_clp
            )
            db.add(hw_entity)

        db.commit()
        db.refresh(cotizacion)
        logger.info("Cotización %s actualizada exitosamente.", cotizacion.correlativo)
        return cotizacion

    @classmethod
    def update_status(cls, db: Session, quote_id: int, new_status: str) -> Optional[Cotizacion]:
        """Actualiza el estado comercial de una cotización con validación estricta y manejo de errores."""
        allowed_statuses = {"Borrador", "Emitida", "Aprobada", "Rechazada", "Entregada"}
        clean_status = new_status.strip() if new_status else ""
        if clean_status not in allowed_statuses:
            raise ValueError(f"Estado '{clean_status}' no válido. Estados permitidos: {', '.join(sorted(allowed_statuses))}")

        cotizacion = cls.get_by_id(db, quote_id)
        if not cotizacion:
            return None

        try:
            cotizacion.estado = clean_status
            cotizacion.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(cotizacion)
            logger.info("Estado de cotización %s modificado a: %s", cotizacion.correlativo, clean_status)
            return cotizacion
        except Exception as exc:
            db.rollback()
            logger.error("Error al persistir cambio de estado para cotización #%d: %s", quote_id, exc, exc_info=True)
            raise

    @classmethod
    def delete_quote(cls, db: Session, quote_id: int) -> bool:
        """Elimina una cotización y todas sus piezas asociadas (cascade)."""
        cotizacion = cls.get_by_id(db, quote_id)
        if cotizacion:
            db.delete(cotizacion)
            db.commit()
            logger.info("Cotización #%d eliminada exitosamente.", quote_id)
            return True
        return False

    @classmethod
    def get_pipeline_metrics(cls, db: Session) -> Dict[str, Any]:
        """Calcula el resumen del embudo/flujo de cotizaciones agrupadas por estado."""
        all_quotes = db.query(Cotizacion).all()
        statuses = ["Borrador", "Emitida", "Aprobada", "Rechazada", "Entregada"]
        metrics = {st: {"count": 0, "total": 0} for st in statuses}
        total_monto_general = 0
        total_cotizaciones = len(all_quotes)

        for q in all_quotes:
            st = q.estado if q.estado in metrics else "Emitida"
            monto = int(round(q.total_final or 0))
            metrics[st]["count"] += 1
            metrics[st]["total"] += monto
            total_monto_general += monto

        aprobadas_entregadas = metrics["Aprobada"]["count"] + metrics["Entregada"]["count"]
        emitidas = metrics["Emitida"]["count"]
        base_decision = emitidas + aprobadas_entregadas + metrics["Rechazada"]["count"]
        tasa_conversion = round((aprobadas_entregadas / base_decision * 100), 1) if base_decision > 0 else 0.0

        return {
            "statuses": metrics,
            "total_cotizaciones": total_cotizaciones,
            "total_monto_general": total_monto_general,
            "aprobadas_entregadas": aprobadas_entregadas,
            "tasa_conversion": tasa_conversion
        }

    @classmethod
    def add_gasto(
        cls,
        db: Session,
        quote_id: int,
        categoria: str,
        descripcion: str,
        monto: int,
        fecha: Optional[datetime] = None
    ) -> GastoCotizacion:
        """Registra un gasto real imputado a una cotización."""
        cotizacion = cls.get_by_id(db, quote_id)
        if not cotizacion:
            raise ValueError(f"Cotización #{quote_id} no encontrada.")

        gasto = GastoCotizacion(
            cotizacion_id=quote_id,
            categoria=categoria.strip() if categoria else "Otros",
            descripcion=descripcion.strip(),
            monto=int(monto),
            fecha=fecha or datetime.now(timezone.utc)
        )
        db.add(gasto)
        db.commit()
        db.refresh(gasto)
        logger.info("Gasto registrado en cotización %s: %s - $%d CLP", cotizacion.correlativo, gasto.descripcion, gasto.monto)
        return gasto

    @classmethod
    def delete_gasto(cls, db: Session, quote_id: int, gasto_id: int) -> bool:
        """Elimina un gasto registrado."""
        gasto = db.query(GastoCotizacion).filter(
            GastoCotizacion.id == gasto_id,
            GastoCotizacion.cotizacion_id == quote_id
        ).first()
        if gasto:
            db.delete(gasto)
            db.commit()
            logger.info("Gasto #%d eliminado de cotización #%d.", gasto_id, quote_id)
            return True
        return False

    @classmethod
    def export_csv(
        cls,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None
    ) -> str:
        """Exporta el historial de cotizaciones multi-pieza a CSV delimitado por punto y coma."""
        quotes = cls.list_quotes(db, search=search, status=status, date_from=date_from, date_to=date_to, skip=0, limit=2000)

        output = io.StringIO()
        writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_MINIMAL)

        # Encabezados en español compatibles con Excel
        writer.writerow([
            "Folio Cotización",
            "Fecha Emisión",
            "Estado",
            "Cliente",
            "Contacto (IG/WhatsApp)",
            "Correo",
            "Ciudad",
            "Tipo Servicio",
            "N° Piezas Distintas",
            "Total Unidades",
            "N° Insumos Hardware",
            "Peso Total (g)",
            "Tiempo Impresión Total (h)",
            "Horas CAD",
            "Resumen de Piezas",
            "Subtotal Piezas ($)",
            "Subtotal Hardware ($)",
            "Subtotal CAD ($)",
            "Recargo Urgencia ($)",
            "Embalaje / Despacho ($)",
            "Ajuste Manual ($)",
            "Subtotal Neto ($)",
            "IVA ($)",
            "Total Final CLP ($)",
            "Modalidad IVA",
            "Plazo Estimado"
        ])

        for q in quotes:
            piezas_str = " | ".join(
                [f"{it.nombre_pieza} ({it.cantidad}x {it.material})" for it in q.items]
            ) if q.items else "Sin piezas"

            writer.writerow([
                q.correlativo,
                q.created_at.strftime("%Y-%m-%d %H:%M"),
                q.estado,
                q.cliente_nombre,
                q.cliente_contacto or "",
                q.cliente_email or "",
                q.cliente_ciudad or "",
                q.servicio_tipo,
                len(q.items),
                q.total_piezas_unidades,
                len(q.hardware_items or []),
                f"{q.peso_total_gramos:.1f}",
                f"{q.tiempo_total_horas:.1f}",
                f"{q.horas_diseno_cad:.1f}",
                piezas_str,
                int(round(q.subtotal_piezas_neto)),
                int(round(getattr(q, "subtotal_hardware_neto", 0.0) or 0.0)),
                int(round(q.subtotal_cad_neto)),
                int(round(q.recargo_urgencia_clp)),
                int(round(q.embalaje_clp)),
                int(round(q.ajuste_manual)),
                int(round(q.total_neto)),
                int(round(q.iva_clp)),
                int(round(q.total_final)),
                q.aplica_iva,
                q.plazo_entrega_estimado
            ])

        return output.getvalue()
