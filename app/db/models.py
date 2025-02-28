from sqlalchemy import Boolean, ForeignKey, Integer, BigInteger, String, DateTime, Enum
from sqlalchemy.types import DECIMAL
from .base import Base
import datetime
from .schemas import Event
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from typing import List, Optional, Tuple
import hashlib
from decimal import Decimal


REWARD_MAPPING = {
    Event.TG_AUTH: 0,
    Event.TG_JOIN_GROUP: 0,
    Event.PROMOTE_REFEREE: 0,
    Event.PROMOTE_REFERRAL: 0,
    Event.REFEREE: 0,
    Event.REFERRAL: 0,
    Event.INDIRECT_REFERRAL: 0,
    Event.PURCHASE: 0,
    Event.TWITTER_AUTH: 0,
    Event.TWITTER_FOLLOW_SOON: 0,
    Event.TWITTER_FOLLOW_PUFFY: 0,
    Event.TWITTER_RETWEET: 0,
}


class BaseTable(Base):
    __abstract__ = True

    def __repr__(self):
        """
        Returns a string representation of the model, including all fields.
        """
        return f"{self.__class__.__name__}({', '.join(f'{key}={value}' for key, value in self.__dict__.items() if not key.startswith('_'))})"


class Product(BaseTable):
    __tablename__ = 'products'
    id: Mapped[str] = mapped_column(  #ubs1, puffy1, 
        String(255), primary_key=True)
    name: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(
        String(512), nullable=False, index=True)
    price = mapped_column(DECIMAL(20, 2)) # cent 159.99 15999 as cent
    sm_icon_url: Mapped[str] = mapped_column(String(255), nullable=True)
    md_icon_url: Mapped[str] = mapped_column(String(255), nullable=True)
    lg_icon_url: Mapped[str] = mapped_column(String(255), nullable=True)
    image_url: Mapped[str] = mapped_column(String(255), nullable=True)
    reward_points: Mapped[int] = mapped_column(Integer, nullable=False)
    reward_referee_points: Mapped[int] = mapped_column(Integer, nullable=False)


class TieredReward(BaseTable):
    __tablename__ = 'tiered_rewards'
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    item: Mapped[str] = mapped_column(
        String(255), ForeignKey("products.id"))
    user_level: Mapped[int] = mapped_column(Integer, nullable=False)
    hierarchy_level: Mapped[int] = mapped_column(Integer, nullable=False)
    usd_pct: Mapped[Decimal] = mapped_column(DECIMAL(20, 2), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)


class RewardRecord(BaseTable):
    __tablename__ = 'reward_records'
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    wallet_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"))
    event: Mapped[str] = mapped_column(String(255))
    item: Mapped[str] = mapped_column(String(255))
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    usd: Mapped[Decimal] = mapped_column(DECIMAL(20, 9), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime)
    wallet: Mapped["Wallet"] = relationship(back_populates="records")


class Wallet(BaseTable):
    __tablename__ = 'wallets'

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    address: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    address_hex: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    ton_address: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=True)
    ton_address_hex: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    email:  Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    twitter:  Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, nullable=True)
    balance: Mapped["Balance"] = relationship(back_populates="wallet")
    records: Mapped[List["RewardRecord"]] = relationship(
        back_populates="wallet")
    referral: Mapped["Referral"] = relationship()

    def get_level(self) -> int:
        return self.balance.get_level()
    
    def add_referral_reward(
            self, item: str, oys: int, usd: Decimal,
            created_at: Optional[datetime.datetime] = None):
        reward = (oys, usd)
        self.balance.referrals += 1
        return self.update_points_and_gen_record(
            item, Event.REFERRAL, created_at, reward)

    def add_referee_reward(
            self, item: str, oys: int,
            created_at: Optional[datetime.datetime] = None):
        reward = (oys, 0)
        return self.update_points_and_gen_record(
            item, Event.REFEREE, created_at, reward)

    def add_indirect_referral_reward(
            self, item: str, oys: int, usd: Decimal,
            created_at: Optional[datetime.datetime] = None):
        reward = (oys, usd)
        self.balance.indirect_referrals += 1
        return self.update_points_and_gen_record(
            item, Event.INDIRECT_REFERRAL, created_at, reward)

    def add_purchase_reward(
            self, item: str, oys: int,
            created_at: Optional[datetime.datetime] = None):
        reward = (oys, 0)
        return self.update_points_and_gen_record(
            item, Event.PURCHASE, created_at, reward)

    def update_points_and_gen_record(
        self,
        item: str,
        event: Event,
        created_at: Optional[datetime.datetime] = None,
        reward: Tuple[int, int] = (0, 0),
    ) -> Optional[RewardRecord]:
        oys, usd = reward[0], round(reward[1], 2)
        self.balance.points += oys
        self.balance.usd += usd
        self.balance.total_usd += usd
        event_time = datetime.datetime.now() if created_at is None else created_at
        self.balance.updated_at = event_time
        return RewardRecord(
            wallet_id=self.id,
            item=item,
            created_at=event_time,
            points=oys,
            usd=usd,
            event=event.value)


class Balance(BaseTable):
    __tablename__ = 'balances'

    id: Mapped[str] = mapped_column(
        ForeignKey("wallets.id"), primary_key=True)
    referrals = mapped_column(Integer, nullable=False)
    indirect_referrals = mapped_column(Integer, nullable=False)
    points = mapped_column(Integer, index=True, nullable=False)
    usd = mapped_column(DECIMAL(20, 9), nullable=False)
    total_usd = mapped_column(DECIMAL(20, 9), nullable=False)
    updated_at = mapped_column(DateTime, nullable=True)
    wallet: Mapped["Wallet"] = relationship(back_populates="balance")

    def get_level(self) -> int:
        if self.referrals <= 5:
            return 1
        elif self.referrals <= 15:
            return 2
        elif self.referrals <= 30:
            return 3
        elif self.referrals > 30:
            return 4
        else:
            return 0

# NFT token comes with the order as a reward on-chain
class OrderToken(BaseTable):
    __tablename__ = 'order_tokens'

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False) # 0 -5000
    web3_name: Mapped[str] = mapped_column(String(255), nullable=True) # 
    owner: Mapped[str] = mapped_column(String(255), nullable=True) 
    on_chain: Mapped[bool] = mapped_column(Boolean, nullable=True)
    order_id: Mapped[str] = mapped_column( 
        String(255), ForeignKey('orders.id'),nullable=True)
    order: Mapped["Order"] = relationship(
        back_populates="order_token"
    )


class OrderItem(BaseTable):
    order_item_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(
        String(255), ForeignKey('orders.id'), nullable=False)
    product_id: Mapped[str] = mapped_column(
        String(255), ForeignKey('products.id'), nullable=False)
    price: Mapped[Decimal] = mapped_column(DECIMAL(20, 9), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    product: Mapped["Product"] = relationship()


class Order(BaseTable):
    __tablename__ = 'orders'

    id: Mapped[str] = mapped_column(
        String(255), primary_key=True, nullable=False)
    wallet_id: Mapped[str] = mapped_column(
        String(255), ForeignKey('users.id'), nullable=False)
    order_type: Mapped[str] = mapped_column( # normal, nft, referred
        String(255), nullable=False) 
    price: Mapped[Decimal] = mapped_column(DECIMAL(20, 9), nullable=False)
    currency: Mapped[str] = mapped_column(String(255), default='USD')
    shipping_fee: Mapped[Decimal] = mapped_column(DECIMAL(20, 9), nullable=False)
    referral_code: Mapped[str] = mapped_column(
        String(64), index=True, nullable=True) 
    nft_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=None, nullable=True)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=None, nullable=True)
    addr_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=True)
    order_token: Mapped["OrderToken"] = relationship()
    order_items: Mapped[List["OrderItem"]] = relationship()
    shipping_address: Mapped["ShippingAddress"] = relationship(
        back_populates="order")
    payment: Mapped["Payment"] = relationship(
        back_populates="order")
    shipping_track: Mapped[List["ShippingTrack"]] = relationship(
        back_populates="order")


class ShippingAddress(BaseTable):
    __tablename__ = 'shipping_addresses'

    id: Mapped[str] = mapped_column(
        ForeignKey("orders.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=True)
    phone_number: Mapped[str] = mapped_column(String(50), nullable=True)
    address_line_1: Mapped[str] = mapped_column(String(100), nullable=True)
    address_line_2: Mapped[str] = mapped_column(String(100), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str] = mapped_column(String(100), nullable=True)
    pcc: Mapped[str] = mapped_column(String(100), nullable=True)
    order: Mapped["Order"] = relationship(back_populates="shipping_address")


# create shipping track for confirmed orders only
class ShippingTrack(BaseTable):
    __tablename__ = 'shipping_tracks'

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"))
    seq: Mapped[int] = mapped_column(Integer) # 0,1,2,3
    carrier: Mapped[str] = mapped_column(String(50), nullable=True)
    tracking_no: Mapped[str] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=True)
    comments: Mapped[str] = mapped_column(String(200), nullable=True)
    order: Mapped["Order"] = relationship(back_populates="shipping_track")


class Payment(BaseTable):
    __tablename__ = 'payments'

    id: Mapped[str] = mapped_column(
        String(255), primary_key=True, nullable=False)  # trx_hash
    order_id: Mapped[str] = mapped_column(
        String(255), ForeignKey('orders.id'), nullable=False)
    from_address: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    to_address: Mapped[str] = mapped_column(
        String(255), nullable=True)
    value: Mapped[int] = mapped_column(BigInteger, nullable=True)
    amount = mapped_column(DECIMAL(20, 9))
    currency = mapped_column(String(30), nullable=True)
    created_at = mapped_column(DateTime, index=True)
    transferred_at = mapped_column(DateTime, index=True)
    success = mapped_column(Boolean)
    status = mapped_column(String(30), nullable=True)
    order: Mapped["Order"] = relationship(
        back_populates="payment")


class CommunityNft(BaseTable):
    # user uses community nfts to get a discount
    __tablename__ = 'community_nfts'

    id: Mapped[str] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    nft_address: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False)
    nft_collection: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False)
    chain: Mapped[str] = mapped_column(String(50))
    community: Mapped[str] = mapped_column(String(50))


class Payback(BaseTable):
    __tablename__ = 'paybacks'

    id: Mapped[str] = mapped_column(
        String(255), primary_key=True, nullable=False)  # trx_hash
    wallet_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"))
    from_address: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    to_address: Mapped[str] = mapped_column(
        String(255), nullable=True)
    value: Mapped[int] = mapped_column(BigInteger, nullable=True)
    amount = mapped_column(DECIMAL(20, 9))
    currency = mapped_column(String(30), nullable=True)
    created_at = mapped_column(DateTime, index=True)
    status = mapped_column(String(30), nullable=True)



class Referral(BaseTable):
    
    __tablename__ = "referrals"

    owner: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), 
        primary_key=True, nullable=True) 
    referral_code: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False)


class ReferralRelationship(BaseTable):
    __tablename__ = 'referral_relationships'

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    referee: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), nullable=False)
    referrer: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), nullable=False)
    referee_wallet: Mapped["Wallet"] = relationship()
    referrer_wallet: Mapped["Wallet"] = relationship()


class Snapshot(BaseTable):
    __tablename__ = 'balance_snapshots'

    id: Mapped[str] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    wallet_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False
    )
    points: Mapped[int] = mapped_column(
        Integer, nullable=False)
    snapped_at = mapped_column(DateTime, nullable=False)


class Ranking(BaseTable):
    __tablename__ = 'rankings'

    wallet_id: Mapped[str] = mapped_column(
        String(255), primary_key=True, nullable=False)
    points: Mapped[int] = mapped_column(
        Integer, nullable=False)
    ranking: Mapped[int] = mapped_column(
        Integer, nullable=False)



class PromoteReferral(BaseTable):    
    __tablename__ = "promote_referrals"

    owner: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), 
        primary_key=True, nullable=True) 
    referral_code: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False)


class PromoteReferralRelation(BaseTable):
    __tablename__ = 'promote_referral_relationships'

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    referee: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), nullable=False)
    referrer: Mapped[str] = mapped_column(
        String(255), ForeignKey("wallets.id"), nullable=False)
    referee_wallet: Mapped["Wallet"] = relationship()
    referrer_wallet: Mapped["Wallet"] = relationship()
