# FILE: ROUTERS/superadmin_orders.py
# ============================================
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
import pandas as pd
import io
from DATABASE.db import get_db
from DATABASE.models import SuperAdmin, Stage, WorkHead, Order, OrderStage
from DATABASE.schemas import OrderCreate, OrderResponse

router = APIRouter(prefix="/superadmin", tags=["SuperAdmin - Orders"])


# ========== DELETE ALL ORDERS ==========

@router.delete("/{superadmin_id}/orders/clear-all")
def clear_all_orders(superadmin_id: int, db: Session = Depends(get_db)):
    """Delete all orders and order_stages for a superadmin"""
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    # Get all order IDs first
    order_ids = [order.id for order in db.query(Order).filter(Order.superadmin_id == superadmin.id).all()]
    order_count = len(order_ids)

    if order_count > 0:
        # Delete order_stages first
        db.query(OrderStage).filter(OrderStage.order_id.in_(order_ids)).delete(synchronize_session=False)

        # Then delete orders
        db.query(Order).filter(Order.superadmin_id == superadmin.id).delete(synchronize_session=False)

        db.commit()

    return {
        "message": "All orders cleared successfully",
        "deleted_count": order_count
    }


# ========== PARSE CSV (Preview Only) ==========

@router.post("/{superadmin_id}/orders/parse-csv")
async def parse_csv(superadmin_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Parse CSV and return data for preview/edit (does not create orders)"""
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    contents = await file.read()

    try:
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        elif file.filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Use CSV or Excel (.xlsx, .xls)")

        df.columns = df.columns.str.strip()

        required_columns = ['po_number', 'customer_details', 'product_name', 'quantity']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {', '.join(missing_columns)}. Found columns: {', '.join(df.columns)}"
            )

        df = df.dropna(how='all')

        parsed_orders = []
        errors = []

        for idx, row in df.iterrows():
            po_number = str(row['po_number']).strip() if pd.notna(row['po_number']) else ""
            customer_details = str(row['customer_details']).strip() if pd.notna(row['customer_details']) else ""
            product_name = str(row['product_name']).strip() if pd.notna(row['product_name']) else ""

            # Validate quantity
            quantity = 0
            if pd.notna(row['quantity']):
                try:
                    quantity = int(float(row['quantity']))
                    if quantity < 0:
                        quantity = 0
                except (ValueError, TypeError):
                    quantity = 0

            # Check if PO number is empty
            if not po_number or po_number.lower() == 'nan':
                errors.append(f"Row {idx + 2}: Missing PO number")
                continue

            # Check if PO already exists for THIS superadmin
            existing = db.query(Order).filter(
                Order.superadmin_id == superadmin_id,
                Order.po_number == po_number
            ).first()
            if existing:
                errors.append(f"Row {idx + 2}: PO '{po_number}' already exists in your orders")
                continue

            parsed_orders.append({
                "row_number": idx + 2,
                "po_number": po_number,
                "customer_details": customer_details,
                "product_name": product_name,
                "quantity": quantity,
                "is_valid": True
            })

        return {
            "total_rows": len(df),
            "valid_orders": len(parsed_orders),
            "error_count": len(errors),
            "orders": parsed_orders,
            "errors": errors
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_detail = f"Error processing file: {str(e)}\n{traceback.format_exc()}"
        raise HTTPException(status_code=400, detail=error_detail)


# ========== CREATE BULK ORDERS ==========

@router.post("/{superadmin_id}/orders/bulk-create")
def bulk_create_orders(superadmin_id: int, orders: List[OrderCreate], db: Session = Depends(get_db)):
    """Create multiple orders at once (from frontend preview)"""
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    stages = db.query(Stage).filter(Stage.superadmin_id == superadmin.id).order_by(Stage.id).all()
    if not stages:
        raise HTTPException(status_code=400, detail="No stages found. Please create stages first.")

    created_orders = []
    errors = []

    for order_data in orders:
        try:
            # Check if PO already exists for THIS superadmin
            existing = db.query(Order).filter(
                Order.superadmin_id == superadmin_id,
                Order.po_number == order_data.po_number
            ).first()
            if existing:
                errors.append(f"PO '{order_data.po_number}' already exists in your orders")
                continue

            # Create order
            new_order = Order(
                superadmin_id=superadmin.id,
                po_number=order_data.po_number,
                customer_details=order_data.customer_details or "",
                product_name=order_data.product_name or "",
                quantity=order_data.quantity or 0,
                created_at=func.now(),
                updated_at=func.now()
            )
            db.add(new_order)
            db.flush()

            # Create order stages
            for stage in stages:
                order_stage = OrderStage(
                    order_id=new_order.id,
                    stage_id=stage.id,
                    status="Pending"
                )
                db.add(order_stage)

            db.commit()
            created_orders.append(order_data.po_number)

        except Exception as e:
            db.rollback()
            errors.append(f"PO '{order_data.po_number}': {str(e)}")
            continue

    return {
        "message": "Bulk order creation completed",
        "created_count": len(created_orders),
        "created_orders": created_orders,
        "error_count": len(errors),
        "errors": errors
    }


# ========== UPLOAD AND CREATE (COMBINED) - NEW ENDPOINT ==========

@router.post("/{superadmin_id}/orders/upload-and-create")
async def upload_and_create_orders(
    superadmin_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Parse CSV/Excel AND create orders in one step.
    This is useful for direct upload from Swagger or API clients.
    """
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    stages = db.query(Stage).filter(Stage.superadmin_id == superadmin.id).order_by(Stage.id).all()
    if not stages:
        raise HTTPException(status_code=400, detail="No stages found. Please create stages first.")

    contents = await file.read()

    try:
        # Parse file
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        elif file.filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Use CSV or Excel (.xlsx, .xls)")

        df.columns = df.columns.str.strip()

        required_columns = ['po_number', 'customer_details', 'product_name', 'quantity']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {', '.join(missing_columns)}. Found columns: {', '.join(df.columns)}"
            )

        df = df.dropna(how='all')

        created_orders = []
        skipped_orders = []
        errors = []

        for idx, row in df.iterrows():
            po_number = str(row['po_number']).strip() if pd.notna(row['po_number']) else ""
            customer_details = str(row['customer_details']).strip() if pd.notna(row['customer_details']) else ""
            product_name = str(row['product_name']).strip() if pd.notna(row['product_name']) else ""

            # Validate quantity
            quantity = 0
            if pd.notna(row['quantity']):
                try:
                    quantity = int(float(row['quantity']))
                    if quantity < 0:
                        quantity = 0
                except (ValueError, TypeError):
                    quantity = 0

            # Check if PO number is empty
            if not po_number or po_number.lower() == 'nan':
                errors.append(f"Row {idx + 2}: Missing PO number - skipped")
                continue

            # Check if PO already exists for THIS superadmin
            existing = db.query(Order).filter(
                Order.superadmin_id == superadmin_id,
                Order.po_number == po_number
            ).first()
            if existing:
                skipped_orders.append(po_number)
                errors.append(f"Row {idx + 2}: PO '{po_number}' already exists - skipped")
                continue

            try:
                # Create order
                new_order = Order(
                    superadmin_id=superadmin.id,
                    po_number=po_number,
                    customer_details=customer_details,
                    product_name=product_name,
                    quantity=quantity,
                    created_at=func.now(),
                    updated_at=func.now()
                )
                db.add(new_order)
                db.flush()

                # Create order stages
                for stage in stages:
                    order_stage = OrderStage(
                        order_id=new_order.id,
                        stage_id=stage.id,
                        status="Pending"
                    )
                    db.add(order_stage)

                db.commit()
                created_orders.append(po_number)

            except Exception as e:
                db.rollback()
                errors.append(f"Row {idx + 2}: PO '{po_number}' - {str(e)}")
                continue

        return {
            "message": "Upload and creation completed",
            "total_rows": len(df),
            "created_count": len(created_orders),
            "created_orders": created_orders,
            "skipped_count": len(skipped_orders),
            "skipped_orders": skipped_orders,
            "error_count": len(errors),
            "errors": errors
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_detail = f"Error processing file: {str(e)}\n{traceback.format_exc()}"
        raise HTTPException(status_code=400, detail=error_detail)


# ========== SINGLE ORDER CREATION ==========

@router.post("/{superadmin_id}/orders", response_model=OrderResponse)
def create_order(superadmin_id: int, order: OrderCreate, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    # Check if PO already exists for THIS superadmin
    existing = db.query(Order).filter(
        Order.superadmin_id == superadmin_id,
        Order.po_number == order.po_number
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="PO Number already exists in your orders")

    stages = db.query(Stage).filter(Stage.superadmin_id == superadmin.id).order_by(Stage.id).all()
    if not stages:
        raise HTTPException(status_code=400, detail="No stages found. Please create stages first before adding orders.")

    new_order = Order(
        superadmin_id=superadmin.id,
        po_number=order.po_number,
        customer_details=order.customer_details or "",
        product_name=order.product_name or "",
        quantity=order.quantity or 0,
        created_at=func.now(),
        updated_at=func.now()
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    for stage in stages:
        order_stage = OrderStage(
            order_id=new_order.id,
            stage_id=stage.id,
            status="Pending"
        )
        db.add(order_stage)

    db.commit()
    return new_order


# ========== GET ORDERS ==========

@router.get("/{superadmin_id}/orders")
def get_orders(superadmin_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    orders = db.query(Order).filter(Order.superadmin_id == superadmin.id).order_by(Order.created_at.desc()).all()

    result = []
    for order in orders:
        order_stages = db.query(OrderStage).filter(OrderStage.order_id == order.id).all()

        current_stage_name = None
        is_completed = True

        for os in order_stages:
            if os.status != "Completed":
                is_completed = False
                if current_stage_name is None:
                    stage = db.query(Stage).filter(Stage.id == os.stage_id).first()
                    current_stage_name = stage.stage_name if stage else "Unknown"

        if current_stage_name is None:
            current_stage_name = "Completed"

        # Get the last stage completion date for completed orders
        completion_date = order.updated_at
        if is_completed:
            # Find the last completed stage's updated_at timestamp
            last_completed_stage = max(
                (os for os in order_stages if os.status == "Completed"),
                key=lambda x: x.updated_at,
                default=None
            )
            if last_completed_stage:
                completion_date = last_completed_stage.updated_at

        result.append({
            "id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "current_stage": current_stage_name,
            "is_completed": is_completed,
            "created_at": order.created_at,
            "updated_at": completion_date
        })

    return result


# ========== GET ORDER DETAILS ==========

@router.get("/{superadmin_id}/orders/{order_id}")
def get_order_details(superadmin_id: int, order_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.superadmin_id == superadmin.id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order_stages = db.query(OrderStage, Stage, WorkHead).join(
        Stage, OrderStage.stage_id == Stage.id
    ).join(
        WorkHead, Stage.workhead_id == WorkHead.id
    ).filter(
        OrderStage.order_id == order_id
    ).order_by(Stage.id).all()

    stages_data = []
    is_completed = True
    current_stage_id = None

    for order_stage, stage, workhead in order_stages:
        if order_stage.status != "Completed" and is_completed:
            is_completed = False
            current_stage_id = stage.id

        stages_data.append({
            "stage_id": stage.id,
            "stage_name": stage.stage_name,
            "workhead_name": workhead.name,
            "workhead_employee_id": workhead.employee_id,
            "status": order_stage.status,
            "remarks": order_stage.remarks,
            "updated_at": order_stage.updated_at
        })

    return {
        "order": {
            "id": order.id,
            "po_number": order.po_number,
            "customer_details": order.customer_details,
            "product_name": order.product_name,
            "quantity": order.quantity,
            "current_stage_id": current_stage_id,
            "is_completed": is_completed,
            "created_at": order.created_at,
            "updated_at": order.updated_at
        },
        "stages": stages_data
    }


# ========== DELETE SINGLE ORDER ==========

@router.delete("/{superadmin_id}/orders/{order_id}")
def delete_order(superadmin_id: int, order_id: int, db: Session = Depends(get_db)):
    superadmin = db.query(SuperAdmin).filter(SuperAdmin.id == superadmin_id).first()
    if not superadmin:
        raise HTTPException(status_code=404, detail="SuperAdmin not found")

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.superadmin_id == superadmin.id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order_po = order.po_number

    db.delete(order)
    db.commit()

    return {
        "message": "Order deleted successfully",
        "deleted_order": {
            "id": order_id,
            "po_number": order_po
        }
    }