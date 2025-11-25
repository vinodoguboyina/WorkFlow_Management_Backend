from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from DATABASE.db import Base
from passlib.context import CryptContext

# Password hashing configuration
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt (truncates to 72 bytes to comply with bcrypt limitation)"""
    password_bytes = password.encode('utf-8')[:72]
    truncated_password = password_bytes.decode('utf-8', errors='ignore')
    return pwd_context.hash(truncated_password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash (truncates to 72 bytes to comply with bcrypt limitation)"""
    password_bytes = plain_password.encode('utf-8')[:72]
    truncated_password = password_bytes.decode('utf-8', errors='ignore')
    return pwd_context.verify(truncated_password, hashed_password)

class SuperAdmin(Base):
    __tablename__ = "superadmins"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    company_name = Column(String(200), nullable=False)  # NEW COLUMN
    employee_id = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    managers = relationship("Manager", back_populates="superadmin", cascade="all, delete-orphan")
    workheads = relationship("WorkHead", back_populates="superadmin", cascade="all, delete-orphan")
    stages = relationship("Stage", back_populates="superadmin", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="superadmin", cascade="all, delete-orphan")


class Manager(Base):
    __tablename__ = "managers"

    id = Column(Integer, primary_key=True, index=True)
    superadmin_id = Column(Integer, ForeignKey("superadmins.id"), nullable=False)
    name = Column(String(100), nullable=False)
    employee_id = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    superadmin = relationship("SuperAdmin", back_populates="managers")


class WorkHead(Base):
    __tablename__ = "workheads"

    id = Column(Integer, primary_key=True, index=True)
    superadmin_id = Column(Integer, ForeignKey("superadmins.id"), nullable=False)
    name = Column(String(100), nullable=False)
    employee_id = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    superadmin = relationship("SuperAdmin", back_populates="workheads")
    stage = relationship("Stage", back_populates="workhead", uselist=False)


class Stage(Base):
    __tablename__ = "stages"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    superadmin_id = Column(Integer, ForeignKey("superadmins.id"), nullable=False)
    workhead_id = Column(Integer, ForeignKey("workheads.id"), nullable=False, unique=True)
    stage_name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    superadmin = relationship("SuperAdmin", back_populates="stages")
    workhead = relationship("WorkHead", back_populates="stage")
    order_stages = relationship("OrderStage", back_populates="stage", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    superadmin_id = Column(Integer, ForeignKey("superadmins.id"), nullable=False)
    po_number = Column(String(100), nullable=False)
    customer_details = Column(Text, nullable=True, default="")
    product_name = Column(String(200), nullable=True, default="")
    quantity = Column(Integer, nullable=True, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True),
                       default=lambda: datetime.now(timezone.utc),
                       onupdate=lambda: datetime.now(timezone.utc))

    # Add unique constraint for po_number per superadmin
    __table_args__ = (
        UniqueConstraint('superadmin_id', 'po_number', name='uq_superadmin_po_number'),
    )

    # Relationships
    superadmin = relationship("SuperAdmin", back_populates="orders")
    order_stages = relationship("OrderStage", back_populates="order", cascade="all, delete-orphan")


class OrderStage(Base):
    __tablename__ = "order_stages"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    stage_id = Column(Integer, ForeignKey("stages.id"), nullable=False)
    status = Column(String(50), default="Pending")
    remarks = Column(Text, nullable=True)
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime(timezone=True),
                       default=lambda: datetime.now(timezone.utc),
                       onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    order = relationship("Order", back_populates="order_stages")
    stage = relationship("Stage", back_populates="order_stages")