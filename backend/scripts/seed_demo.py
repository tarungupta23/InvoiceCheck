"""Run python -m scripts.seed_demo from backend after alembic upgrade head."""

import hashlib
import json
import os
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import Budget, Department, Invoice, InvoiceItem, User

# Stable paths identify submissions, even when two have identical content.
# Case, invoice number, item, subtotal, stated total (INR, 18% tax).
CASES = (
    ("valid", "IT-001", "Monitor", "20000.00", "23600.00"),
    ("incorrect-total", "IT-002", "Keyboard", "2000.00", "2500.00"),
    ("duplicate", "IT-001", "Monitor", "20000.00", "23600.00"),
    ("network", "IT-003", "Router", "5000.00", "5900.00"),
    ("storage", "IT-004", "SSD", "8000.00", "9440.00"),
)


def demo_user(db: Session, role: str, department_id: int) -> User:
    email = f"{role}@invoicecheck.example"
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        if user.department_id != department_id or user.role != role:
            raise ValueError(f"Existing account conflicts with demo role: {email}")
        return user

    # Each missing password defaults to an independent random secret, never logged.
    # Set DEMO_EMPLOYEE_PASSWORD and DEMO_MANAGER_PASSWORD before the first run
    # for interactive login. Reruns never reset an existing password.
    password = os.getenv(f"DEMO_{role.upper()}_PASSWORD") or secrets.token_urlsafe(32)
    user = User(
        name=f"Demo {role.title()}",
        email=email,
        role=role,
        department_id=department_id,
        password_hash=BcryptHasher().hash(password),
    )
    db.add(user)
    db.flush()
    return user


def seed_demo(db: Session) -> None:
    department = db.scalar(select(Department).where(Department.name == "IT"))
    if department is None:
        department = Department(name="IT")
        db.add(department)
        db.flush()

    month = date.today().strftime("%Y-%m")
    budget = db.scalar(select(Budget).filter_by(department_id=department.id, month=month))
    if budget is None:
        db.add(Budget(
            department_id=department.id, month=month,
            allocated_amount=Decimal("100000.00"), used_amount=Decimal("0.00"),
        ))

    employee = demo_user(db, "employee", department.id)
    demo_user(db, "manager", department.id)
    now = datetime.now(timezone.utc)
    for case, number, description, price, stated_total in CASES:
        path = f"demo/{case}.json"
        if db.scalar(select(Invoice.id).filter_by(user_id=employee.id, file_path=path)):
            continue

        # These are database-only fixtures. Hash the synthetic source, not the path.
        source = dict(vendor_name="Demo IT Supplies", invoice_number=number,
                      description=description, subtotal=price, total_amount=stated_total,
                      currency="INR", invoice_date=f"{month}-01")
        content = json.dumps(source, sort_keys=True).encode()
        subtotal = Decimal(price)
        tax = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"))
        invoice = Invoice(
            user_id=employee.id,
            vendor_name=source["vendor_name"],
            invoice_number=number,
            invoice_date=date.fromisoformat(source["invoice_date"]),
            currency="INR",
            subtotal=subtotal,
            discount=Decimal("0.00"),
            tax_rate=Decimal("18"),
            tax_amount=tax,
            total_amount=Decimal(stated_total),
            file_path=path,
            file_hash=hashlib.sha256(content).hexdigest(),
            status="extracted",
            created_at=now,
            updated_at=now,
            raw_extraction=source,
        )
        db.add(invoice)
        db.flush()
        db.add(InvoiceItem(
            invoice_id=invoice.id, description=description, quantity=Decimal("1"),
            unit_price=subtotal, tax_rate=invoice.tax_rate, amount=subtotal,
        ))


if __name__ == "__main__":
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    with SessionLocal.begin() as session:
        seed_demo(session)
    print("IT demo data ready.")
