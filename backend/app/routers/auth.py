from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token, get_current_user, hash_password, unauthorized, verify_password,
)
from app.models import Department, User
from app.schemas.auth import Login, Register, Token, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: Register, db: Session = Depends(get_db)):
    if db.get(Department, data.department_id) is None:
        raise HTTPException(422, "Unknown department")
    user = User(
        name=data.name.strip(), email=data.email.lower(), role="employee",
        password_hash=hash_password(data.password.get_secret_value()),
        department_id=data.department_id,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered") from None
    return user


@router.post("/login")
def login(data: Login, db: Session = Depends(get_db)) -> Token:
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not verify_password(data.password.get_secret_value(), user.password_hash):
        raise unauthorized()
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
