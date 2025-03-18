from app.schemas.base import BaseModel
from app.schemas.community import Community
from enum import Enum
from pydantic import Field
from typing import List, Optional
import decimal
from datetime import datetime


class TieredReward(BaseModel):
    id: int 
    item: str 
    user_level: int 
    hierarchy_level: int 
    usd_pct: decimal.Decimal 
    points: int 


class Referral(BaseModel):

    referral_code: str = Field(max_length=255, default=None)
    wallet_id: str = Field(max_length=255, default=None)
    rewards: List[TieredReward] = [] # for user info

    class Config:
        from_attributes = True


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


class Wallet(BaseModel):
    id: Optional[str] = Field(max_length=255)
    address: str = Field(max_length=255)
    address_hex: Optional[str] = Field(max_length=255, default=None)
    ton_address: Optional[str] = Field(max_length=255, default=None)
    ton_address_hex: Optional[str] = Field(max_length=255, default=None)
    twitter: Optional[str] = Field(max_length=255, default=None)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    balance: Optional[Balance] = None
    records: Optional[List[RewardRecord]] = []
    referral: Optional[Referral] = None
    latest_daily_reward: Optional[int] = None


    class Config:
        from_attributes = True



class WalletBrief(BaseModel):
    twitter: str
    upoints: int


class CommunityNft(BaseModel):
    id: Optional[int] = 0 
    nft_address: str
    collection_address: Optional[str] = None
    community_name: Optional[str] = None
    community_id: Optional[int] = 0
    wallet_id: Optional[str] = None
    used: bool
    meta_name: str
    meta_image: str
    meta_content_url: str
    meta_description: str 
    community: Optional[Community]

    class Config:
        from_attributes = True
