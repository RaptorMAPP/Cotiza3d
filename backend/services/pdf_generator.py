"""
Generador de Documentos PDF Ejecutivos para clientes en matriz3dlab.
Produce la vista formal de cotización comercial multi-pieza:
Oculta la mecánica interna de costos (desgaste, mermas o márgenes brutos de taller)
y presenta un presupuesto profesional detallando cada pieza individual, servicios globales,
plazos, datos bancarios y paginación limpia mediante ReportLab.
"""

from datetime import timedelta
from pathlib import Path
from typing import Optional, Any, List, Dict
import io
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm

from backend.config import settings
from backend.models.quote import Cotizacion
from backend.logger import logger
from backend.services.pdf_styles import format_clp, get_pdf_palette, get_pdf_styles


class PDFQuoteGenerator:
    """Genera documentos PDF de presentación ejecutiva para cotizaciones multi-pieza en matriz3dlab."""

    @classmethod
    def _resolve_rates(cls, rates: Optional[Any]) -> Any:
        """Carga las tarifas generales desde la base de datos si no fueron provistas explícitamente."""
        if rates is not None:
            return rates
        from backend.database import SessionLocal
        from backend.services.parameter_service import ParameterService
        db_temp = SessionLocal()
        try:
            return ParameterService.get_or_create_general_rates(db_temp)
        except Exception as e:
            logger.warning("No se pudieron cargar tarifas para PDF: %s", e)
            return None
        finally:
            db_temp.close()

    @classmethod
    def _build_header_section(cls, quote: Cotizacion, p_styles: Dict[str, Any], c_brand: Any) -> List[Any]:
        """Construye el encabezado institucional con logo, marca y número de folio."""
        header_table_data = [
            [
                Paragraph("<b>MATRIZ 3D LAB</b><br/><font size=8 color='#64748B'>Taller de Fabricación Aditiva e Ingeniería 3D • Buin, Chile</font>", p_styles["title"]),
                Paragraph(f"COTIZACIÓN FORMAL<br/><b>{quote.correlative}</b><br/><font size=8 color='#64748B'>Estado: {quote.estado.upper()}</font>", p_styles["badge"])
            ]
        ]
        header_table = Table(header_table_data, colWidths=[11.5 * cm, 7.0 * cm])
        header_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        return [
            header_table,
            Spacer(1, 4),
            HRFlowable(width="100%", thickness=1.5, color=c_brand, spaceBefore=2, spaceAfter=8)
        ]

    @classmethod
    def _build_client_section(cls, quote: Cotizacion, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye la tarjeta de datos de cliente y metadatos comerciales de la oferta."""
        created_str = quote.created_at.strftime("%d/%m/%Y")
        validity_date = (quote.created_at + timedelta(days=quote.dias_validez)).strftime("%d/%m/%Y")

        client_info_text = (
            f"<b>Cliente:</b> {quote.cliente_nombre}<br/>"
            f"<b>Instagram / WhatsApp:</b> {quote.cliente_contacto or 'No informado'}<br/>"
            f"<b>Correo Electrónico:</b> {quote.cliente_email or 'No especificado'}<br/>"
            f"<b>Ciudad / Comuna:</b> {quote.cliente_ciudad or 'Buin / RM'}"
        )
        offer_meta_text = (
            f"<b>N° Cotización:</b> <b>{quote.correlative}</b><br/>"
            f"<b>Fecha de Emisión:</b> {created_str}<br/>"
            f"<b>Vigencia Oferta:</b> {quote.dias_validez} días (hasta {validity_date})<br/>"
            f"<b>Plazo Estimado:</b> <b>{quote.plazo_entrega_estimado}</b><br/>"
            f"<b>Método de Entrega:</b> {quote.metodo_entrega}<br/>"
            f"<b>Modalidad Tributaria:</b> {quote.aplica_iva}"
        )
        info_table_data = [
            [
                Paragraph("<b>DATOS DEL CLIENTE</b>", p_styles["section_heading"]),
                Paragraph("<b>DETALLES DE LA OFERTA</b>", p_styles["section_heading"])
            ],
            [
                Paragraph(client_info_text, p_styles["body"]),
                Paragraph(offer_meta_text, p_styles["body"])
            ]
        ]
        info_table = Table(info_table_data, colWidths=[9.25 * cm, 9.25 * cm])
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
    def _build_items_table(cls, quote: Cotizacion, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye la tabla detallada de piezas 3D, componentes de hardware y servicios CAD."""
        body_style = p_styles["body"]
        body_bold = p_styles["body_bold"]
        right_style = p_styles["right"]
        right_bold = p_styles["right_bold"]

        items_table_data = [
            [
                Paragraph("<b>#</b>", body_bold),
                Paragraph("<b>Descripción de la Pieza / Servicio</b>", body_bold),
                Paragraph("<b>Material / Especificación</b>", body_bold),
                Paragraph("<b>Cant.</b>", ParagraphStyle("HdrCant", parent=body_bold, alignment=1)),
                Paragraph("<b>P. Unit. Neto</b>", right_bold),
                Paragraph("<b>Subtotal Neto</b>", right_bold)
            ]
        ]

        for idx, it in enumerate(quote.items, start=1):
            unit_price = int(round(it.subtotal_pieza_neto / it.cantidad)) if it.cantidad > 0 else 0
            spec_text = (
                f"<b>Material:</b> {it.material}<br/>"
                f"<font size=7.5 color='#475569'>Acabado: {it.post_proceso}</font>"
            )
            desc_text = f"<b>{it.nombre_pieza}</b>"
            items_table_data.append([
                Paragraph(str(idx), body_style),
                Paragraph(desc_text, body_style),
                Paragraph(spec_text, body_style),
                Paragraph(f"<b>{it.cantidad}</b>", ParagraphStyle(f"CantRow_{idx}", parent=body_style, alignment=1)),
                Paragraph(format_clp(unit_price), right_style),
                Paragraph(f"<b>{format_clp(it.subtotal_pieza_neto)}</b>", right_bold)
            ])

        current_idx = len(quote.items)
        hw_items = getattr(quote, "hardware_items", []) or []
        for hw in hw_items:
            current_idx += 1
            hw_desc = f"<b>{hw.nombre_insumo}</b><br/><font size=7.5 color='#64748B'>Hardware y componentes de integración</font>"
            hw_spec = "<b>Hardware / Insumo</b><br/><font size=7.5 color='#475569'>Ferretería y Ensamble</font>"
            items_table_data.append([
                Paragraph(str(current_idx), body_style),
                Paragraph(hw_desc, body_style),
                Paragraph(hw_spec, body_style),
                Paragraph(f"<b>{hw.cantidad}</b>", ParagraphStyle(f"CantRow_hw_{getattr(hw, 'id', current_idx)}", parent=body_style, alignment=1)),
                Paragraph(format_clp(hw.precio_unitario_venta_clp), right_style),
                Paragraph(f"<b>{format_clp(hw.subtotal_neto_clp)}</b>", right_bold)
            ])

        if quote.subtotal_cad_neto > 0:
            current_idx += 1
            items_table_data.append([
                Paragraph(str(current_idx), body_style),
                Paragraph("<b>Servicio de Diseño CAD 3D</b><br/><font size=7.5 color='#64748B'>Desarrollo, modelado digital y optimización geométrica</font>", body_style),
                Paragraph("<b>Ingeniería 3D</b><br/><font size=7.5 color='#475569'>Digitalización CAD</font>", body_style),
                Paragraph("<b>1</b>", ParagraphStyle("CantRowCAD", parent=body_style, alignment=1)),
                Paragraph(format_clp(quote.subtotal_cad_neto), right_style),
                Paragraph(f"<b>{format_clp(quote.subtotal_cad_neto)}</b>", right_bold)
            ])

        items_table = Table(
            items_table_data,
            colWidths=[0.9 * cm, 6.6 * cm, 4.5 * cm, 1.5 * cm, 2.5 * cm, 2.5 * cm],
            repeatRows=1
        )
        items_table.setStyle(TableStyle([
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
        return items_table

    @classmethod
    def _build_totals_table(cls, quote: Cotizacion, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> Table:
        """Construye el resumen financiero consolidado con subtotales, recargos, IVA y total."""
        body_style = p_styles["body"]
        right_style = p_styles["right"]
        right_bold = p_styles["right_bold"]
        title_style = p_styles["title"]

        hw_items = getattr(quote, "hardware_items", []) or []
        subtotal_hardware = getattr(quote, "subtotal_hardware_neto", 0.0) or sum(getattr(h, "subtotal_neto_clp", 0) for h in hw_items)
        subtotal_items = quote.subtotal_piezas_neto + quote.subtotal_cad_neto + subtotal_hardware

        totals_data = [
            [
                Paragraph("", body_style),
                Paragraph("<b>Subtotal Ítems y Servicios (Neto):</b>", right_style),
                Paragraph(f"{format_clp(subtotal_items)}", right_bold)
            ]
        ]
        if quote.recargo_urgencia_clp > 0:
            totals_data.append([
                Paragraph("", body_style),
                Paragraph(f"<b>Recargo por Urgencia ({int(quote.recargo_urgencia_percent)}%):</b>", right_style),
                Paragraph(f"{format_clp(quote.recargo_urgencia_clp)}", right_style)
            ])
        if quote.embalaje_clp > 0:
            totals_data.append([
                Paragraph("", body_style),
                Paragraph("<b>Embalaje y Despacho:</b>", right_style),
                Paragraph(f"{format_clp(quote.embalaje_clp)}", right_style)
            ])
        if quote.ajuste_manual != 0:
            totals_data.append([
                Paragraph("", body_style),
                Paragraph("<b>Ajuste Comercial (+/-):</b>", right_style),
                Paragraph(f"{format_clp(quote.ajuste_manual)}", right_style)
            ])
        totals_data.append([
            Paragraph("", body_style),
            Paragraph("<b>Subtotal Neto:</b>", right_bold),
            Paragraph(f"<b>{format_clp(quote.total_neto)}</b>", right_bold)
        ])
        if quote.aplica_iva == "Con IVA":
            totals_data.append([
                Paragraph("", body_style),
                Paragraph(f"<b>IVA ({int(quote.tasa_iva_percent)}%):</b>", right_style),
                Paragraph(f"{format_clp(quote.iva_clp)}", right_style)
            ])
        totals_data.append([
            Paragraph("", body_style),
            Paragraph("<b>TOTAL A PAGAR (CLP):</b>", ParagraphStyle("TotLabel", parent=title_style, fontSize=10.5, textColor=palette["primary"], alignment=2)),
            Paragraph(f"<b>{format_clp(quote.total_final)}</b>", ParagraphStyle("TotVal", parent=title_style, fontSize=12, textColor=palette["brand"], alignment=2))
        ])

        totals_table = Table(totals_data, colWidths=[9.5 * cm, 6.0 * cm, 3.0 * cm])
        totals_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("LINEABOVE", (1, -1), (-1, -1), 1, palette["brand"]),
            ("BACKGROUND", (1, -1), (-1, -1), colors.HexColor("#EFF6FF")),
        ]))
        return totals_table

    @classmethod
    def _build_banking_and_terms(cls, quote: Cotizacion, rates: Any, p_styles: Dict[str, Any], palette: Dict[str, Any]) -> List[Any]:
        """Construye la sección de datos para transferencia bancaria y condiciones comerciales."""
        body_style = p_styles["body"]
        banco = getattr(rates, "banco", None) or "Banco de Chile"
        tipo_cuenta = getattr(rates, "tipo_cuenta", None) or "Cuenta Corriente"
        numero_cuenta = getattr(rates, "numero_cuenta", None) or "123-45678-00"
        titular_cuenta = getattr(rates, "titular_cuenta", None) or "matriz3dlab SpA"
        rut_titular = getattr(rates, "rut_titular", None) or getattr(rates, "rut_empresa", "76.987.654-3")
        correo_pagos = getattr(rates, "correo_pagos", None) or getattr(rates, "correo_contacto", "pagos@matriz3dlab.cl")

        bank_data = [
            [
                Paragraph(f"<b>Banco:</b> {banco}<br/><b>Tipo de Cuenta:</b> {tipo_cuenta}<br/><b>N° de Cuenta:</b> {numero_cuenta}", body_style),
                Paragraph(f"<b>Titular:</b> {titular_cuenta}<br/><b>RUT:</b> {rut_titular}<br/><b>Comprobante a:</b> {correo_pagos}", body_style)
            ]
        ]
        bank_table = Table(bank_data, colWidths=[9.25 * cm, 9.25 * cm])
        bank_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("BOX", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, palette["border"]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))

        footer_text = Paragraph(
            "<font size=7 color='#64748B'>"
            "• Producción inicia con 50% de anticipo y saldo contra entrega conforme. "
            "Tolerancia estándar FDM +/-0.3mm. "
            f"Cotización válida por {quote.dias_validez} días a partir de la emisión."
            "</font>",
            body_style
        )
        return [
            bank_table,
            Spacer(1, 6),
            footer_text
        ]

    @classmethod
    def generate_pdf_bytes(cls, quote: Cotizacion, rates: Optional[Any] = None) -> bytes:
        """Compila y retorna los bytes del PDF de la cotización formal multi-pieza."""
        rates = cls._resolve_rates(rates)
        palette = get_pdf_palette()
        p_styles = get_pdf_styles(palette)

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=1.5 * cm,
            leftMargin=1.5 * cm,
            topMargin=1.5 * cm,
            bottomMargin=1.5 * cm
        )

        elements: List[Any] = []

        # 1. Cabecera Corporativa
        elements.extend(cls._build_header_section(quote, p_styles, palette["brand"]))

        # 2. Datos del Cliente y Oferta
        elements.append(cls._build_client_section(quote, p_styles, palette))
        elements.append(Spacer(1, 10))

        # 3. Detalle de Ítems y Piezas
        hw_items = getattr(quote, "hardware_items", []) or []
        total_items_count = len(quote.items) + len(hw_items) + (1 if quote.subtotal_cad_neto > 0 else 0)
        elements.append(Paragraph(
            f"<b>DETALLE DE ÍTEMS Y SERVICIOS COTIZADOS ({total_items_count} ÍTEMS / {quote.total_piezas_unidades} PIEZAS 3D)</b>",
            p_styles["section_heading"]
        ))
        elements.append(cls._build_items_table(quote, p_styles, palette))
        elements.append(Spacer(1, 8))

        # 4. Totales Financieros y Datos Bancarios
        totals_table = cls._build_totals_table(quote, p_styles, palette)
        banking_elements = cls._build_banking_and_terms(quote, rates, p_styles, palette)

        summary_block = KeepTogether([
            totals_table,
            Spacer(1, 8),
            Paragraph("<b>DATOS PARA TRANSFERENCIA BANCARIA</b>", p_styles["section_heading"]),
            Spacer(1, 4),
            *banking_elements
        ])
        elements.append(summary_block)

        # Compilar documento
        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        # Intentar persistir en disco
        try:
            export_dir = Path(settings.EXPORTS_DIR)
            export_dir.mkdir(parents=True, exist_ok=True)
            pdf_path = export_dir / f"{quote.correlative}.pdf"
            pdf_path.write_bytes(pdf_bytes)
        except Exception as exc:
            logger.warning("No se pudo guardar PDF en disco (%s): %s", settings.EXPORTS_DIR, exc)

        logger.info("PDF comercial generado: %s (%d bytes)", quote.correlative, len(pdf_bytes))
        return pdf_bytes
