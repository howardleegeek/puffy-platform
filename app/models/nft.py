from app.models.base import BaseTable
from sqlalchemy import Boolean, ForeignKey, Integer, String, DateTime, Enum, Text, UniqueConstraint
from sqlalchemy.types import DECIMAL
import datetime
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from app.models.enums import NftPaymentStatus, NftStatus
from app.models.user import User
from app.models.enums import Chain, VmType


class Campaign(Base):
    __tablename__ = 'campaigns'

    campaign_id = mapped_column(Integer, primary_key=True, autoincrement=True)
    name = mapped_column(String(255), nullable=False)
    description = mapped_column(Text)
    edition = mapped_column(String(255), nullable=False)
    requirement = mapped_column(String(255), nullable=False)
    collection_address = mapped_column(String(255), nullable=False)
    collection_name = mapped_column(String(255), nullable=False)
    chain = mapped_column(Enum(Chain), nullable=False)
    vm_type = mapped_column(Enum(VmType), nullable=False)
    start_date = mapped_column(DateTime)
    end_date = mapped_column(DateTime)
    limit = mapped_column(Integer) # how many limited
    nft_collection_meta_id = mapped_column(Integer, nullable=True)
    video_url = mapped_column(String(255), nullable=True)
    logo_url = mapped_column(String(255), nullable=True)
    x_post_url = mapped_column(String(512), nullable=True)
    video_poster_url = mapped_column(String(512), nullable=True)


# NFT token comes with the campain as a reward on-chain
class RewardNft(BaseTable):
    __tablename__ = "reward_nft"

    id = mapped_column(String(255), primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("user.id"))
    campaign_id = mapped_column(Integer, ForeignKey('campaigns.campaign_id'))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    symbol: Mapped[str] = mapped_column(String(255), nullable=False)
    seq: Mapped[int] = mapped_column(Integer)
    meta_url: Mapped[str] = mapped_column(String(255), nullable=True)
    token_address: Mapped[str] = mapped_column(String(255), nullable=True)
    collection_address: Mapped[str] = mapped_column(String(255), nullable=True)
    image_url: Mapped[str] = mapped_column(String(255), nullable=True)
    video_url: Mapped[str] = mapped_column(String(255), nullable=True)
    on_chain_image_url: Mapped[str] = mapped_column(String(255), nullable=True)
    status = mapped_column(Enum(NftStatus), nullable=False, default=NftStatus.NEW)
    minted_times: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime)
    minted_at: Mapped[datetime.datetime] = mapped_column(DateTime, nullable=True)
    user: Mapped["User"] = relationship(back_populates="reward_nfts")
    __table_args__ = (UniqueConstraint('user_id', 'campaign_id', name='campaign_user_uq'),)

# class RewardNftPayment(BaseTable):
#     __tablename__ = 'reward_nft_payment'

#     id = mapped_column(Integer, primary_key=True, autoincrement=True)
#     nft_id: Mapped[int] = mapped_column(
#         Integer, ForeignKey('reward_nft.id'), nullable=False, index=True)
#     user_id: Mapped[str] = mapped_column(
#         String(255), ForeignKey('user.id'), nullable=False, index=True)
#     amount: Mapped[DECIMAL] = mapped_column(DECIMAL(20, 6), nullable=False)
#     transaction_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=True, index=True)
#     status = mapped_column(Enum(NftPaymentStatus), nullable=False, default='NEW')
#     error_message: Mapped[str] = mapped_column(String(500), nullable=True)
#     created_at: Mapped[datetime.datetime] = mapped_column(
#         DateTime, nullable=True)
#     confirmed_at: Mapped[datetime.datetime] = mapped_column(
#         DateTime, nullable=True)
#     completed_at: Mapped[datetime.datetime] = mapped_column(
#         DateTime, nullable=True)

