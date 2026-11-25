"""
Servicio de Analítica, Métricas de Pipeline, Gastos Reales y Exportación en matriz3dlab.
Permite auditar el embudo de ventas, registrar gastos de taller post-entrega y exportar planillas CSV.
"""

import csv
import io
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from backend.models.quote import Cotizacion, GastoCotizacion
from backend.logger import logger


class QuoteAnalyticsService:
    """Gestiona métricas operacionales, gastos reales y exportaciones tabulares."""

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

        # Ganancia real acumulada de órdenes entregadas
        ganancia_real_entregadas = 0
        entregadas_conciliadas = 0
        for q in all_quotes:
            if q.estado == "Entregada":
                rec = cls.calculate_reconciliation(q)
                ganancia_real_entregadas += rec["ganancia_real_liquida"]
                if rec["esta_conciliada"]:
                    entregadas_conciliadas += 1

        return {
            "statuses": metrics,
            "total_cotizaciones": total_cotizaciones,
            "total_monto_general": total_monto_general,
            "aprobadas_entregadas": aprobadas_entregadas,
            "tasa_conversion": tasa_conversion,
            "ganancia_real_entregadas": ganancia_real_entregadas,
            "entregadas_conciliadas": entregadas_conciliadas
        }

    @classmethod
    def _calculate_estimated_costs(cls, quote: Cotizacion, tarifa_cad: float, neto_cobrado: int) -> Dict[str, Any]:
        """Calcula los costos de producción y rentabilidad proyectados en el presupuesto original."""
        costo_mat_est = sum(int(round((it.costo_material_unitario or 0.0) * (it.cantidad or 1))) for it in (quote.items or []))
        costo_maq_est = sum(int(round((it.costo_maquina_unitario or 0.0) * (it.cantidad or 1))) for it in (quote.items or []))
        costo_hw_est = sum(int(hw.costo_unitario_clp or 0) * int(hw.cantidad or 1) for hw in (quote.hardware_items or []))
        costo_emb_est = int(round(quote.embalaje_clp or 0))
        costo_cad_est = int(round((quote.horas_diseno_cad or 0.0) * tarifa_cad))

        costo_prod_est = costo_mat_est + costo_maq_est + costo_hw_est + costo_emb_est
        ganancia_est = neto_cobrado - costo_prod_est
        margen_est_pct = round((ganancia_est / neto_cobrado * 100.0), 1) if neto_cobrado > 0 else 0.0

        return {
            "costo_mat_est": costo_mat_est,
            "costo_maq_est": costo_maq_est,
            "costo_hw_est": costo_hw_est,
            "costo_emb_est": costo_emb_est,
            "costo_cad_est": costo_cad_est,
            "costo_prod_est": costo_prod_est,
            "ganancia_est": ganancia_est,
            "margen_est_pct": margen_est_pct,
        }

    @classmethod
    def _calculate_actual_items_detail(
        cls, quote: Cotizacion, tarifa_maq: float
    ) -> Tuple[List[Dict[str, Any]], int, int, bool]:
        """Calcula el detalle analítico y costo de consumos reales de cada pieza técnica."""
        items_detalle = []
        costo_mat_real_total = 0
        costo_maq_real_total = 0
        tiene_cierre_piezas = False

        for it in (quote.items or []):
            tiene_registro = it.gramos_reales_totales is not None or it.horas_impresion_reales_totales is not None
            if tiene_registro:
                tiene_cierre_piezas = True

            g_est = it.peso_subtotal_gramos
            h_est = it.tiempo_subtotal_horas
            g_real = it.gramos_reales_efectivos
            h_real = it.horas_impresion_reales_efectivas

            c_mat_it_est = int(round((it.costo_material_unitario or 0.0) * (it.cantidad or 1)))
            c_mat_it_real = int(round((g_real / 1000.0) * (it.material_cost_per_kg or 15000.0)))

            c_maq_it_est = int(round((it.costo_maquina_unitario or 0.0) * (it.cantidad or 1)))
            c_maq_it_real = int(round(h_real * tarifa_maq))

            costo_mat_real_total += c_mat_it_real
            costo_maq_real_total += c_maq_it_real

            items_detalle.append({
                "item_id": it.id,
                "nombre_pieza": it.nombre_pieza,
                "material": it.material,
                "cantidad": it.cantidad,
                "gramos_estimados": g_est,
                "gramos_reales": g_real,
                "costo_material_estimado": c_mat_it_est,
                "costo_material_real": c_mat_it_real,
                "horas_estimadas": h_est,
                "horas_reales": h_real,
                "costo_maquina_estimado": c_maq_it_est,
                "costo_maquina_real": c_maq_it_real,
                "tiene_registro_real": tiene_registro
            })

        return items_detalle, costo_mat_real_total, costo_maq_real_total, tiene_cierre_piezas

    @classmethod
    def calculate_reconciliation(cls, quote: Cotizacion) -> Dict[str, Any]:
        """Calcula la conciliación exhaustiva entre costos presupuestados y costos reales consumidos."""
        neto_cobrado = int(round(quote.total_neto or 0))
        tarifa_maq = float(quote.tarifa_hora_maquina or 1000.0)
        tarifa_cad = float(quote.tarifa_hora_cad or 6000.0)

        # 1. Costos Estimados (del presupuesto original)
        est = cls._calculate_estimated_costs(quote, tarifa_cad, neto_cobrado)

        # 2. Costos Reales de Piezas y Cierre Operacional
        items_detalle, costo_mat_real_tot, costo_maq_real_tot, tiene_cierre_piezas = cls._calculate_actual_items_detail(
            quote, tarifa_maq
        )

        tiene_cierre_global = quote.horas_diseno_cad_reales is not None or quote.costo_envio_embalaje_real_clp is not None
        esta_conciliada = tiene_cierre_piezas or tiene_cierre_global

        costo_hw_real = est["costo_hw_est"]
        costo_emb_real = int(quote.costo_envio_embalaje_real_clp) if quote.costo_envio_embalaje_real_clp is not None else est["costo_emb_est"]
        horas_cad_real = float(quote.horas_diseno_cad_reales) if quote.horas_diseno_cad_reales is not None else float(quote.horas_diseno_cad or 0.0)
        costo_cad_real = int(round(horas_cad_real * tarifa_cad))

        gastos_extras_reales = sum(int(g.monto or 0) for g in (quote.gastos or []))
        costo_prod_real = costo_mat_real_tot + costo_maq_real_tot + costo_hw_real + costo_emb_real
        costo_total_real = costo_prod_real + gastos_extras_reales

        ganancia_real_liquida = neto_cobrado - costo_total_real
        margen_real_pct = round((ganancia_real_liquida / neto_cobrado * 100.0), 1) if neto_cobrado > 0 else 0.0

        ganancia_real_sin_cad = ganancia_real_liquida
        ganancia_real_con_cad = ganancia_real_liquida - costo_cad_real
        variacion_ganancia = ganancia_real_liquida - est["ganancia_est"]

        return {
            "cotizacion_id": quote.id,
            "correlativo": quote.correlativo,
            "cliente_nombre": quote.cliente_nombre,
            "estado": quote.estado,
            "total_cobrado_neto": neto_cobrado,
            "costo_produccion_estimado": est["costo_prod_est"],
            "ganancia_estimada": est["ganancia_est"],
            "margen_estimado_pct": est["margen_est_pct"],
            "costo_produccion_real": costo_prod_real,
            "gastos_extras_reales": gastos_extras_reales,
            "costo_total_real": costo_total_real,
            "ganancia_real_liquida": ganancia_real_liquida,
            "margen_real_pct": margen_real_pct,
            "variacion_ganancia": variacion_ganancia,
            "es_ahorro": variacion_ganancia >= 0,
            "costo_cad_estimado": est["costo_cad_est"],
            "costo_cad_real": costo_cad_real,
            "horas_cad_estimadas": float(quote.horas_diseno_cad or 0.0),
            "horas_cad_reales": horas_cad_real,
            "costo_embalaje_estimado": est["costo_emb_est"],
            "costo_embalaje_real": costo_emb_real,
            "ganancia_real_con_cad": ganancia_real_con_cad,
            "ganancia_real_sin_cad": ganancia_real_sin_cad,
            "esta_conciliada": esta_conciliada,
            "items": items_detalle,
            "gastos": quote.gastos or []
        }

    @classmethod
    def save_actuals(
        cls,
        db: Session,
        quote: Cotizacion,
        horas_cad_reales: Optional[float],
        costo_embalaje_real: Optional[int],
        items_actuals: List[Dict[str, Any]]
    ) -> Cotizacion:
        """Persiste las métricas reales de producción consumidas en la orden y sus piezas."""
        quote.horas_diseno_cad_reales = horas_cad_reales
        quote.costo_envio_embalaje_real_clp = costo_embalaje_real

        items_map = {it.id: it for it in (quote.items or [])}
        for item_data in items_actuals:
            item_id = item_data.get("item_id")
            if item_id in items_map:
                it = items_map[item_id]
                if "gramos_reales_totales" in item_data:
                    it.gramos_reales_totales = item_data["gramos_reales_totales"]
                if "horas_impresion_reales_totales" in item_data:
                    it.horas_impresion_reales_totales = item_data["horas_impresion_reales_totales"]

        db.commit()
        db.refresh(quote)
        logger.info(
            "Cierre real de producción guardado exitosamente para cotización %s (#%d)",
            quote.correlativo,
            quote.id
        )
        return quote

    @classmethod
    def add_gasto(
        cls,
        db: Session,
        quote: Cotizacion,
        categoria: str,
        descripcion: str,
        monto: int,
        fecha: Optional[datetime] = None
    ) -> GastoCotizacion:
        """Registra un gasto real imputado a una cotización."""
        gasto = GastoCotizacion(
            cotizacion_id=quote.id,
            categoria=categoria.strip() if categoria else "Otros",
            descripcion=descripcion.strip(),
            monto=int(monto),
            fecha=fecha or datetime.now(timezone.utc)
        )
        db.add(gasto)
        db.commit()
        db.refresh(gasto)
        logger.info(
            "Gasto registrado en cotización %s: %s - $%d CLP",
            quote.correlativo,
            gasto.descripcion,
            gasto.monto
        )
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
    def export_csv(cls, quotes: List[Cotizacion]) -> str:
        """Exporta una lista de cotizaciones a formato CSV delimitado por punto y coma."""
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
