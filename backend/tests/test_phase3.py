import hashlib
import json
import secrets
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models import Department, Invoice, InvoiceItem, User
from app.schemas.extraction import Extraction
from app.services import gemini_service


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    monkeypatch.setattr(settings, "MAX_UPLOAD_PAGES", 1)
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Department(id=1, name="IT"), Department(id=2, name="HR")])
        db.flush()
        for uid, role, dept in [(1, "employee", 1), (2, "employee", 1),
                                (3, "manager", 1), (4, "manager", 2), (5, "admin", 2)]:
            db.add(User(id=uid, role=role, name=role, email=f"{uid}@example.com",
                        password_hash="unused", department_id=dept))
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        try:
            with TestClient(app) as client:
                yield client, db
        finally:
            app.dependency_overrides.clear()
    engine.dispose()


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid)}


def image(fmt="PNG"):
    buf = BytesIO()
    Image.new("RGB", (4, 4)).save(buf, fmt)
    return buf.getvalue()


@pytest.mark.filterwarnings("error:Duplicate Operation ID")
def test_router_registration(api):
    client, _ = api
    for path in ("/health", "/api/health"):
        assert client.get(path).json() == {"status": "ok"}

    paths = client.get("/openapi.json").json()["paths"]
    for method, path in (
        ("post", "/api/auth/register"),
        ("post", "/api/auth/login"),
        ("get", "/api/auth/me"),
        ("post", "/api/invoices/upload"),
        ("get", "/api/invoices"),
        ("get", "/api/invoices/{id}"),
    ):
        assert method in paths[path]
    assert not any(path.startswith("/api/api/") for path in paths)


def test_login(api):
    client, db = api
    credentials = dict(email="New@example.com", password=secrets.token_urlsafe())
    profile = dict(**credentials, name="Test", department_id=1)
    register = "/api/auth/register"
    assert client.post(register, json=dict(**profile, role="admin")).status_code == 422
    response = client.post(register, json=profile)
    assert response.status_code == 201
    assert "password_hash" not in response.json()
    assert client.post(register, json=profile).status_code == 409
    token = client.post("/api/auth/login", json=credentials).json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": "Bearer " + token})
    assert me.json()["role"] == "employee"
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert client.get("/api/health").status_code == 200
    origin = settings.FRONTEND_URL.rstrip("/")
    preflight = client.options("/api/invoices/upload", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization",
    })
    assert preflight.headers["access-control-allow-origin"] == origin


def test_extract_and_scope(api):
    client, db = api
    raw = dict.fromkeys(Extraction.model_fields)
    raw.update(currency="inr", total_amount="210.00", items=[
        dict(description="Paper", quantity=None, unit_price=None, tax_rate=None, amount="210")
    ])
    content = image()
    with patch.object(gemini_service.genai, "Client") as factory:
        model = factory.return_value.__enter__.return_value.models
        model.generate_content.return_value = SimpleNamespace(text=json.dumps(raw))
        result = client.post("/api/invoices/upload", headers=auth(1),
                             files={"file": ("a.png", content, "image/png")})
    assert result.status_code == 201, result.text
    data = result.json()
    assert data["raw_extraction"] == raw and data["currency"] == "INR"
    assert data["items"][0]["quantity"] is None
    assert db.query(Invoice).one().file_hash == hashlib.sha256(content).hexdigest()
    assert db.query(InvoiceItem).count() == 1
    for uid in range(1, 6):
        visible = uid in (1, 3, 5)
        assert bool(client.get("/api/invoices", headers=auth(uid)).json()) == visible
        response = client.get(f"/api/invoices/{data['id']}", headers=auth(uid))
        assert response.status_code == (200 if visible else 404)


def test_upload_failures(api):
    client, db = api
    writer = PdfWriter()
    pdf = BytesIO()
    for _ in range(2):
        writer.add_blank_page(width=100, height=100)
    writer.write(pdf)
    def send(name, content, mime, uid=1):
        return client.post("/api/invoices/upload", headers=auth(uid) if uid else {},
                           files={"file": (name, content, mime)}).status_code

    with patch.object(gemini_service, "extract_json", return_value="{}") as ai:
        assert send("a.png", image(), "image/png", None) == 401
        assert send("a.png", image(), "image/png", 3) == 403
        assert send("a.png", b"x" * 1048577, "image/png") == 413
        assert send("a.png", image("JPEG"), "image/png") == 422
        assert send("a.pdf", pdf.getvalue(), "application/pdf") == 413
        ai.assert_not_called()
        assert send("a.jpg", image("JPEG"), "image/jpeg") == 502
        assert db.query(Invoice).count() == 0
        single = PdfWriter()
        single.add_blank_page(width=100, height=100)
        document = BytesIO()
        single.write(document)
        ai.return_value = json.dumps(dict.fromkeys(Extraction.model_fields))
        assert send("a.pdf", document.getvalue(), "application/pdf") == 201
        assert db.query(Invoice).one().total_amount is None
        assert db.query(InvoiceItem).count() == 0
