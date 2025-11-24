from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from DATABASE.db import get_db
from DATABASE.models import WorkHead, Order, OrderStage, Stage, verify_password
from DATABASE.schemas import WorkHeadLogin, OrderStageUpdate

router = APIRouter(prefix="/workhead", tags=["WorkHead"])


# WorkHead Login
@router.post("/login")
def login_workhead(login: WorkHeadLogin, db: Session = Depends(get_db)):
    workhead = db.query(WorkHead).filter(
        WorkHead.employee_id == login.employee_id
    ).first()

    if not workhead or not verify_password(login.password, workhead.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Get the stage assigned to this workhead
    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()

    if not stage:
        raise HTTPException(status_code=400, detail="No stage assigned to this WorkHead. Please contact SuperAdmin.")

    return {
        "message": "Login successful",
        "workhead_id": workhead.id,
        "name": workhead.name,
        "employee_id": workhead.employee_id,
        "superadmin_id": workhead.superadmin_id,
        "stage_id": stage.id,
        "stage_name": stage.stage_name
    }


# Get All Orders for WorkHead's Stage
@router.get("/{workhead_id}/orders")
def get_workhead_orders(workhead_id: int, db: Session = Depends(get_db)):
    workhead = db.query(WorkHead).filter(WorkHead.id == workhead_id).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    # Get the stage assigned to this workhead
    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="No stage assigned to this WorkHead")

    # Get all orders that belong to this superadmin
    orders = db.query(Order).filter(Order.superadmin_id == workhead.superadmin_id).all()

    orders_data = []
    for order in orders:
        # Get the order stage for this specific stage
        order_stage = db.query(OrderStage).filter(
            OrderStage.order_id == order.id,
            OrderStage.stage_id == stage.id
        ).first()

        if order_stage:
            # Check if this is the current active stage
            all_order_stages = db.query(OrderStage).filter(
                OrderStage.order_id == order.id
            ).order_by(OrderStage.stage_id).all()

            is_current_stage = False
            for os in all_order_stages:
                if os.status != "Completed":
                    is_current_stage = (os.stage_id == stage.id)
                    break

            orders_data.append({
                "order_id": order.id,
                "po_number": order.po_number,
                "customer_details": order.customer_details,
                "product_name": order.product_name,
                "quantity": order.quantity,
                "status": order_stage.status,
                "remarks": order_stage.remarks,
                "is_current_stage": is_current_stage,
                "created_at": order.created_at,
                "updated_at": order_stage.updated_at
            })

    return {
        "workhead": {
            "id": workhead.id,
            "name": workhead.name,
            "stage_id": stage.id,
            "stage_name": stage.stage_name
        },
        "total_orders": len(orders_data),
        "orders": orders_data
    }


# Get Specific Order Details for WorkHead
@router.get("/{workhead_id}/orders/{order_id}")
def get_order_detail(workhead_id: int, order_id: int, db: Session = Depends(get_db)):
    workhead = db.query(WorkHead).filter(WorkHead.id == workhead_id).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="No stage assigned to this WorkHead")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.superadmin_id == workhead.superadmin_id
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order_stage = db.query(OrderStage).filter(
        OrderStage.order_id == order_id,
        OrderStage.stage_id == stage.id
    ).first()

    if not order_stage:
        raise HTTPException(status_code=404, detail="Order stage not found for this WorkHead")

    # Get all stages for this order to show workflow
    all_stages = db.query(OrderStage, Stage).join(Stage).filter(
        OrderStage.order_id == order_id
    ).order_by(Stage.id).all()

    stages_info = []
    for os, s in all_stages:
        stages_info.append({
            "stage_id": s.id,
            "stage_name": s.stage_name,
            "status": os.status,
            "is_current_workhead": (s.id == stage.id)
        })

    return {
        "order": {
            "id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "created_at": order.created_at
        },
        "current_stage": {
            "stage_id": stage.id,
            "stage_name": stage.stage_name,
            "status": order_stage.status,
            "remarks": order_stage.remarks,
            "updated_at": order_stage.updated_at
        },
        "all_stages": stages_info
    }


# Update Order Stage Status (Main functionality for WorkHead)
@router.put("/{workhead_id}/orders/{order_id}/update")
def update_order_stage(
        workhead_id: int,
        order_id: int,
        update: OrderStageUpdate,
        db: Session = Depends(get_db)
):
    workhead = db.query(WorkHead).filter(WorkHead.id == workhead_id).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="No stage assigned to this WorkHead")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.superadmin_id == workhead.superadmin_id
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order_stage = db.query(OrderStage).filter(
        OrderStage.order_id == order_id,
        OrderStage.stage_id == stage.id
    ).first()
    if not order_stage:
        raise HTTPException(status_code=404, detail="Order stage not found")

    # Validate status
    valid_statuses = ["Pending", "In Progress", "Completed"]
    if update.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        )

    # Enforce sequential stage progression: only allow updating the first incomplete stage
    order_stages_ordered = db.query(OrderStage, Stage).join(Stage, OrderStage.stage_id == Stage.id) \
        .filter(OrderStage.order_id == order_id).order_by(Stage.id).all()

    first_incomplete_stage_id = None
    for os, stg in order_stages_ordered:
        if os.status != "Completed":
            first_incomplete_stage_id = stg.id
            break

    if first_incomplete_stage_id is None:
        raise HTTPException(status_code=400, detail="Order already completed. No further updates allowed.")

    if stage.id != first_incomplete_stage_id:
        # Provide helpful message with blocking stage name
        blocking_stage_name = None
        for os, stg in order_stages_ordered:
            if os.status != "Completed":
                blocking_stage_name = stg.stage_name
                break
        raise HTTPException(
            status_code=400,
            detail=f"Cannot update this stage yet. Complete previous stage '{blocking_stage_name}' first."
        )

    # Update the order stage
    order_stage.status = update.status
    if update.remarks:
        order_stage.remarks = update.remarks
    order_stage.updated_by = workhead_id

    db.commit()
    db.refresh(order_stage)

    # Check if all stages are completed
    all_stages = db.query(OrderStage).filter(OrderStage.order_id == order_id).all()
    is_order_completed = all(os.status == "Completed" for os in all_stages)

    return {
        "message": "Order stage updated successfully",
        "order": {
            "id": order.id,
            "po_number": order.po_number,
            "product_name": order.product_name
        },
        "stage": {
            "stage_id": stage.id,
            "stage_name": stage.stage_name,
            "status": order_stage.status,
            "remarks": order_stage.remarks
        },
        "is_order_completed": is_order_completed
    }


# Get WorkHead Dashboard Stats
@router.get("/{workhead_id}/dashboard")
def get_workhead_dashboard(workhead_id: int, db: Session = Depends(get_db)):
    workhead = db.query(WorkHead).filter(WorkHead.id == workhead_id).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="No stage assigned to this WorkHead")

    # Get all order stages for this stage
    order_stages = db.query(OrderStage).filter(OrderStage.stage_id == stage.id).all()

    pending_count = sum(1 for os in order_stages if os.status == "Pending")
    in_progress_count = sum(1 for os in order_stages if os.status == "In Progress")
    completed_count = sum(1 for os in order_stages if os.status == "Completed")

    return {
        "workhead": {
            "id": workhead.id,
            "name": workhead.name,
            "employee_id": workhead.employee_id,
            "stage_name": stage.stage_name
        },
        "statistics": {
            "total_orders": len(order_stages),
            "pending": pending_count,
            "in_progress": in_progress_count,
            "completed": completed_count
        }
    }


# Get Orders by Status for WorkHead
@router.get("/{workhead_id}/orders/status/{status}")
def get_orders_by_status(workhead_id: int, status: str, db: Session = Depends(get_db)):
    workhead = db.query(WorkHead).filter(WorkHead.id == workhead_id).first()
    if not workhead:
        raise HTTPException(status_code=404, detail="WorkHead not found")

    stage = db.query(Stage).filter(Stage.workhead_id == workhead.id).first()
    if not stage:
        raise HTTPException(status_code=404, detail="No stage assigned to this WorkHead")

    # Validate status
    valid_statuses = ["pending", "in progress", "completed"]
    if status.lower() not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        )

    # Get order stages with the specified status
    order_stages = db.query(OrderStage, Order).join(Order).filter(
        OrderStage.stage_id == stage.id,
        OrderStage.status == status.title(),
        Order.superadmin_id == workhead.superadmin_id
    ).all()

    orders_data = []
    for order_stage, order in order_stages:
        orders_data.append({
            "order_id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "status": order_stage.status,
            "remarks": order_stage.remarks,
            "updated_at": order_stage.updated_at
        })

    return {
        "workhead": {
            "id": workhead.id,
            "name": workhead.name,
            "stage_name": stage.stage_name
        },
        "status_filter": status.title(),
        "count": len(orders_data),
        "orders": orders_data
    }