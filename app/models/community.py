from app.models.base import BaseTable
from sqlalchemy import Boolean, ForeignKey, Integer, BigInteger, String, DateTime, Enum
from sqlalchemy.types import DECIMAL
import datetime
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from typing import List, Optional, Tuple
import hashlib
from decimal import Decimal


class Community(BaseTable):
    __tablename__ = 'communities'

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    collection_address: Mapped[str] = mapped_column(String(255))
    chain: Mapped[str] = mapped_column(String(255))
    nfts = relationship("CommunityNft", back_populates="community")


