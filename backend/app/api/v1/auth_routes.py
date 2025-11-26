from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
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

router = APIRouter()


# ---------------------------
# 🔐 LOGIN
# ---------------------------
@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = (
        db.query(models.User)
        .filter(models.User.username == form_data.username)
        .first()
    )

    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    access_token_expires = timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    # ✅ EMBED USER ID (not username)
    token = create_access_token(
        data={"user_id": user.id},
        expires_delta=access_token_expires,
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ---------------------------
# 👤 CURRENT USER PROFILE
# ---------------------------
@router.get("/me", response_model=UserOut)
def read_me(current_user: models.User = Depends(get_current_user)):
    return current_user


# ---------------------------
# 🚪 LOGOUT
# ---------------------------
@router.post("/logout")
def logout(current_user: models.User = Depends(get_current_user)):
    return {
        "message": f"User '{current_user.username}' successfully logged out on the client."
    }


# ---------------------------
# 🧪 DEBUG: PASSWORD HASH
# ---------------------------
@router.get("/debug-hash")
def generate_debug_hash():
    raw_password = "IO@12345"
    return {
        "password": raw_password,
        "hash": get_password_hash(raw_password)
    }
