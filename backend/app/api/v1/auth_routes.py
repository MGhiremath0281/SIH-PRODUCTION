from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, Body, Form
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db import models
from app.schemas.auth_schemas import Token, UserOut
from app.core.config import settings
from app.services.security.auth_service import (
    verify_password,
    create_access_token,
    get_current_user,
    get_password_hash,
)

# ❗IMPORTANT: NO prefix here
router = APIRouter()


# ---------------------------
# 🔐 LOGIN — UI + Swagger compatible
# ---------------------------
@router.post("/login", response_model=Token)
def login(
    db: Session = Depends(get_db),
    username: Optional[str] = Form(None),
    password: Optional[str] = Form(None),
    body: Optional[dict] = Body(None),
):
    # Prefer form-data
    if not username and body:
        username = body.get("username")
    if not password and body:
        password = body.get("password")

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password required",
        )

    user = db.query(models.User).filter(
        models.User.username == username
    ).first()

    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    token = create_access_token(
        data={"user_id": user.id},
        expires_delta=expires
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ---------------------------
# 👤 CURRENT USER
# ---------------------------
@router.get("/me", response_model=UserOut)
def read_me(current_user: models.User = Depends(get_current_user)):
    return current_user


# ---------------------------
# 🚪 LOGOUT
# ---------------------------
@router.post("/logout")
def logout(current_user: models.User = Depends(get_current_user)):
    return {"message": f"User '{current_user.username}' logged out"}


# ---------------------------
# 🧪 DEBUG PASSWORD HASH
# ---------------------------
@router.get("/debug-hash")
def debug_hash():
    raw_password = "IO@12345"
    return {
        "password": raw_password,
        "hash": get_password_hash(raw_password)
    }
