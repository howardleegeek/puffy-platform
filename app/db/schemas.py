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
    REFUNDED = "refunded"
    

class ShippingStatus(Enum):
    NEW = "new"
    RENEW = "renew"
    REQUESTED = "requested"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    DENIED = "denied"
    USER_REJECTED = "user_rejected"

class Currency(Enum):
    USDT = "USDT"
    TON = "TON"
    USD = "USD"
    USDC = "USDC"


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


class Product(BaseModel):
    id: str = Field(max_length=255, 
        description="Unique product ID", example="ubs1")
    name: str = Field(max_length=255, 
        description="Product name", example="Fluffy Teddy Bear")
    description: str = Field(max_length=512, 
        description="Product description", example="A soft and cuddly teddy bear.")
    price: decimal.Decimal     
    sm_icon_url: Optional[str] = None
    md_icon_url: Optional[str] = None
    lg_icon_url: Optional[str] = None
    image_url: Optional[str] = None
    reward_points: int = 0
    reward_referee_points: int = 0


class TieredReward(BaseModel):
    id: int 
    item: str 
    user_level: int 
    hierarchy_level: int 
    usd_pct: Decimal 
    points: int 


class RewardRecord(BaseModel):
    id: Optional[int] = None
    wallet_id: str
    event: str
    item: Optional[str]
    points: Optional[int] = 0 
    usd: Optional[decimal.Decimal] = 0
    created_at: Optional[datetime] = None
    timestamp: Optional[int] = 0
    
    class Config:
        from_attributes = True


class Wallet(BaseModel):
    id: str = Field(max_length=255)
    address: str = Field(max_length=255)
    address_hex: Optional[str] = Field(max_length=255, default=None)
    ton_address: Optional[str] = Field(max_length=255, default=None)
    ton_address_hex: Optional[str] = Field(max_length=255, default=None)
    email: Optional[str] = Field(max_length=255, default=None)
    twitter: Optional[str] = Field(max_length=255, default=None)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    balance: Optional[Balance] = None
    records: Optional[List[RewardRecord]] = []
    referral: Optional[Referral] = None
    latest_daily_reward: Optional[int] = None
    nfts: List[NftItem] = []


    class Config:
        from_attributes = True


class Balance(BaseModel):
    id: str = Field(max_length=255)
    referrals: int = 0
    indirect_referrals: int = 0
    points: int = 0
    usd: decimal.Decimal = 0
    total_usd: decimal.Decimal = 0
    updated_at: Optional[datetime] = None
    ranking: int = 0

    class Config:
        from_attributes = True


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
    order_item_id: int 
    order_id: str 
    product_id: str 
    price: decimal.Decimal
    qty: int

    class Config:
        from_attributes = True



class Order(BaseModel):
    id: Optional[str] = Field(max_length=255, default=None)
    wallet_id: Optional[str] = Field(max_length=255, default=None)
    order_type: str 
    price: Optional[decimal.Decimal] = 0
    currency: Optional[str] = 'USD'
    shipping_fee: Optional[decimal.Decimal] = 0
    referral_code: Optional[str] = None
    nft_id: Optional[str] = None
    status: Optional[str] = Field(max_length=32, default=None)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    addr_locked: Optional[bool] = False
    order_token: Optional[OrderToken]
    payment: Optional[Payment] = None
    shipping_address: Optional[ShippingAddress] = None
    shipping_track: Optional[List[ShippingTrack]] = []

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


class Payment(BaseModel):
    id: str  # trx_hash
    order_id: str
    from_address: Optional[str] = None
    to_address: Optional[str] = None
    value: Optional[int] = None
    amount: Optional[decimal.Decimal] = None
    currency: Optional[str] = None
    created_at: datetime
    transferred_at: datetime
    success: bool
    status: str

    class Config:
        from_attributes = True


class CommunityNft(BaseModel):
    id: int 
    nft_address: str
    nft_collection: str 
    chain: str 
    community: str 


class Referral(BaseModel):

    referral_code: str = Field(max_length=255, default=None)
    owner: str = Field(max_length=255, default=None)
    rewards: List[TieredReward] = [] # for user info

    class Config:
        from_attributes = True


class PromoteInfo(BaseModel):
    referrer: Optional[str] = None


class TieredReward(BaseModel):
    item: str
    user_level: int
    hierarchy_level: int
    usd: Optional[decimal.Decimal] = 0
    upoints: int

    class Config:
        from_attributes = True


class WalletBrief(BaseModel):
    twitter: str
    upoints: int

