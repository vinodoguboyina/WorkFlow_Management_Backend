from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from DATABASE.db import get_db
from DATABASE.models import Manager, Order, OrderStage, Stage, WorkHead, verify_password
from DATABASE.schemas import ManagerLogin

router = APIRouter(prefix="/manager", tags=["Manager"])


# Manager Login
@router.post("/login")
def login_manager(login: ManagerLogin, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(
        Manager.employee_id == login.employee_id
    ).first()

    if not manager or not verify_password(login.password, manager.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return {
        "message": "Login successful",
        "manager_id": manager.id,
        "name": manager.name,
        "employee_id": manager.employee_id,
        "superadmin_id": manager.superadmin_id
    }


# Get Manager Dashboard with All Orders
@router.get("/{manager_id}/dashboard")
def get_manager_dashboard(manager_id: int, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.id == manager_id).first()
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    # Get all orders for this superadmin
    orders = db.query(Order).filter(
        Order.superadmin_id == manager.superadmin_id
    ).order_by(Order.created_at.desc()).all()

    # Get all stages for this superadmin
    stages = db.query(Stage).filter(
        Stage.superadmin_id == manager.superadmin_id
    ).order_by(Stage.id).all()

    orders_data = []
    completed_count = 0
    pending_count = 0
    in_progress_count = 0

    for order in orders:
        # Get all order stages for this order
        order_stages = db.query(OrderStage, Stage, WorkHead).join(
            Stage, OrderStage.stage_id == Stage.id
        ).join(
            WorkHead, Stage.workhead_id == WorkHead.id
        ).filter(
            OrderStage.order_id == order.id
        ).order_by(Stage.id).all()

        stages_info = []
        for order_stage, stage, workhead in order_stages:
            stages_info.append({
                "stage_id": stage.id,
                "stage_name": stage.stage_name,
                "workhead_name": workhead.name,
                "status": order_stage.status,
                "remarks": order_stage.remarks,
                "updated_at": order_stage.updated_at
            })

        # Check if all stages completed
        is_completed = all(os.status == "Completed" for os, _, _ in order_stages)

        # Get current stage (first non-completed stage)
        current_stage_name = None
        has_in_progress = False

        for order_stage, stage, _ in order_stages:
            if order_stage.status == "In Progress":
                has_in_progress = True
            if order_stage.status != "Completed" and current_stage_name is None:
                current_stage_name = stage.stage_name

        if is_completed:
            current_stage_name = "Completed"
            completed_count += 1
        elif has_in_progress:
            in_progress_count += 1
        else:
            pending_count += 1

        # Get the last stage completion date
        completion_date = None
        if is_completed:
            last_completed = max(
                (order_stage.updated_at for order_stage, _, _ in order_stages if order_stage.status == "Completed"),
                default=None
            )
            completion_date = last_completed

        orders_data.append({
            "order_id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "current_stage": current_stage_name if current_stage_name else "Unknown",
            "is_completed": is_completed,
            "created_at": order.created_at,
            "updated_at": completion_date if completion_date else order.updated_at,
            "stages": stages_info
        })

    return {
        "manager": {
            "id": manager.id,
            "name": manager.name,
            "employee_id": manager.employee_id
        },
        "statistics": {
            "total_orders": len(orders),
            "completed_orders": completed_count,
            "in_progress_orders": in_progress_count,
            "pending_orders": pending_count
        },
        "orders": orders_data
    }


# Get Specific Order Details
@router.get("/{manager_id}/orders/{order_id}")
def get_order_details(manager_id: int, order_id: int, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.id == manager_id).first()
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.superadmin_id == manager.superadmin_id
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Get all order stages with stage and workhead details
    order_stages = db.query(OrderStage, Stage, WorkHead).join(
        Stage, OrderStage.stage_id == Stage.id
    ).join(
        WorkHead, Stage.workhead_id == WorkHead.id
    ).filter(
        OrderStage.order_id == order_id
    ).order_by(Stage.id).all()

    stages_info = []
    is_completed = True
    current_stage_name = None

    for order_stage, stage, workhead in order_stages:
        if order_stage.status != "Completed":
            is_completed = False
            if current_stage_name is None:
                current_stage_name = stage.stage_name

        stages_info.append({
            "stage_id": stage.id,
            "stage_name": stage.stage_name,
            "workhead_name": workhead.name,
            "workhead_employee_id": workhead.employee_id,
            "status": order_stage.status,
            "remarks": order_stage.remarks,
            "updated_at": order_stage.updated_at
        })

    if current_stage_name is None:
        current_stage_name = "Completed"

    return {
        "order": {
            "id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "current_stage": current_stage_name,
            "is_completed": is_completed,
            "created_at": order.created_at,
            "updated_at": order.updated_at
        },
        "stages": stages_info
    }


# Get Orders by Status
@router.get("/{manager_id}/orders/status/{status}")
def get_orders_by_status(manager_id: int, status: str, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.id == manager_id).first()
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    valid_statuses = ["completed", "pending", "in progress"]
    if status.lower() not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Use one of: {', '.join(valid_statuses)}"
        )

    orders = db.query(Order).filter(
        Order.superadmin_id == manager.superadmin_id
    ).all()

    orders_data = []
    for order in orders:
        order_stages = db.query(OrderStage, Stage).join(Stage).filter(
            OrderStage.order_id == order.id
        ).order_by(Stage.id).all()

        # Check if completed
        is_completed = all(os.status == "Completed" for os, _ in order_stages)

        # Check if any stage is in progress
        has_in_progress = any(os.status == "In Progress" for os, _ in order_stages)

        # Filter based on status
        if status.lower() == "completed" and not is_completed:
            continue
        if status.lower() == "pending" and (is_completed or has_in_progress):
            continue
        if status.lower() == "in progress" and not has_in_progress:
            continue

        # Get current stage
        current_stage = None
        for os, stage in order_stages:
            if os.status != "Completed":
                current_stage = stage.stage_name
                break

        orders_data.append({
            "order_id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "current_stage": current_stage if current_stage else "Completed",
            "is_completed": is_completed,
            "created_at": order.created_at,
            "updated_at": order.updated_at
        })

    return {
        "status_filter": status.title(),
        "count": len(orders_data),
        "orders": orders_data
    }


# Get All Stages with Progress
@router.get("/{manager_id}/stages")
def get_stages_overview(manager_id: int, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.id == manager_id).first()
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    stages = db.query(Stage).filter(
        Stage.superadmin_id == manager.superadmin_id
    ).order_by(Stage.id).all()

    stages_data = []
    for stage in stages:
        workhead = db.query(WorkHead).filter(WorkHead.id == stage.workhead_id).first()

        # Count order stages for this stage
        order_stages = db.query(OrderStage).filter(OrderStage.stage_id == stage.id).all()

        pending = sum(1 for os in order_stages if os.status == "Pending")
        in_progress = sum(1 for os in order_stages if os.status == "In Progress")
        completed = sum(1 for os in order_stages if os.status == "Completed")

        stages_data.append({
            "stage_id": stage.id,
            "stage_name": stage.stage_name,
            "workhead_name": workhead.name if workhead else "Unknown",
            "workhead_employee_id": workhead.employee_id if workhead else "Unknown",
            "statistics": {
                "total_orders": len(order_stages),
                "pending": pending,
                "in_progress": in_progress,
                "completed": completed
            }
        })

    return {
        "manager": {
            "id": manager.id,
            "name": manager.name
        },
        "stages": stages_data
    }


# Get Recent Activity
@router.get("/{manager_id}/activity")
def get_recent_activity(manager_id: int, limit: int = 20, db: Session = Depends(get_db)):
    manager = db.query(Manager).filter(Manager.id == manager_id).first()
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")

    # Get recent order stage updates
    recent_updates = db.query(OrderStage, Order, Stage, WorkHead).join(
        Order, OrderStage.order_id == Order.id
    ).join(
        Stage, OrderStage.stage_id == Stage.id
    ).join(
        WorkHead, Stage.workhead_id == WorkHead.id
    ).filter(
        Order.superadmin_id == manager.superadmin_id
    ).order_by(
        OrderStage.updated_at.desc()
    ).limit(limit).all()

    activity_data = []
    for order_stage, order, stage, workhead in recent_updates:
        activity_data.append({
            "order_id": order.id,
            "po_number": order.po_number,
            "product_name": order.product_name,
            "stage_name": stage.stage_name,
            "workhead_name": workhead.name,
            "status": order_stage.status,
            "remarks": order_stage.remarks,
            "updated_at": order_stage.updated_at
        })

    return {
        "manager": {
            "id": manager.id,
            "name": manager.name
        },
        "recent_activity": activity_data
    }