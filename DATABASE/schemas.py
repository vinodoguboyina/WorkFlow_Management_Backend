from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# Password Reset Schema (Only this is needed now)
class PasswordResetConfirm(BaseModel):
    employee_id: str
    new_password: str


# SuperAdmin Schemas
class SuperAdminCreate(BaseModel):
    name: str
    company_name: str
    employee_id: str
    password: str


class SuperAdminLogin(BaseModel):
    employee_id: str
    password: str


class SuperAdminResponse(BaseModel):
    id: int
    name: str
    company_name: str
    employee_id: str
    created_at: datetime

    class Config:
        orm_mode = True


# Manager Schemas
class ManagerCreate(BaseModel):
    name: str
    employee_id: str
    password: str


class ManagerLogin(BaseModel):
    employee_id: str
    password: str


class ManagerResponse(BaseModel):
    id: int
    superadmin_id: int
    name: str
    employee_id: str
    created_at: datetime

    class Config:
        orm_mode = True


# WorkHead Schemas
class WorkHeadCreate(BaseModel):
    name: str
    employee_id: str
    password: str


class WorkHeadLogin(BaseModel):
    employee_id: str
    password: str


class WorkHeadResponse(BaseModel):
    id: int
    superadmin_id: int
    name: str
    employee_id: str
    created_at: datetime

    class Config:
        orm_mode = True


# Stage Schemas
class StageCreate(BaseModel):
    stage_name: str
    workhead_id: int


class StageResponse(BaseModel):
    id: int
    superadmin_id: int
    workhead_id: int
    stage_name: str
    created_at: datetime

    class Config:
        orm_mode = True


# Order Schemas
class OrderCreate(BaseModel):
    po_number: str
    customer_details: Optional[str] = ""
    product_name: Optional[str] = ""
    quantity: Optional[int] = 0


class OrderResponse(BaseModel):
    id: int
    superadmin_id: int
    po_number: str
    customer_details: Optional[str]
    product_name: Optional[str]
    quantity: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True


# OrderStage Schemas
class OrderStageUpdate(BaseModel):
    status: str  # Pending, In Progress, Completed
    remarks: Optional[str] = None


class OrderStageResponse(BaseModel):
    id: int
    order_id: int
    stage_id: int
    status: str
    remarks: Optional[str]
    updated_by: Optional[int]
    updated_at: datetime

    class Config:
        orm_mode = True

