from app.schemas.base import BaseModel
from enum import Enum
from pydantic import Field
from typing import List, Optional
import decimal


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
    id: Optional[str] = Field(max_length=255)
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


class WalletBrief(BaseModel):
    twitter: str
    upoints: int


class CommunityNft(BaseModel):
    id: int 
    nft_address: str
    nft_collection: str 
    chain: str 
    community: str 
    wallet_id: str
