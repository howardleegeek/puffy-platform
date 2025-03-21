import logging 
from typing import List, Optional

from typing_extensions import Annotated
from sqlalchemy.orm import Session
from fastapi import Depends 
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import app.models as models
import app.schemas as schemas 
from app.db.base import get_db
from app.db.err import *


logger = logging.getLogger(__name__)


class Wallet:

    def __init__(self, db: Session):
        
        self.db = db

    def get_wallets(self, **kwargs) -> List[models.Wallet]:
        logger.info("get wallets by condition %s", kwargs)
        return self.db.scalars(
            select(models.Wallet)
                .options(joinedload(models.Wallet.balance, innerjoin=True))
                .options(joinedload(models.Wallet.referral))
                .options(joinedload(models.Wallet.records))
                .filter_by(**kwargs)
        ).unique().all()

    def get_wallet(self, **kwargs) -> Optional[models.Wallet]:
        result = self.get_wallets(**kwargs)
        if result:
            return result[0]
        return None

    def create_or_get_wallet(self, address: str) -> models.Wallet:
        try:
            wallet = self.get_wallet(address=address)
            if wallet:
                return wallet
            address_hex = None
            logger.info("create wallet with address %s", address)
            wallet = models.Wallet(
                id=str(uuid.uuid4()),
                address=address,
                address_hex=address_hex,
                created_at=datetime.now())
            balance = models.Balance(
                points=0,
                referrals=0,
                indirect_referrals=0,
                usd=0,
                total_usd=0,
            )
            wallet.balance = balance
            self.db.add(wallet)
            self.db.commit()
            self.db.refresh(wallet)
            return wallet
        except IntegrityError as err:
            self.db.rollback()
            logger.error("create wallet failed %s %s", address, err)
            return self.get_wallet(address=address)
    
    def update_wallet(self, wallet_id: str, **kwargs):
        wallet = self.get_wallet(id=wallet_id)
        if wallet is None:
            raise RecordNotFoundError(f"wallet {wallet_id} not found")
        for k, v in kwargs.items():
            if k in ["email", "twitter", "ton_address", "ton_address_hex"]:
                setattr(wallet, k, v)
            else:
                raise FieldNotFoundError(f"field {k} in wallet not found")
        self.commit()
    
    def commit(self):
        self.db.commit()
    
    def get_community_nft(self, **kwargs) -> Optional[models.CommunityNft]:
        return self.db.scalars(
            select(models.CommunityNft)
                .options(joinedload(models.CommunityNft.community, innerjoin=True))
                .filter_by(**kwargs)
        ).unique().one_or_none()

    def get_community_nfts(self, wallet_id: str) -> List[models.CommunityNft]:
        return self.db.scalars(
            select(models.CommunityNft)
            .options(joinedload(models.CommunityNft.community, innerjoin=True))
            .filter_by(wallet_id=wallet_id)
        ).unique().all()

    def save_community_nft(self, nft: models.CommunityNft):
        nft_record = self.db.scalars(
            select(models.CommunityNft)
            .filter_by(wallet_id=nft.wallet_id, nft_address=nft.nft_address)
        ).first()
        if nft_record:
            return
        self.db.add(nft)
        self.db.commit()


def get_wallet_repo(db: Session = Depends(get_db)):
    return Wallet(db)


WalletRepoDep = Annotated[Wallet, Depends(get_wallet_repo)]

