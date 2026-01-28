from datetime import datetime
from decimal import Decimal
from typing import Optional
from app.schemas.base import BaseModel
from app.models.enums import NftPaymentStatus, NftStatus, Chain, VmType, Currency
from app.schemas.user import UserSchema


# class RewardNftPayment(BaseModel):
#     id: int
#     nft_id: int
#     user_id: str
#     amount: Decimal
#     transaction_hash: Optional[str] = None
#     status: NftPaymentStatus
#     error_message: Optional[str] = None
#     created_at: Optional[datetime] = None
#     confirmed_at: Optional[datetime] = None
#     completed_at: Optional[datetime] = None


class RewardNft(BaseModel):
    id: str
    user_id: str
    campaign_id: Optional[int] = None
    name: str
    symbol: str
    seq: int
    meta_url: str
    token_address: Optional[str] = None
    collection_address: Optional[str] = None
    image_url: Optional[str] = None
    video_url: Optional[str] = None
    on_chain_image_url: Optional[str] = None
    x_post_url: Optional[str] = None
    status: NftStatus
    minted_times: Optional[int] = None
    created_at: datetime
    minted_at: Optional[datetime] = None
    user: Optional[UserSchema] = None
    gas_fee: Decimal
    currency: Currency


class NftCollectionMeta(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    symbol: Optional[str] = None
    description: Optional[str] = None
    chain: Chain
    collection_id: Optional[str] = None
    merkletree_id: Optional[str] = None
    image_url: Optional[str] = None
    collection_image_url: Optional[str] = None
    video_url: Optional[str] = None
    on_chain_image_url: Optional[str] = None
    gas_fee: Decimal
    currency: Currency

class Campaign(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    edition: Optional[str] = None
    requirement: Optional[str] = None
    collection_address: str
    collection_name: Optional[str] = None
    chain: Optional[Chain] = Chain.SOL
    vm_type: Optional[VmType] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    start_date_timestamp: Optional[float] = None
    end_date_timestamp: Optional[float] = None
    limit: Optional[int] = 0
    video_url: Optional[str] = None 
    logo_url: Optional[str] = None 
    nft_name: Optional[str] = None
    nft_symbol: Optional[str] = None
    nft_description: Optional[str] = None
    nft_meta_url: Optional[str] = None
    nft_collection_id: Optional[str] = None
    nft_merkletree_id: Optional[str] = None
    nft_image_url: Optional[str] = None 
    nft_collection_image_url: Optional[str] = None 
    nft_video_url: Optional[str] = None 
    nft_on_chain_image_url: Optional[str] = None
    nft_gas_fee: Optional[Decimal] = None
    x_post_url: Optional[str] = None
    video_poster_url: Optional[str] = None
    is_active: Optional[bool] = None


    def set_is_active(self):
        now = datetime.now()
        self.is_active = now > self.start_date and now < self.end_date

    def set_date_ts(self):
        self.start_date_timestamp = self.start_date.timestamp()
        self.end_date_timestamp = self.end_date.timestamp()

    def set_value(self):
        self.set_is_active()
        self.set_date_ts()



