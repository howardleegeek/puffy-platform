from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from app.schemas.base import BaseModel
from app.models.enums import UserType
from app.schemas.nft import RewardNft


class Balance(BaseModel):
    id: str
    pearls: int
    score: int
    updated_at: Optional[datetime] = None


class RewardRecord(BaseModel):
    id: int
    user_id: str
    event: str
    score: int
    created_at: datetime


class User(BaseModel):
    id: Optional[str] = None
    twitter_id: Optional[str] = None
    twitter_name: Optional[str] = None
    twitter_username: Optional[str] = None
    twitter_icon_url: Optional[str] = None
    ton_address: Optional[str] = None
    ton_address_hex: Optional[str] = None
    sol_address: Optional[str] = None
    user_type: Optional[UserType] = UserType.NOMAD
    created_at: Optional[datetime] = None
    balance: Optional[Balance] = None
    reward_nfts: Optional[List[RewardNft]] = None
    reward_records: Optional[List[RewardRecord]] = None


class UphoneOwner(BaseModel):
    id: str
    ton_address_hex: str
    ton_address_b64: str
    twitter: Optional[str] = None
    founder_token: int
    friend_token: int
    upoints: int


class TwitterOauthResult(BaseModel):
    access_token: str
    user_id: str
    user_name: str
    user_icon_url: Optional[str] = None


