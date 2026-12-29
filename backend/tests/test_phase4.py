import hashlib
import json
from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models import Approval, Budget, Department, Invoice, InvoiceItem, User
from app.services import gemini_service
from app.services.verification_service import verify_invoice


def test_decimal_checks():
    inv = Invoice(vendor_name="Vendor", invoice_number="A", invoice_date=date.today(),
                  currency="INR", subtotal=Decimal("10.00"), discount=Decimal("1.00"),
                  tax_amount=Decimal("1.62"), total_amount=Decimal("10.63"))
    line = InvoiceItem(description="Item", quantity=Decimal("2.50"),
                       unit_price=Decimal("4.00"), amount=Decimal("10.00"))
    result = verify_invoice(inv, [line])
    assert not result.issues
    assert result.computed["total_amount"] == Decimal("10.62")
    line.amount = Decimal("10.02")
    inv.total_amount = Decimal("10.64")
    assert {e.check for e in verify_invoice(inv, [line]).issues} == {
        "items.1.amount", "subtotal", "total_amount"
    }
    inv.currency = "USD"
    inv.invoice_date = date.max
    inv.vendor_name = None
    assert {"currency", "invoice_date", "vendor_name", "items"} <= {
        e.check for e in verify_invoice(inv, []).issues
    }


@pytest.fixture
def api():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Department(id=1, name="IT"), Department(id=2, name="HR")])
        db.flush()
        for uid, role, dept in [(1, "employee", 1), (2, "manager", 1),
                                (3, "manager", 2), (4, "admin", 2)]:
            db.add(User(id=uid, role=role, name=role, email=f"{uid}@example.com",
                        password_hash="unused", department_id=dept))
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        try:
            with TestClient(app) as client:
                yield client, db
        finally:
            app.dependency_overrides.pop(get_db)
    engine.dispose()


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid)}


def upload(client, number="INV-12345", total="11.80"):
    buf = BytesIO()
    Image.new("RGB", (3, 3)).save(buf, "PNG")
    raw = dict(vendor_name="Demo Store", vendor_gstin=None, invoice_number=number,
               invoice_date="2025-03-04", currency="INR", subtotal="10.00", discount=None,
               tax_rate="18", tax_amount="1.80", total_amount=total,
               items=[dict(description="Paper", quantity="2", unit_price="5",
                           tax_rate="18", amount="10")])
    with patch.object(gemini_service, "extract_json", return_value=json.dumps(raw)):
        response = client.post("/api/invoices/upload", headers=auth(1),
                               files={"file": ("input.png", buf.getvalue(), "image/png")})
    assert response.status_code == 201, response.text
    return response.json(), hashlib.sha256(buf.getvalue()).hexdigest()


def test_duplicate_and_error_persistence(api):
    client, db = api
    first, digest = upload(client)
    assert db.get(Invoice, first["id"]).file_sha256 == digest
    assert [r["result"] for r in first["verification_results"]] == ["pass"]
    second, _ = upload(client, "inv 12345")
    detail = client.get(f"/api/invoices/{second['id']}", headers=auth(1)).json()
    assert {r["check_name"] for r in detail["verification_results"]} == {
        "arithmetic", "duplicate.file", "duplicate.identity", "duplicate.soft"
    }
    bad, _ = upload(client, "INV12346", "99")
    assert {"duplicate.near", "total_amount"} <= {
        r["check_name"] for r in bad["verification_results"]
    }
    assert client.post(f"/api/invoices/{bad['id']}/submit", headers=auth(1)).status_code == 409


@pytest.mark.parametrize("allocation,expected", [("11.80", 200), ("11.79", 409)])
def test_approval_transaction(api, allocation, expected):
    client, db = api
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/approvals/pending", "/api/approvals/{id}/approve",
            "/api/budgets", "/api/budgets/{department_id}"} <= paths.keys()
    data = dict(department_id=1, month="2025-03", allocated_amount=allocation)
    assert client.post("/api/budgets", headers=auth(4), json=data).status_code == 201
    invoice, _ = upload(client)
    uid = invoice["id"]
    approve = f"/api/approvals/{uid}/approve"
    assert client.post(approve, headers=auth(2)).status_code == 409
    assert client.post(f"/api/invoices/{uid}/submit", headers=auth(1)).status_code == 200
    assert client.get("/api/approvals/pending", headers=auth(3)).json() == []
    assert client.post(approve, headers=auth(3)).status_code == 404
    assert client.post(approve, headers=auth(1)).status_code == 403
    assert client.post(approve, headers=auth(2)).status_code == expected
    assert client.post(approve, headers=auth(2)).status_code == 409
    db.expire_all()
    success = expected == 200
    assert db.get(Invoice, uid).status == ("approved" if success else "pending")
    assert db.scalar(select(Budget)).used_amount == Decimal("11.80" if success else "0")
    assert db.query(Approval).count() == int(success)


def test_late_failure_rolls_back_both_updates(api):
    client, db = api
    data = dict(department_id=1, month="2025-03", allocated_amount="100.00")
    assert client.post("/api/budgets", headers=auth(4), json=data).status_code == 201
    invoice, _ = upload(client)
    uid = invoice["id"]
    assert client.post(f"/api/invoices/{uid}/submit", headers=auth(1)).status_code == 200
    with patch.object(db, "commit", side_effect=RuntimeError("commit failed")):
        with pytest.raises(RuntimeError, match="commit failed"):
            client.post(f"/api/approvals/{uid}/approve", headers=auth(2))
    db.expire_all()
    assert db.get(Invoice, uid).status == "pending"
    assert db.scalar(select(Budget)).used_amount == Decimal("0.00")
    assert db.query(Approval).count() == 0
