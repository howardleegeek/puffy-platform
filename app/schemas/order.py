from app.schemas.base import BaseModel
from app.enums import OrderStatus, ShippingStatus, PaymentStatus, Currency, OrderType, PaymentType
from pydantic import Field
from typing import List, Optional
import decimal
from datetime import datetime
from enum import Enum
from typing import Optional, List

from pydantic import BaseModel, Field

class OrderToken(BaseModel):
    # the token for purchasing product/item
    id: int
    name: str 
    seq: int 
    web3_name: Optional[str] = Field(None, description="Web3 name")
    owner: Optional[str] = Field(None, description="Owner address")
    on_chain: Optional[bool] = Field(None, description="Is on-chain")
    order_id: str


class OrderItem(BaseModel):
    order_item_id: Optional[int] = None
    order_id: Optional[str] = None
    product_id: str 
    price: decimal.Decimal = 0.0
    qty: int

    class Config:
        orm_mode = True


class ShippingAddress(BaseModel):
    id: str = Field(max_length=255, default=None)
    name: Optional[str] = Field(max_length=50, default=None)
    email: Optional[str] = Field(max_length=255, default=None)
    phone_number: Optional[str] = Field(max_length=50, default=None)
    address_line_1: Optional[str] = Field(max_length=100, default=None)
    address_line_2: Optional[str] = Field(max_length=100, default=None)
    city: Optional[str] = Field(max_length=100, default=None)
    state: Optional[str] = Field(max_length=100, default=None)
    country: Optional[str] = Field(max_length=100, default=None)
    postal_code: Optional[str] = Field(max_length=100, default=None)
    pccc: Optional[str] = Field(max_length=100, default=None)
    
    class Config:
        from_attributes = True

class OrderCreate(OrderBase):
    pass

class ShippingTrack(BaseModel):
    id: str = Field(max_length=255, default=None)
    order_id: str = Field(max_length=255, default=None)
    seq: int = 0
    carrier: Optional[str] = Field(max_length=50, default=None)
    tracking_no: Optional[str] = Field(max_length=50, default=None)
    status: Optional[ShippingStatus] = None
    comments: Optional[str] = Field(max_length=200, default=None)

    class Config:
        from_attributes = True


class Payment(BaseModel):
    id: str  # trx_hash
    order_id: str
    from_address: Optional[str] = None
    to_address: Optional[str] = None
    value: Optional[int] = None
    amount: Optional[decimal.Decimal] = None
    currency: Optional[Currency] = None
    created_at: datetime
    transferred_at: datetime
    success: bool
    status: Optional[PaymentStatus] = None

    class Config:
        orm_mode = True

class PaymentBase(BaseSchema):
    user_id: int
    order_id: int
    transaction_id: str = Field(..., max_length=255)
    amount: float = Field(..., gt=0)
    status: PaymentStatus = PaymentStatus.PENDING

class Order(BaseModel):
    id: Optional[str] = Field(max_length=255, default=None)
    user_id: Optional[str] = Field(max_length=255, default=None)
    order_type: Optional[OrderType] = OrderType.NORMAL
    price: Optional[decimal.Decimal] = 0
    currency: Optional[Currency] = Currency.USD
    shipping_fee: Optional[decimal.Decimal] = 0
    referral_code: Optional[str] = None
    pass_code: Optional[str] = None
    nft_id: Optional[int] = None
    status: Optional[OrderStatus] = None
    payment_type: Optional[PaymentType] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    addr_locked: Optional[bool] = False
    order_token: Optional[OrderToken] = None
    items: Optional[List[OrderItem]] = []
    payment: Optional[Payment] = None
    shipping_address: Optional[ShippingAddress] = None
    shipping_track: Optional[List[ShippingTrack]] = []

class Payment(PaymentBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime]
    order: Order

    class Config:
        from_attributes = True


class TieredReward(BaseModel):
    item: str
    user_level: int
    hierarchy_level: int
    usd: Optional[decimal.Decimal] = 0
    upoints: int

    class Config:
        from_attributes = True


class Referral(BaseModel):

    referral_code: str = Field(max_length=255, default=None)
    owner: str = Field(max_length=255, default=None)
    rewards: List[TieredReward] = [] # for user info

    class Config:
        from_attributes = True


class PromoteInfo(BaseModel):
    referrer: Optional[str] = None
