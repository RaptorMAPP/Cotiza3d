"""
Generador de Documentos PDF Ejecutivos Bilingües (ES/EN) para clientes en Cotiza3D.
Produce la vista formal de cotización comercial multi-pieza con logotipo personalizado opcional,
ocultando costos internos y márgenes de taller.
"""

from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import io
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    HRFlowable, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm

from backend.config import settings
from backend.models.quote import Cotizacion
from backend.logger import logger
from backend.services.i18n import I18nService
from backend.services.pdf_styles import get_pdf_palette, get_pdf_styles


class PDFQuoteGenerator:
    """Genera documentos PDF de presentación ejecutiva bilingüe para cotizaciones multi-pieza."""

    @classmethod
    def _resolve_context(cls, rates: Optional[Any], profile: Optional[Any]) -> tuple[Any, Any]:
        """Carga las tarifas y el perfil corporativo desde base de datos si no fueron provistos."""
        if rates is not None and profile is not None:
            return rates, profile
        from backend.database import SessionLocal
        from backend.services.parameter_service import ParameterService
        from backend.services.profile_service import ProfileService
        db_temp = SessionLocal()
        try:
            resolved_rates = rates or ParameterService.get_or_create_general_rates(db_temp)
            resolved_prof = profile or ProfileService.get_active_profile(db_temp)
            return resolved_rates, resolved_prof
        except Exception as exc:
            logger.warning("No se pudo resolver contexto extendido para PDF: %s", exc)
            return rates, profile
        finally:
            db_temp.close()

    @staticmethod
    def _build_logo_flowable(profile: Any) -> Optional[Image]:
        """Construye un flowable Image escalado proporcionalmente si existe ./uploads/logo.png."""
        has_custom = getattr(profile, "logo_path", None)
        logo_file = Path(settings.UPLOADS_DIR) / "logo.png"
        if not has_custom or not logo_file.is_file():
            return None
        try:
            img = Image(str(logo_file))
            max_w, max_h = 2.4 * cm, 1.3 * cm
            ratio = min(max_w / max(1.0, float(img.imageWidth)), max_h / max(1.0, float(img.imageHeight)))
            img.drawWidth = img.imageWidth * ratio
            img.drawHeight = img.imageHeight * ratio
            return img
        except Exception as exc:
            logger.warning("No se pudo incrustar logo en PDF: %s", exc)
            return None

    @classmethod
    def _build_header_section(
        cls, quote: Cotizacion, rates: Any, profile: Any, lang: str, p_styles: Dict[str, Any], c_brand: Any
    ) -> List[Any]:
        """Construye el encabezado institucional con logotipo opcional, marca e idioma activo."""
        tr = I18nService.translate
        brand_name = (getattr(profile, "brand_name", None) or getattr(rates, "nombre_taller", None) or "COTIZA3D").upper()
        location = getattr(rates, "ubicacion_taller", None) or ""
        tagline = f"{tr('pdf.workshop_tagline', lang)}" + (f" • {location}" if location else "")
        status_txt = I18nService.translate_status(quote.estado, lang).upper()

        title_para = Paragraph(f"<b>{brand_name}</b><br/><font size=8 color='#64748B'>{tagline}</font>", p_styles["title"])
        badge_para = Paragraph(
            f"{tr('pdf.formal_quote', lang)}<br/><b>{quote.correlative}</b><br/>"
            f"<font size=8 color='#64748B'>{tr('pdf.status_label', lang)}: {status_txt}</font>",
            p_styles["badge"]
        )
        logo_img = cls._build_logo_flowable(profile)
        if logo_img:
            header_table = Table([[logo_img, title_para, badge_para]], colWidths=[2.7 * cm, 8.8 * cm, 7.0 * cm])
        else:
            header_table = Table([[title_para, badge_para]], colWidths=[11.5 * cm, 7.0 * cm])

        header_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        return [header_table, Spacer(1, 4), HRFlowable(width="100%", thickness=1.5, color=c_brand, spaceBefore=2, spaceAfter=8)]

    @classmethod
    def _build_client_section(cls, quote: Cotizacion, lang: str, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye la tarjeta bilingüe de datos de cliente y metadatos comerciales."""
        tr = I18nService.translate
        na = tr("pdf.not_provided", lang)
        created_str = quote.created_at.strftime("%d/%m/%Y")
        validity_date = (quote.created_at + timedelta(days=quote.dias_validez)).strftime("%d/%m/%Y")

        client_info_text = (
            f"<b>{tr('pdf.client_label', lang)}:</b> {quote.cliente_nombre}<br/>"
            f"<b>{tr('pdf.contact_label', lang)}:</b> {quote.cliente_contacto or na}<br/>"
            f"<b>{tr('pdf.email_label', lang)}:</b> {quote.cliente_email or na}<br/>"
            f"<b>{tr('pdf.city_label', lang)}:</b> {quote.cliente_ciudad or na}"
        )
        offer_meta_text = (
            f"<b>{tr('pdf.quote_num', lang)}:</b> <b>{quote.correlative}</b><br/>"
            f"<b>{tr('pdf.issue_date', lang)}:</b> {created_str}<br/>"
            f"<b>{tr('pdf.validity', lang)}:</b> {quote.dias_validez} {tr('pdf.days_until', lang)} {validity_date})<br/>"
            f"<b>{tr('pdf.turnaround', lang)}:</b> <b>{quote.plazo_entrega_estimado}</b><br/>"
            f"<b>{tr('pdf.delivery', lang)}:</b> {quote.metodo_entrega}<br/>"
            f"<b>{tr('pdf.tax_mode', lang)}:</b> {quote.aplica_iva}"
        )
        info_table = Table(
            [
                [Paragraph(f"<b>{tr('pdf.client_data', lang)}</b>", p_styles["section_heading"]),
                 Paragraph(f"<b>{tr('pdf.offer_details', lang)}</b>", p_styles["section_heading"])],
                [Paragraph(client_info_text, p_styles["body"]), Paragraph(offer_meta_text, p_styles["body"])]
            ],
            colWidths=[9.25 * cm, 9.25 * cm]
        )
        info_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), palette["light_bg"]),
            ("BOX", (0, 0), (-1, -1), 1, palette["border"]),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        return info_table

    @classmethod
    def _append_quote_rows(
        cls, rows: List[List[Any]], quote: Cotizacion, lang: str, currency: str, p_styles: Dict[str, Any]
    ) -> None:
        """Agrega las filas de piezas 3D, hardware y diseño CAD a la tabla comercial."""
        tr = I18nService.translate
        fmt = lambda val: I18nService.format_money(val, currency)
        body, right, right_b = p_styles["body"], p_styles["right"], p_styles["right_bold"]

        for idx, it in enumerate(quote.items, start=1):
            unit_p = int(round(it.subtotal_pieza_neto / it.cantidad)) if it.cantidad > 0 else 0
            spec = f"<b>{tr('pdf.material_label', lang)}:</b> {it.material}<br/><font size=7.5 color='#475569'>{tr('pdf.finish_label', lang)}: {it.post_proceso}</font>"
            rows.append([
                Paragraph(str(idx), body), Paragraph(f"<b>{it.nombre_pieza}</b>", body), Paragraph(spec, body),
                Paragraph(f"<b>{it.cantidad}</b>", ParagraphStyle(f"C_{idx}", parent=body, alignment=1)),
                Paragraph(fmt(unit_p), right), Paragraph(f"<b>{fmt(it.subtotal_pieza_neto)}</b>", right_b)
            ])

        cur_idx = len(quote.items)
        for hw in (getattr(quote, "hardware_items", None) or []):
            cur_idx += 1
            rows.append([
                Paragraph(str(cur_idx), body),
                Paragraph(f"<b>{hw.nombre_insumo}</b><br/><font size=7.5 color='#64748B'>{tr('pdf.hw_sub', lang)}</font>", body),
                Paragraph(f"<b>{tr('pdf.hw_type', lang)}</b><br/><font size=7.5 color='#475569'>{tr('pdf.hw_cat', lang)}</font>", body),
                Paragraph(f"<b>{hw.cantidad}</b>", ParagraphStyle(f"CH_{cur_idx}", parent=body, alignment=1)),
                Paragraph(fmt(hw.precio_unitario_venta_clp), right), Paragraph(f"<b>{fmt(hw.subtotal_neto_clp)}</b>", right_b)
            ])

        if quote.subtotal_cad_neto > 0:
            cur_idx += 1
            rows.append([
                Paragraph(str(cur_idx), body),
                Paragraph(f"<b>{tr('pdf.cad_title', lang)}</b><br/><font size=7.5 color='#64748B'>{tr('pdf.cad_sub', lang)}</font>", body),
                Paragraph(f"<b>{tr('pdf.cad_type', lang)}</b><br/><font size=7.5 color='#475569'>{tr('pdf.cad_cat', lang)}</font>", body),
                Paragraph("<b>1</b>", ParagraphStyle("CCAD", parent=body, alignment=1)),
                Paragraph(fmt(quote.subtotal_cad_neto), right), Paragraph(f"<b>{fmt(quote.subtotal_cad_neto)}</b>", right_b)
            ])

    @classmethod
    def _build_items_table(cls, quote: Cotizacion, lang: str, currency: str, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye la tabla detallada de piezas 3D, componentes de hardware y servicios CAD."""
        tr = I18nService.translate
        body_bold, right_bold = p_styles["body_bold"], p_styles["right_bold"]
        rows: List[List[Any]] = [[
            Paragraph("<b>#</b>", body_bold),
            Paragraph(f"<b>{tr('pdf.col_desc', lang)}</b>", body_bold),
            Paragraph(f"<b>{tr('pdf.col_spec', lang)}</b>", body_bold),
            Paragraph(f"<b>{tr('pdf.col_qty', lang)}</b>", ParagraphStyle("HdrCant", parent=body_bold, alignment=1)),
            Paragraph(f"<b>{tr('pdf.col_unit', lang)}</b>", right_bold),
            Paragraph(f"<b>{tr('pdf.col_sub', lang)}</b>", right_bold),
        ]]
        cls._append_quote_rows(rows, quote, lang, currency, p_styles)
        table = Table(rows, colWidths=[0.9 * cm, 6.6 * cm, 4.5 * cm, 1.5 * cm, 2.5 * cm, 2.5 * cm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("GRID", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("ALIGN", (0, 1), (0, -1), "CENTER"),
            ("ALIGN", (3, 1), (3, -1), "CENTER"),
        ]))
        return table

    @classmethod
    def _build_totals_table(cls, quote: Cotizacion, lang: str, currency: str, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye el resumen financiero consolidado con subtotales, recargos, IVA y total."""
        tr = I18nService.translate
        fmt = lambda val: I18nService.format_money(val, currency)
        body, right, right_b, title_s = p_styles["body"], p_styles["right"], p_styles["right_bold"], p_styles["title"]

        hw_items = getattr(quote, "hardware_items", []) or []
        sub_hw = getattr(quote, "subtotal_hardware_neto", 0.0) or sum(getattr(h, "subtotal_neto_clp", 0) for h in hw_items)
        sub_items = quote.subtotal_piezas_neto + quote.subtotal_cad_neto + sub_hw

        rows = [[Paragraph("", body), Paragraph(f"<b>{tr('pdf.subtotal_items', lang)}</b>", right), Paragraph(fmt(sub_items), right_b)]]
        if quote.recargo_urgencia_clp > 0:
            rows.append([Paragraph("", body), Paragraph(f"<b>{tr('pdf.urgency_row', lang)} ({int(quote.recargo_urgencia_percent)}%):</b>", right), Paragraph(fmt(quote.recargo_urgencia_clp), right)])
        if quote.embalaje_clp > 0:
            rows.append([Paragraph("", body), Paragraph(f"<b>{tr('pdf.shipping_row', lang)}</b>", right), Paragraph(fmt(quote.embalaje_clp), right)])
        if quote.ajuste_manual != 0:
            rows.append([Paragraph("", body), Paragraph(f"<b>{tr('pdf.adjustment_row', lang)}</b>", right), Paragraph(fmt(quote.ajuste_manual), right)])

        rows.append([Paragraph("", body), Paragraph(f"<b>{tr('pdf.subtotal_net', lang)}</b>", right_b), Paragraph(f"<b>{fmt(quote.total_neto)}</b>", right_b)])
        if quote.aplica_iva == "Con IVA":
            rows.append([Paragraph("", body), Paragraph(f"<b>IVA ({int(quote.tasa_iva_percent)}%):</b>", right), Paragraph(fmt(quote.iva_clp), right)])

        rows.append([
            Paragraph("", body),
            Paragraph(f"<b>{tr('pdf.total_to_pay', lang)} ({currency}):</b>", ParagraphStyle("TotLbl", parent=title_s, fontSize=10.5, textColor=palette["primary"], alignment=2)),
            Paragraph(f"<b>{fmt(quote.total_final)}</b>", ParagraphStyle("TotVal", parent=title_s, fontSize=12, textColor=palette["brand"], alignment=2)),
        ])
        table = Table(rows, colWidths=[9.5 * cm, 6.0 * cm, 3.0 * cm])
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("LINEABOVE", (1, -1), (-1, -1), 1, palette["brand"]),
            ("BACKGROUND", (1, -1), (-1, -1), colors.HexColor("#EFF6FF")),
        ]))
        return table

    @classmethod
    def _build_banking_and_terms(cls, quote: Cotizacion, rates: Any, lang: str, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> List[Any]:
        """Construye la sección bilingüe de transferencia bancaria y condiciones comerciales."""
        tr = I18nService.translate
        body = p_styles["body"]
        banco = getattr(rates, "banco", None) or "Banco de Chile"
        tipo = getattr(rates, "tipo_cuenta", None) or "Cuenta Corriente"
        num = getattr(rates, "numero_cuenta", None) or "123-45678-00"
        titular = getattr(rates, "titular_cuenta", None) or "Mi Taller 3D SpA"
        rut = getattr(rates, "rut_titular", None) or getattr(rates, "rut_empresa", "76.987.654-3")
        correo = getattr(rates, "correo_pagos", None) or getattr(rates, "correo_contacto", "pagos@mitaller3d.com")

        col_left = f"<b>{tr('pdf.bank_label', lang)}:</b> {banco}<br/><b>{tr('pdf.acc_type_label', lang)}:</b> {tipo}<br/><b>{tr('pdf.acc_num_label', lang)}:</b> {num}"
        col_right = f"<b>{tr('pdf.holder_label', lang)}:</b> {titular}<br/><b>{tr('pdf.tax_id_label', lang)}:</b> {rut}<br/><b>{tr('pdf.receipt_label', lang)}:</b> {correo}"

        bank_table = Table([[Paragraph(col_left, body), Paragraph(col_right, body)]], colWidths=[9.25 * cm, 9.25 * cm])
        bank_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("BOX", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        footer = Paragraph(f"<font size=7 color='#64748B'>• {tr('pdf.footer_terms', lang)} {quote.dias_validez} {tr('pdf.days_word', lang)}</font>", body)
        return [bank_table, Spacer(1, 6), footer]

    @staticmethod
    def _persist_pdf_backup(correlative: str, pdf_bytes: bytes) -> None:
        """Guarda una copia de respaldo del PDF generado en ./exports/ sin interrumpir si falla."""
        try:
            export_dir = Path(settings.EXPORTS_DIR)
            export_dir.mkdir(parents=True, exist_ok=True)
            (export_dir / f"{correlative}.pdf").write_bytes(pdf_bytes)
        except Exception as exc:
            logger.warning("No se pudo guardar PDF en disco (%s): %s", settings.EXPORTS_DIR, exc)

    @classmethod
    def generate_pdf_bytes(
        cls, quote: Cotizacion, rates: Optional[Any] = None, lang: str = "es", profile: Optional[Any] = None
    ) -> bytes:
        """Compila y retorna los bytes del PDF comercial respetando idioma, moneda y logotipo."""
        rates, profile = cls._resolve_context(rates, profile)
        active_lang = I18nService.normalize_lang(lang, getattr(profile, "default_language", "es"))
        currency = getattr(profile, "currency_code", "CLP") or "CLP"
        palette = get_pdf_palette()
        p_styles = get_pdf_styles(palette)
        tr = I18nService.translate

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=1.5 * cm, leftMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
        hw_count = len(getattr(quote, "hardware_items", []) or [])
        total_items = len(quote.items) + hw_count + (1 if quote.subtotal_cad_neto > 0 else 0)

        elements: List[Any] = [
            *cls._build_header_section(quote, rates, profile, active_lang, p_styles, palette["brand"]),
            cls._build_client_section(quote, active_lang, p_styles, palette),
            Spacer(1, 10),
            Paragraph(
                f"<b>{tr('pdf.items_section', active_lang)} ({total_items} {tr('pdf.items_word', active_lang)} / {quote.total_piezas_unidades} {tr('pdf.parts_word', active_lang)})</b>",
                p_styles["section_heading"]
            ),
            cls._build_items_table(quote, active_lang, currency, p_styles, palette),
            Spacer(1, 8),
            KeepTogether([
                cls._build_totals_table(quote, active_lang, currency, p_styles, palette),
                Spacer(1, 8),
                Paragraph(f"<b>{tr('pdf.bank_heading', active_lang)}</b>", p_styles["section_heading"]),
                Spacer(1, 4),
                *cls._build_banking_and_terms(quote, rates, active_lang, p_styles, palette),
            ]),
        ]
        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        cls._persist_pdf_backup(quote.correlative, pdf_bytes)
        logger.info("PDF comercial (%s/%s) generado: %s (%d bytes)", active_lang, currency, quote.correlative, len(pdf_bytes))
        return pdf_bytes
