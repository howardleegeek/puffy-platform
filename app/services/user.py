import datetime
import logging 
import decimal
from typing import List, Optional
from typing_extensions import Annotated
from fastapi import Depends

from app.db import UserRepoDep, NftRepoDep, CacheDbDep
from app.db.cache import CacheDb
from app.db.user import User as UserRepo
import app.schemas as schemas 
from app.models.enums import UserType
from app.services.error import *
import uuid 


logger = logging.getLogger(__name__)


class UserService:

    def __init__(self,
        repo: UserRepo,
        cache_db: CacheDb
    ):
        self.repository = repo
        self.cache_db = cache_db

    def get_user(self, **kwargs) -> Optional[schemas.User]:
        user_db = self.repository.get_user(**kwargs)
        if user_db:
            return schemas.User.model_validate(user_db)

    def create_user(self, user: schemas.User):
        logger.info("create user %s", user)
        # verify community and nft
        user.id = str(uuid.uuid4())
        user.user_type = UserType.NOMAD
        user.created_at = datetime.datetime.now()
        self.repository.create_user(user)

    def update_user(self, user_id: str, **kwargs):
        user_db = self.repository.get_user(id=user_id)
        for field, value in kwargs.items():
            if hasattr(user_db, field):
                setattr(user_db, field, value)
        self.repository.db.commit()
            
    def is_eligible(self, user: schemas.User, campaign_id: int) -> bool:
        return (self.repository.get_uphone_owner(twitter=user.twitter_name)
                or self.repository.get_uphone_owner(ton_address_b64=user.ton_address))


def get_user_service(
    u_repo: UserRepoDep,
    cache_db: CacheDbDep
):
    return UserService(u_repo, cache_db)


UserServiceDep = Annotated[
    UserService, Depends(get_user_service)]

   
