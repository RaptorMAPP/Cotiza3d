"""
Pruebas de integración para los endpoints REST y vistas web de Cotiza3D.
Verifica:
- Verificación de estado de salud (/health)
- API de Parámetros y Tarifas Generales (GET y PUT)
- API de Cotizaciones Multi-Pieza: /calculate, creación, actualización de estado, PDF y exportación CSV
- Vistas Web de las 4 pestañas: /cotizador, /cotizacion/{id}, /historial, /parametros
"""

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.services.parameter_service import ParameterService

# Motor de base de datos en memoria para pruebas aisladas
TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Inicializa el esquema en memoria y siembra datos iniciales una sola vez para la sesión de pruebas."""
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        ParameterService.get_or_create_general_rates(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient):
    """Verifica el endpoint de monitoreo /health."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] in ("Cotiza3D", "cotiza3d")
    assert "database" in data


def test_parameters_api_get_and_put(client: TestClient):
    """Verifica obtención y actualización de tarifas generales."""
    # GET inicial
    res_get = client.get("/api/parameters")
    assert res_get.status_code == 200
    data = res_get.json()
    assert "tarifa_hora_maquina" in data
    assert data["tarifa_hora_maquina"] == 1000.0
    assert data["tasa_iva"] == 19.0

    # PUT para actualizar tarifas
    update_payload = {
        "tarifa_hora_maquina": 1200.0,
        "tarifa_hora_cad": 7000.0,
        "margen_produccion": 35.0,
        "merma_material": 12.0,
        "costo_fijo_pedido": 500.0,
        "margen_minimo_aceptable": 15.0,
        "tasa_iva": 19.0,
        "dias_validez_cotizacion": 10
    }
    res_put = client.put("/api/parameters", json=update_payload)
    assert res_put.status_code == 200
    updated_data = res_put.json()
    assert updated_data["tarifa_hora_maquina"] == 1200.0
    assert updated_data["tarifa_hora_cad"] == 7000.0
    assert updated_data["margen_produccion"] == 35.0
    assert updated_data["dias_validez_cotizacion"] == 10

    # Restaurar tarifas por defecto
    reset_payload = {
        "tarifa_hora_maquina": 1000.0,
        "tarifa_hora_cad": 6000.0,
        "margen_produccion": 30.0,
        "merma_material": 10.0,
        "costo_fijo_pedido": 0.0,
        "margen_minimo_aceptable": 15.0,
        "tasa_iva": 19.0,
        "dias_validez_cotizacion": 7
    }
    client.put("/api/parameters", json=reset_payload)


def test_catalogs_endpoints(client: TestClient):
    """Verifica que todos los catálogos requeridos estén sembrados y accesibles."""
    # Materiales
    res_mat = client.get("/api/parameters/materials")
    assert res_mat.status_code == 200
    materials = res_mat.json()
    assert len(materials) >= 6
    mat_names = [m["name"] for m in materials]
    assert "PLA+" in mat_names
    assert "PETG" in mat_names

    # Servicios
    res_srv = client.get("/api/parameters/services")
    assert res_srv.status_code == 200
    services = res_srv.json()
    assert len(services) == 3

    # Post-Procesos
    res_post = client.get("/api/parameters/post-processes")
    assert res_post.status_code == 200
    assert len(res_post.json()) == 4

    # Urgencias
    res_urg = client.get("/api/parameters/urgencies")
    assert res_urg.status_code == 200
    assert len(res_urg.json()) == 3

    # Métodos de Entrega
    res_del = client.get("/api/parameters/deliveries")
    assert res_del.status_code == 200
    assert len(res_del.json()) == 2

    # Escala de Descuentos
    res_disc = client.get("/api/parameters/discounts")
    assert res_disc.status_code == 200
    assert len(res_disc.json()) == 5


def test_quote_calculate_endpoint(client: TestClient):
    """Verifica el cálculo del desglose multi-pieza en tiempo real mediante /api/quotes/calculate."""
    payload = {
        "cliente_nombre": "Empresa Test",
        "servicio_tipo": "Solo impresión 3D",
        "horas_diseno_cad": 0.0,
        "urgencia": "Normal",
        "metodo_entrega": "Retiro en taller (Buin)",
        "ajuste_manual": 0.0,
        "aplica_iva": "Sin IVA",
        "items": [
            {
                "nombre_pieza": "Carcasa frontal",
                "material": "PLA+",
                "cantidad": 2,
                "gramos_por_pieza": 100.0,
                "horas_impresion_por_pieza": 3.5,
                "post_proceso": "Ninguno"
            },
            {
                "nombre_pieza": "Botón pulsador",
                "material": "PETG",
                "cantidad": 5,
                "gramos_por_pieza": 10.0,
                "horas_impresion_por_pieza": 0.5,
                "post_proceso": "Lijado básico"
            }
        ]
    }

    response = client.post("/api/quotes/calculate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert len(data["items"]) == 2
    assert "total_piezas_unidades" in data
    assert data["total_piezas_unidades"] == 7  # 2 + 5
    assert "subtotal_piezas_neto" in data
    assert "total_neto" in data
    assert "total_final" in data
    assert data["total_final"] > 0


def test_quote_create_and_lifecycle(client: TestClient):
    """Verifica creación multi-pieza, correlativo automático, cambio de estado y descarga de PDF."""
    create_payload = {
        "cliente_nombre": "Juan Pérez",
        "cliente_contacto": "+56912345678",
        "cliente_email": "juan@example.com",
        "cliente_ciudad": "Buin",
        "servicio_tipo": "Diseño CAD + impresión 3D",
        "horas_diseno_cad": 1.5,
        "urgencia": "Normal",
        "metodo_entrega": "Retiro en taller (Buin)",
        "ajuste_manual": 0.0,
        "aplica_iva": "Sin IVA",
        "estado": "Emitida",
        "notas": "Color negro solicitado para ambas piezas",
        "items": [
            {
                "nombre_pieza": "Engranaje helicoidal prototipo",
                "material": "PLA+",
                "cantidad": 2,
                "gramos_por_pieza": 50.0,
                "horas_impresion_por_pieza": 2.0,
                "post_proceso": "Ninguno"
            },
            {
                "nombre_pieza": "Eje pasante con chavetero",
                "material": "PETG",
                "cantidad": 2,
                "gramos_por_pieza": 30.0,
                "horas_impresion_por_pieza": 1.0,
                "post_proceso": "Lijado básico"
            }
        ]
    }

    # 1. Crear cotización multi-pieza
    res_create = client.post("/api/quotes", json=create_payload)
    assert res_create.status_code == 201
    quote_data = res_create.json()
    quote_id = quote_data["id"]
    correlative = quote_data["correlative"]

    current_year = datetime.now().year
    current_month = f"{datetime.now().month:02d}"
    assert f"COT-{current_year}-{current_month}-" in correlative
    assert quote_data["cliente_nombre"] == "Juan Pérez"
    assert quote_data["estado"] == "Emitida"
    assert len(quote_data["items"]) == 2
    assert quote_data["total_piezas_unidades"] == 4
    assert quote_data["total_final"] > 0

    # 2. Actualizar estado
    res_status = client.patch(f"/api/quotes/{quote_id}/status", json={"estado": "Aprobada"})
    assert res_status.status_code == 200
    assert res_status.json()["estado"] == "Aprobada"

    # 3. Descargar PDF multi-pieza
    res_pdf = client.get(f"/api/quotes/{quote_id}/pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert len(res_pdf.content) > 1000
    assert b"%PDF" in res_pdf.content[:10]

    # 4. Listar en historial con búsqueda
    res_list = client.get("/api/quotes?search=Juan")
    assert res_list.status_code == 200
    items = res_list.json()
    assert len(items) >= 1
    assert any(q["correlative"] == correlative for q in items)

    # 5. Exportar CSV
    res_csv = client.get("/api/quotes/export/csv")
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.headers["content-type"]
    assert f"COT-{current_year}" in res_csv.text


def test_web_views_tabs(client: TestClient):
    """Verifica que las 4 pestañas principales del libro Excel rendericen correctamente."""
    # Pestaña 1: Cotizador
    res_cotizador = client.get("/cotizador")
    assert res_cotizador.status_code == 200
    assert "Formulación de Cotización Técnica" in res_cotizador.text or "Cotiza3D" in res_cotizador.text

    # Pestaña 3: Historial
    res_historial = client.get("/historial")
    assert res_historial.status_code == 200
    assert "Historial y Registro" in res_historial.text

    # Pestaña 4: Parámetros
    res_parametros = client.get("/parametros")
    assert res_parametros.status_code == 200
    assert "Parámetros del Sistema" in res_parametros.text

    # Pestaña 2: Cotización (Consultar última cotización generada)
    res_quotes = client.get("/api/quotes")
    quotes = res_quotes.json()
    if quotes:
        last_id = quotes[0]["id"]
        res_cotizacion = client.get(f"/cotizacion/{last_id}")
        assert res_cotizacion.status_code == 200
        assert "Presupuesto Formal" in res_cotizacion.text or "Cotiza3D" in res_cotizacion.text


def test_expenses_and_profitability_api(client: TestClient):
    """Verifica los endpoints de gastos reales, rentabilidad y métricas de pipeline."""
    # 1. Crear una cotización para asociar gastos
    create_payload = {
        "cliente_nombre": "Empresa Test Gastos",
        "servicio_tipo": "Solo impresión 3D",
        "horas_diseno_cad": 0.0,
        "urgencia": "Normal",
        "metodo_entrega": "Retiro en taller (Buin)",
        "ajuste_manual": 0.0,
        "aplica_iva": "Sin IVA",
        "items": [
            {
                "nombre_pieza": "Pieza Test",
                "material": "PLA+",
                "cantidad": 1,
                "gramos_por_pieza": 20.0,
                "horas_impresion_por_pieza": 1.0,
                "post_proceso": "Ninguno"
            }
        ]
    }
    res_create = client.post("/api/quotes", json=create_payload)
    assert res_create.status_code == 201
    quote_id = res_create.json()["id"]

    # 2. Registrar un gasto real
    expense_payload = {
        "categoria": "Insumos adicionales / Ferretería",
        "descripcion": "Insertos roscados M3",
        "monto": 2500
    }
    res_exp = client.post(f"/api/quotes/{quote_id}/gastos", json=expense_payload)
    assert res_exp.status_code == 201
    expense_data = res_exp.json()
    expense_id = expense_data["id"]
    assert expense_data["monto"] == 2500
    assert expense_data["cotizacion_id"] == quote_id

    # 3. Auditar rentabilidad
    res_rent = client.get(f"/api/quotes/{quote_id}/rentabilidad")
    assert res_rent.status_code == 200
    rent_data = res_rent.json()
    assert rent_data["cotizacion_id"] == quote_id
    assert rent_data["total_gastos_reales"] >= 2500
    assert len(rent_data["gastos"]) >= 1

    # 4. Pipeline metrics
    res_pipe = client.get("/api/quotes/metrics/pipeline")
    assert res_pipe.status_code == 200
    pipe_data = res_pipe.json()
    assert "statuses" in pipe_data
    assert "total_cotizaciones" in pipe_data

    # 5. Eliminar el gasto
    res_del_exp = client.delete(f"/api/quotes/{quote_id}/gastos/{expense_id}")
    assert res_del_exp.status_code == 200
    assert res_del_exp.json()["success"] is True


def test_htmx_partial_calculate(client: TestClient):
    """Verifica el recálculo reactivo vía HTMX con datos de formulario."""
    form_data = {
        "cliente_nombre": "Cliente HTMX",
        "servicio_tipo": "Solo impresión 3D",
        "horas_diseno_cad": "0.0",
        "urgencia": "Normal",
        "metodo_entrega": "Retiro en taller (Buin)",
        "ajuste_manual": "0",
        "aplica_iva": "Sin IVA",
        "items_json": '[{"nombre_pieza":"Carcasa HTMX","material":"PLA+","gramos_por_pieza":40.0,"horas_impresion_por_pieza":2.0,"cantidad":1,"post_proceso":"Ninguno"}]',
        "hardware_json": "[]"
    }
    res_partial = client.post("/partials/calculate", data=form_data)
    assert res_partial.status_code == 200
    assert "summary-card" in res_partial.text or "Total Cotización" in res_partial.text or "BOM_TELEMETRY" in res_partial.text


def test_quote_validation_boundaries(client: TestClient):
    """Verifica que entradas no válidas retornen errores HTTP sanitizados apropiados."""
    # Nombre de cliente vacío en formulario
    res_empty_name = client.post("/cotizaciones/guardar", data={
        "cliente_nombre": "   ",
        "servicio_tipo": "Solo impresión 3D"
    })
    assert res_empty_name.status_code == 400

    # Estado comercial no válido
    res_invalid_status = client.patch("/api/quotes/99999/status", json={"estado": "EstadoInventado"})
    assert res_invalid_status.status_code == 400


def test_post_production_reconciliation(client: TestClient):
    """
    Verifica el flujo completo de conciliación de producción (Estimado vs. Real):
    1. Creación de cotización aprobada/entregada.
    2. Consulta de conciliación inicial.
    3. Registro de consumo real de filamento, horas de máquina, CAD y flete.
    4. Comprobación de rentabilidad real líquida y variación (ahorro/sobrecosto).
    5. Actualización en métricas del pipeline.
    """
    # 1. Crear cotización base
    quote_payload = {
        "cliente_nombre": "Empresa Manufactura SpA",
        "servicio_tipo": "Solo impresión 3D",
        "horas_diseno_cad": 2.0,
        "urgencia": "Normal",
        "metodo_entrega": "Retiro en taller (Buin)",
        "aplica_iva": "Sin IVA",
        "items": [
            {
                "nombre_pieza": "Engranaje Helicoidal",
                "material": "PETG",
                "gramos_por_pieza": 150.0,
                "horas_impresion_por_pieza": 6.0,
                "cantidad": 2,
                "post_proceso": "Ninguno"
            }
        ]
    }
    res_create = client.post("/api/quotes", json=quote_payload)
    assert res_create.status_code == 201
    quote_data = res_create.json()
    quote_id = quote_data["id"]
    item_id = quote_data["items"][0]["id"]

    # Marcar como Aprobada
    res_status = client.patch(f"/api/quotes/{quote_id}/status", json={"estado": "Aprobada"})
    assert res_status.status_code == 200

    # 2. Consultar conciliación inicial
    res_rec = client.get(f"/api/quotes/{quote_id}/reconciliation")
    assert res_rec.status_code == 200
    rec_init = res_rec.json()
    assert rec_init["cotizacion_id"] == quote_id
    assert rec_init["total_cobrado_neto"] > 0
    assert len(rec_init["items"]) == 1

    # 3. Guardar métricas reales vía API REST (Consumo con ahorro de filamento y horas)
    actuals_payload = {
        "horas_diseno_cad_reales": 1.5,
        "costo_envio_embalaje_real_clp": 0,
        "items": [
            {
                "item_id": item_id,
                "gramos_reales_totales": 280.0,  # Estimado era 300g
                "horas_impresion_reales_totales": 11.0  # Estimado era 12h
            }
        ]
    }
    res_act = client.put(f"/api/quotes/{quote_id}/actuals", json=actuals_payload)
    assert res_act.status_code == 200
    rec_actual = res_act.json()
    assert rec_actual["esta_conciliada"] is True
    assert rec_actual["items"][0]["gramos_reales"] == 280.0
    assert rec_actual["items"][0]["horas_reales"] == 11.0
    assert rec_actual["ganancia_real_liquida"] > 0

    # 4. Probar endpoint de formulario Web (POST /historial/{quote_id}/consumo-real)
    form_actuals = {
        "horas_diseno_cad_reales": "1.0",
        "costo_envio_embalaje_real_clp": "0",
        f"item_{item_id}_gramos_reales": "270.0",
        f"item_{item_id}_horas_reales": "10.5"
    }
    res_web_act = client.post(
        f"/historial/{quote_id}/consumo-real",
        data=form_actuals,
        follow_redirects=False
    )
    assert res_web_act.status_code in [302, 303]
    assert "cierre_guardado=1" in res_web_act.headers["location"]

    # Cambiar a Entregada y verificar pipeline
    client.patch(f"/api/quotes/{quote_id}/status", json={"estado": "Entregada"})
    res_pipe = client.get("/api/quotes/metrics/pipeline")
    assert res_pipe.status_code == 200
    pipe_data = res_pipe.json()
    assert "ganancia_real_entregadas" in pipe_data
    assert "entregadas_conciliadas" in pipe_data
    assert pipe_data["entregadas_conciliadas"] >= 1


