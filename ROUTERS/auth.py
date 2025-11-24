"""
ROUTERS/auth.py
Authentication router for password reset functionality
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from DATABASE.db import get_db
from DATABASE.models import SuperAdmin, Manager, WorkHead, hash_password
from DATABASE.schemas import PasswordResetConfirm

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ========== PASSWORD RESET ENDPOINTS ==========

@router.post("/reset-password/superadmin")
def reset_password_superadmin(reset: PasswordResetConfirm, db: Session = Depends(get_db)):
    """
    Reset SuperAdmin password using employee ID
    """
    superadmin = db.query(SuperAdmin).filter(
        SuperAdmin.employee_id == reset.employee_id
    ).first()

    if not superadmin:
        raise HTTPException(status_code=404, detail="Employee ID not found")

    # Validate new password
    if len(reset.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long")

    # Update password with hashing
    superadmin.password = hash_password(reset.new_password)
    db.commit()

    return {
        "message": "Password reset successfully",
        "employee_id": superadmin.employee_id,
        "name": superadmin.name,
        "user_type": "superadmin"
    }


@router.post("/reset-password/manager")
def reset_password_manager(reset: PasswordResetConfirm, db: Session = Depends(get_db)):
    """
    Reset Manager password using employee ID
    """
    manager = db.query(Manager).filter(
        Manager.employee_id == reset.employee_id
    ).first()

    if not manager:
        raise HTTPException(status_code=404, detail="Employee ID not found")

    # Validate new password
    if len(reset.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long")

    # Update password with hashing
    manager.password = hash_password(reset.new_password)
    db.commit()

    return {
        "message": "Password reset successfully",
        "employee_id": manager.employee_id,
        "name": manager.name,
        "user_type": "manager"
    }


@router.post("/reset-password/workhead")
def reset_password_workhead(reset: PasswordResetConfirm, db: Session = Depends(get_db)):
    """
    Reset WorkHead password using employee ID
    """
    workhead = db.query(WorkHead).filter(
        WorkHead.employee_id == reset.employee_id
    ).first()

    if not workhead:
        raise HTTPException(status_code=404, detail="Employee ID not found")

    # Validate new password
    if len(reset.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long")

    # Update password with hashing
    workhead.password = hash_password(reset.new_password)
    db.commit()

    return {
        "message": "Password reset successfully",
        "employee_id": workhead.employee_id,
        "name": workhead.name,
        "user_type": "workhead"
    }

