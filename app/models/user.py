from app.models.base import BaseTable
from sqlalchemy import Boolean, ForeignKey, Integer, String, DateTime, Enum
from sqlalchemy.types import DECIMAL
import datetime
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from decimal import Decimal
from app.models.enums import UserType
from typing import List


class User(BaseTable):
    __tablename__ = 'user'

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    twitter_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    twitter_name: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    twitter_username: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    twitter_icon_url: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=True)
    ton_address: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    ton_address_hex: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    sol_address: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    user_type: Mapped[UserType] = mapped_column(Enum(UserType), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime)
    balance: Mapped["Balance"] = relationship()
    reward_nfts: Mapped[List["RewardNft"]] = relationship() 
    reward_records: Mapped[List["RewardRecord"]] = relationship()


class UphoneOwner(BaseTable):
    __tablename__ = 'uphone_owner'

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    ton_address_hex: Mapped[str] = mapped_column(String(255), index=True)
    ton_address_b64: Mapped[str] = mapped_column(String(255), index=True)
    twitter:  Mapped[str] = mapped_column(
        String(255), index=True, nullable=True)
    founder_token = mapped_column(Integer)
    friend_token = mapped_column(Integer)
    upoints = mapped_column(Integer)


class Balance(BaseTable):
    __tablename__ = 'balance'

    id: Mapped[str] = mapped_column(
        ForeignKey("user.id"), primary_key=True)
    pearls = mapped_column(Integer, nullable=False)
    score = mapped_column(Integer, nullable=False)
    updated_at = mapped_column(DateTime, nullable=True)


class RewardRecord(BaseTable):
    __tablename__ = 'reward_record'
    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("user.id"))
    event: Mapped[str] = mapped_column(String(255))
    score = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime)


