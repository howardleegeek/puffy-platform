from pydantic import BaseModel as PydanticBaseModel, Field
from datetime import datetime
from typing import Optional, List
import decimal
from enum import Enum, auto



class OrderStatus(Enum):
    NEW = "new"
    PAID = "paid"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"

class ShippingStatus(Enum):
    REQUESTED = "requested"
    APPROVED = "approved"
    SHIPPED = "shipped"

class UpgradeStatus(Enum):
    CONFIRMED = "confirmed"

class ItemType(Enum):
    FOUNDER = "founder"
    FRIEND = "friend"

class RedeemStatus(Enum):
    NEW = "new"
    USED = "used"

class ShippingStatus(Enum):
    NEW = "new"
    RENEW = "renew"
    REQUESTED = "requested"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    DENIED = "denied"

class Currency(Enum):
    USDT = "USDT"
    TON = "TON"
    USD = "USD"


class Event(Enum):

    REFEREE = "referee"
    REFERRAL = "referral"
    INDIRECT_REFERRAL = "indirect_referral"
    PURCHASE = "purchase"
    PROMOTE_REFERRAL = "promote_referral"
    PROMOTE_REFEREE = "promote_referee"
    TWITTER_AUTH = "twitter_auth"
    TWITTER_FOLLOW_PUFFY = "twitter_follow_puffy"
    TWITTER_FOLLOW_SOON = "twitter_follow_soon"
    TWITTER_RETWEET = "twitter_retweet"
    TG_AUTH = "tg_auth"
    TG_JOIN_GROUP = "tg_join_group"
    DISCORD_JOIN_PUFFY = "discord_join_puffy"
    DISCORD_JOIN_SOON = "discord_join_soon"
    

class BaseModel(PydanticBaseModel):
    def dict(self, exclude_none=True, **kwargs):
        return super().dict(exclude_none=exclude_none, **kwargs)

class Balance(BaseModel):
    id: str = Field(max_length=255)
    founder_token: int = 0
    friend_token: int = 0
    referrals: int = 0
    indirect_referrals: int = 0
    total_usd: decimal.Decimal = 0
    usd: decimal.Decimal = 0
    upoints: int = 0
    updated_at: Optional[datetime] = None
    unclaimed_founder_token: int = 0
    ranking: int = 0

    class Config:
        from_attributes = True

class PromoteInfo(BaseModel):
    referrer: Optional[str] = None

class NftItem(BaseModel):
    name: str = Field(max_length=255)
    web3_name: str = Field(max_length=255)
    seq: int = 0

    class Config:
        from_attributes = True

class Wallet(BaseModel):
    id: str = Field(max_length=255)
    address: Optional[str] = Field(max_length=255, default=None)
    address_hex: Optional[str] = Field(max_length=255, default=None)
    twitter: Optional[str] = Field(max_length=255, default=None)
    balance: Optional[Balance] = None
    latest_daily_reward: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    items: List[NftItem] = []


    class Config:
        from_attributes = True


class User(BaseModel):
    id: str = Field(max_length=255)
    email: str = Field(max_length=255)
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ShippingAddress(BaseModel):
    id: str = Field(max_length=255, default=None)
    name: Optional[str] = Field(max_length=50, default=None)
    phone_number: Optional[str] = Field(max_length=50, default=None)
    address_line_1: Optional[str] = Field(max_length=100, default=None)
    address_line_2: Optional[str] = Field(max_length=100, default=None)
    city: Optional[str] = Field(max_length=100, default=None)
    state: Optional[str] = Field(max_length=100, default=None)
    country: Optional[str] = Field(max_length=100, default=None)
    postal_code: Optional[str] = Field(max_length=100, default=None)
    pcc: Optional[str] = Field(max_length=100, default=None)
    
    class Config:
        from_attributes = True

class ShippingTrack(BaseModel):
    id: str = Field(max_length=255, default=None)
    order_id: str = Field(max_length=255, default=None)
    seq: int = 0
    carrier: Optional[str] = Field(max_length=50, default=None)
    tracking_no: Optional[str] = Field(max_length=50, default=None)
    status: Optional[str] = Field(max_length=50, default=None)
    comments: Optional[str] = Field(max_length=200, default=None)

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
    rewards: List[TieredReward] = []

    class Config:
        from_attributes = True

class TonPayment(BaseModel):
    id: str  # trx_hash
    order_id: str
    from_address: Optional[str] = None
    to_address: Optional[str] = None
    value: Optional[int] = None
    amount: Optional[decimal.Decimal] = None
    currency: Optional[str] = None
    lt: int
    utime: int
    created_at: datetime
    orig_status: str
    end_status: str
    success: bool
    aborted: bool
    destroyed: bool
    bounce: bool
    bounced: bool
    matched: bool

    class Config:
        from_attributes = True


class Order(BaseModel):
    id: Optional[str] = Field(max_length=255, default=None)
    user_id: Optional[str] = Field(max_length=255, default=None)
    qty: int = 0
    address_b64: Optional[str] = None
    charge_price: Optional[decimal.Decimal] = 0
    charge_currency: Optional[str] = 'JUSDT'
    referral: Optional[str] = None
    item: str
    status: Optional[str] = Field(max_length=32, default=None)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    list_price: Optional[decimal.Decimal] = 0 # amount usdt
    ton_payment: Optional[TonPayment] = None
    shipping_address: Optional[ShippingAddress] = None
    shipping_track: Optional[List[ShippingTrack]] = []
    shipping_status: Optional[str] = None
    upgrade_status: Optional[str] = None
    addr_locked: Optional[bool] = False

    class Config:
        from_attributes = True


class RewardRecord(BaseModel):
    id: Optional[int] = None
    wallet_id: str
    event: str
    created_at: Optional[datetime] = None
    timestamp: Optional[int] = 0
    item: Optional[str]
    upoints: Optional[int] = 0 
    usd: Optional[decimal.Decimal] = 0

    class Config:
        from_attributes = True


class WalletBrief(BaseModel):
    twitter: str
    upoints: int

class CoinPrice(BaseModel):
    price: float
    change_in_last24: float 

class CoinPrices(BaseModel):
    ton: CoinPrice 
    eth: CoinPrice 
    btc: CoinPrice
