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


class User:

    def __init__(self, db: Session):
        self.db = db

    def get_user(self, **kwargs) -> Optional[models.User]:
        query = select(models.User).options(
            joinedload(models.User.balance),
            joinedload(models.User.reward_records),
            joinedload(models.User.reward_nfts)
        )
        for key, value in kwargs.items():
            query = query.where(getattr(models.User, key) == value)
        return self.db.execute(query).scalars().first()

    def create_user(self, user: schemas.User):
        db_user = models.User(**user.dict())
        self.db.add(db_user)
        self.db.commit()
        self.db.refresh(db_user)
        return db_user

    def get_uphone_owner(self, **kwargs) -> List[models.UphoneOwner]:
        query = select(models.UphoneOwner)
        for key, value in kwargs.items():
            query = query.where(getattr(models.UphoneOwner, key) == value)
        return list(self.db.execute(query).scalars().all())
    
    def create_reward_record(self, reward_record: schemas.RewardRecord):
        db_record = models.RewardRecord(**reward_record.dict())
        self.db.add(db_record)
        self.db.commit()
        self.db.refresh(db_record)
        return db_record

def get_user_repo(db: Session = Depends(get_db)):
    return User(db)


UserRepoDep = Annotated[User, Depends(get_user_repo)]
