"""
Pruebas de integración para los endpoints REST y vistas web de matriz3dlab.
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
    assert data["service"] == "matriz3dlab"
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
    assert "Cotizador de Fabricación 3D" in res_cotizador.text or "matriz3dlab" in res_cotizador.text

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
        assert "Presupuesto Formal" in res_cotizacion.text or "matriz3dlab" in res_cotizacion.text
