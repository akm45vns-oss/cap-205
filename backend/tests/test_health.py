"""
Phase 1 & 2 Foundation Tests:
- Health endpoint and SQLite connectivity
- Static frontend pages and assets
- Swagger / OpenAPI availability
- Configuration defaults
"""

from app.config import get_settings


def test_health_endpoint_returns_expected_structure(client):
    """GET /api/health returns 200 and reports SQLite database connectivity."""
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["api_status"] == "online"
    assert data["status"] == "healthy"
    assert data["database"]["connected"] is True
    assert "SQLite" in data["database"]["detail"]


def test_landing_page_served_successfully(client):
    """GET / serves the HTML5 landing page."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Adaptive Learning System" in response.text


def test_about_page_served_successfully(client):
    """GET /about.html serves the project about page."""
    response = client.get("/about.html")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "About the Adaptive Learning System" in response.text


def test_static_css_and_js_accessible(client):
    """Static CSS, JS, and offline vendor assets are served cleanly."""
    css_resp = client.get("/css/style.css")
    assert css_resp.status_code == 200
    assert "--color-navy-900" in css_resp.text

    js_resp = client.get("/js/api.js")
    assert js_resp.status_code == 200
    assert "fetchSystemHealth" in js_resp.text

    chart_resp = client.get("/assets/vendor/chart.umd.min.js")
    assert chart_resp.status_code == 200

    lucide_resp = client.get("/assets/vendor/lucide.min.js")
    assert lucide_resp.status_code == 200


def test_model_summary_endpoint(client):
    """GET /api/model-summary returns OULAD and BKT evaluation JSON keys."""
    resp = client.get("/api/model-summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "oulad_evaluation" in data
    assert "bkt_evaluation" in data


def test_swagger_docs_accessible(client):
    """Swagger UI and OpenAPI JSON schema are available."""
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200

    schema_resp = client.get("/openapi.json")
    assert schema_resp.status_code == 200
    schema = schema_resp.json()
    assert "/api/health" in schema["paths"]
    assert "/api/auth/login" in schema["paths"]


def test_settings_load_sqlite_default():
    """Settings object defaults to local SQLite adaptive_learning.db."""
    settings = get_settings()
    assert settings.app_name == "Adaptive Learning System"
    assert settings.sqlalchemy_database_url.startswith("sqlite:///")
    assert "adaptive_learning.db" in settings.sqlalchemy_database_url


def test_normalize_database_url_postgres_schemes():
    """Hosted Postgres URLs (postgres://, postgresql://) normalize to psycopg v3."""
    from app.database import normalize_database_url

    assert (
        normalize_database_url("postgres://u:p@host/db?sslmode=require")
        == "postgresql+psycopg://u:p@host/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@host/db")
        == "postgresql+psycopg://u:p@host/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@host/db")
        == "postgresql+psycopg://u:p@host/db"
    )
    assert normalize_database_url("sqlite:///./adaptive_learning.db") == "sqlite:///./adaptive_learning.db"
