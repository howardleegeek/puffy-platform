import uuid
import logging 
import datetime
from typing import List, Optional
from typing_extensions import Annotated

from sqlalchemy.orm import Session
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import app.models as models
import app.schemas as schemas 
from app.db.err import *
from app.db.base import get_db


logger = logging.getLogger(__name__)


class Nft:

    def __init__(self, db: Session):
        self.db = db

    def get_nft(self, **kwargs) -> Optional[models.RewardNft]:
        query = select(models.RewardNft).options(
            joinedload(models.RewardNft.user),
            joinedload(models.RewardNft.payment)
        )
        for key, value in kwargs.items():
            query = query.where(getattr(models.RewardNft, key) == value)
        return self.db.execute(query).scalars().first()

    def create_nft(self, nft: schemas.RewardNft):
        try:
            db_nft = models.RewardNft(**nft.dict())
            self.db.add(db_nft)
            self.db.commit()
            self.db.refresh(db_nft)
            return db_nft
        except Exception as err:
            logger.info("create nft failed %s", err)
            return None

    def get_campaign(self, **kwargs) -> Optional[models.Campaign]:
        query = select(models.Campaign).filter_by(**kwargs)
        return self.db.execute(query).scalars().first()
    

def get_nft_repo(db: Session = Depends(get_db)):
    return Nft(db)


NftRepoDep = Annotated[Nft, Depends(get_nft_repo)]
