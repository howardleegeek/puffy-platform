from datetime import datetime
from enum import Enum
from typing import Optional, List

from pydantic import BaseModel, Field

from app.schemas.base import BaseSchema

class PaymentStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"

class ProductBase(BaseSchema):
    name: str = Field(..., max_length=255)
    price: float = Field(..., gt=0)
    description: Optional[str] = Field(None, max_length=1000)

class ProductCreate(ProductBase):
    pass

class Product(ProductBase):
    id: int

    class Config:
        orm_mode = True

class OrderBase(BaseSchema):
    product_id: int
    user_id: int

class OrderCreate(OrderBase):
    pass

class Order(OrderBase):
    order_id: int
    created_at: datetime
    product: Product

    class Config:
        orm_mode = True

class PaymentBase(BaseSchema):
    user_id: int
    order_id: int
    transaction_id: str = Field(..., max_length=255)
    amount: float = Field(..., gt=0)
    status: PaymentStatus = PaymentStatus.PENDING

class PaymentCreate(PaymentBase):
    pass

class Payment(PaymentBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime]
    order: Order

    class Config:
        orm_mode = True
