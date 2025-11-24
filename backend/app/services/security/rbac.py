# backend/app/services/security/rbac.py

from typing import Sequence

from fastapi import HTTPException, status

from app.db import models


def require_role(user: models.User, allowed_roles: Sequence[str]) -> None:
    """
    Ensure the current user has one of the allowed roles.
    """
    if not user.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User role is not set.",
        )

    if user.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions for this operation.",
        )


def ensure_can_access_ufdr(user: models.User, ufdr: models.UFDRFile) -> None:
    """
    Access rules:
    - Admin: can access all UFDRs
    - Analyst: can access all UFDRs (read-only)
    - IO: can only access UFDRs they uploaded
    - others: forbidden
    """
    if user.role in ("Admin", "Analyst"):
        return

    if user.role == "IO":
        if ufdr.uploaded_by_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Investigating Officer can access only their own UFDR uploads.",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not enough permissions for this operation.",
    )
