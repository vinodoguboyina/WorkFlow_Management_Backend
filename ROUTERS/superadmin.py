from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from DATABASE.db import get_db
from DATABASE.models import SuperAdmin, Manager, WorkHead, Stage, hash_password, verify_password
from DATABASE.schemas import (
    SuperAdminCreate, SuperAdminLogin, SuperAdminResponse,
    ManagerCreate, ManagerResponse,
    WorkHeadCreate, WorkHeadResponse,
    StageCreate, StageResponse
)

router = APIRouter(prefix="/superadmin", tags=["SuperAdmin"])


# ========== SUPERADMIN AUTH ==========

@router.post("/register", response_model=SuperAdminResponse)
def register_superadmin(superadmin: SuperAdminCreate, db: Session = Depends(get_db)):
    existing = db.query(SuperAdmin).filter(SuperAdmin.employee_id == superadmin.employee_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee ID already registered")

    new_superadmin = SuperAdmin(
        name=superadmin.name,
        company_name=superadmin.company_name,  # NEW FIELD
        employee_id=superadmin.employee_id,
        password=hash_password(superadmin.password)  # HASH PASSWORD
    )
    db.add(new_superadmin)
    db.commit()
    db.refresh(new_superadmin)
    return new_superadmin


@router.post("/login")
def login_superadmin(login: SuperAdminLogin, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(
        SuperAdmin.employee_id == login.employee_id
    ).first()

    if not superadmin or not verify_password(login.password, superadmin.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return {
        "message": "Login successful",
        "superadmin_id": superadmin.id,
        "name": superadmin.name,
        "company_name": superadmin.company_name,  # NEW FIELD
        "employee_id": superadmin.employee_id
    }


# ========== MANAGER MANAGEMENT ==========

@router.post("/{superadmin_id}/managers", response_model=ManagerResponse)
def create_manager(superadmin_id: int, manager: ManagerCreate, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    existing = db.query(Manager).filter(Manager.employee_id == manager.employee_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee ID already registered")

    new_manager = Manager(
        superadmin_id=superadmin.id,
        name=manager.name,
        employee_id=manager.employee_id,
        password=hash_password(manager.password)  # HASH PASSWORD
    )
    db.add(new_manager)
    db.commit()
    db.refresh(new_manager)
    return new_manager


@router.get("/{superadmin_id}/managers")
def get_managers(superadmin_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    managers = db.query(Manager).filter(Manager.superadmin_id == superadmin.id).all()
    return managers


@router.delete("/{superadmin_id}/managers/{manager_id}")
def delete_manager(superadmin_id: int, manager_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    manager = db.query(Manager).filter(
        Manager.id == manager_id,
        Manager.superadmin_id == superadmin.id
    ).first()

    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    manager_name = manager.name
    manager_emp_id = manager.employee_id

    db.delete(manager)
    db.commit()

    return {
        "message": "Manager deleted successfully",
        "deleted_manager": {
            "id": manager_id,
            "name": manager_name,
            "employee_id": manager_emp_id
        }
    }


# ========== WORKHEAD MANAGEMENT ==========

@router.post("/{superadmin_id}/workheads", response_model=WorkHeadResponse)
def create_workhead(superadmin_id: int, workhead: WorkHeadCreate, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    existing = db.query(WorkHead).filter(WorkHead.employee_id == workhead.employee_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee ID already registered")

    new_workhead = WorkHead(
        superadmin_id=superadmin.id,
        name=workhead.name,
        employee_id=workhead.employee_id,
        password=hash_password(workhead.password)  # HASH PASSWORD
    )
    db.add(new_workhead)
    db.commit()
    db.refresh(new_workhead)
    return new_workhead


@router.get("/{superadmin_id}/workheads")
def get_workheads(superadmin_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    workheads = db.query(WorkHead).filter(WorkHead.superadmin_id == superadmin.id).all()

    result = []
    for wh in workheads:
        stage = db.query(Stage).filter(Stage.workhead_id == wh.id).first()
        result.append({
            "id": wh.id,
            "superadmin_id": wh.superadmin_id,
            "name": wh.name,
            "employee_id": wh.employee_id,
            "created_at": wh.created_at,
            "stage_assigned": stage.stage_name if stage else None,
            "stage_id": stage.id if stage else None
        })

    return result


@router.delete("/{superadmin_id}/workheads/{workhead_id}")
def delete_workhead(superadmin_id: int, workhead_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    workhead = db.query(WorkHead).filter(
        WorkHead.id == workhead_id,
        WorkHead.superadmin_id == superadmin.id
    ).first()

    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if stage:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete WorkHead. They are assigned to stage '{stage.stage_name}'. Please delete the stage first."
        )

    workhead_name = workhead.name
    workhead_emp_id = workhead.employee_id

    db.delete(workhead)
    db.commit()

    return {
        "message": "WorkHead deleted successfully",
        "deleted_workhead": {
            "id": workhead_id,
            "name": workhead_name,
            "employee_id": workhead_emp_id
        }
    }


# ========== STAGE MANAGEMENT ==========

@router.post("/{superadmin_id}/stages", response_model=StageResponse)
def create_stage(superadmin_id: int, stage: StageCreate, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    workhead = db.query(WorkHead).filter(
        WorkHead.id == stage.workhead_id,
        WorkHead.superadmin_id == superadmin.id
    ).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found or doesn't belong to this SuperAdmin")

    existing_stage = db.query(Stage).filter(Stage.workhead_id == stage.workhead_id).first()
    if existing_stage:
        raise HTTPException(
            status_code=400,
            detail=f"WorkHead '{workhead.name}' is already assigned to stage '{existing_stage.stage_name}'. One WorkHead can only manage one stage."
        )

    new_stage = Stage(
        superadmin_id=superadmin.id,
        workhead_id=stage.workhead_id,
        stage_name=stage.stage_name
    )
    db.add(new_stage)
    db.commit()
    db.refresh(new_stage)
    return new_stage


@router.get("/{superadmin_id}/stages")
def get_stages(superadmin_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    stages = db.query(Stage).filter(Stage.superadmin_id == superadmin.id).order_by(Stage.id).all()

    result = []
    for stage in stages:
        workhead = db.query(WorkHead).filter(WorkHead.id == stage.workhead_id).first()
        result.append({
            "id": stage.id,
            "superadmin_id": stage.superadmin_id,
            "workhead_id": stage.workhead_id,
            "stage_name": stage.stage_name,
            "created_at": stage.created_at,
            "workhead_name": workhead.name if workhead else "Unknown",
            "workhead_employee_id": workhead.employee_id if workhead else "Unknown"
        })

    return result


@router.delete("/{superadmin_id}/stages/{stage_id}")
def delete_stage(superadmin_id: int, stage_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    stage = db.query(Stage).filter(
        Stage.id == stage_id,
        Stage.superadmin_id == superadmin.id
    ).first()

    if not stage:
        raise HTTPException(status_code=404, detail="Stage not found")

    from DATABASE.models import OrderStage
    order_stages_count = db.query(OrderStage).filter(OrderStage.stage_id == stage_id).count()
    if order_stages_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete stage '{stage.stage_name}'. {order_stages_count} order(s) are using this stage. Delete the orders first."
        )

    stage_name = stage.stage_name

    db.delete(stage)
    db.commit()

    return {
        "message": "Stage deleted successfully",
        "deleted_stage": {
            "id": stage_id,
            "stage_name": stage_name
        }
    }


# ========== ACCOUNT MANAGEMENT ==========

@router.delete("/{superadmin_id}/account")
def delete_superadmin_account(superadmin_id: int, password: str, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    if not verify_password(password, superadmin.password):  # USE verify_password
        raise HTTPException(status_code=401, detail="Invalid password")

    superadmin_name = superadmin.name
    superadmin_emp_id = superadmin.employee_id

    from DATABASE.models import Order
    managers_count = db.query(Manager).filter(Manager.superadmin_id == superadmin.id).count()
    workheads_count = db.query(WorkHead).filter(WorkHead.superadmin_id == superadmin.id).count()
    stages_count = db.query(Stage).filter(Stage.superadmin_id == superadmin.id).count()
    orders_count = db.query(Order).filter(Order.superadmin_id == superadmin.id).count()

    db.delete(superadmin)
    db.commit()

    return {
        "message": "SuperAdmin account deleted successfully",
        "deleted_superadmin": {
            "name": superadmin_name,
            "employee_id": superadmin_emp_id
        },
        "cascade_deleted": {
            "managers": managers_count,
            "workheads": workheads_count,
            "stages": stages_count,
            "orders": orders_count
        }
    }