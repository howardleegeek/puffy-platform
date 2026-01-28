import logging 
from typing import Optional, List

from typing_extensions import Annotated
from fastapi import Depends

from app.db.user import User as UserRepo, UserRepoDep
from app.db.community import Community as CommunityRepo, CommunityRepoDep
import app.schemas as schemas
import app.models as models


logger = logging.getLogger(__name__)


class User:

    def __init__(self, 
        repo: UserRepo,
        community_repo: CommunityRepo):
        self.repo = repo
        self.community_repo = community_repo

    def create_or_get_user(self, address: str) -> Optional[schemas.User]:
        user_db = self.repo.create_or_get_user(address)
        if user_db is None:
            return None
        return schemas.User.model_validate(user_db)
    
    def get_user(self, **kwargs) -> Optional[schemas.User]:
        user_db = self.repo.get_user(**kwargs)
        if user_db is None:
            return None
        return schemas.User.model_validate(user_db)

    def update_user(self, user_id: str, **kwargs):
        self.repo.update_user(user_id=user_id, **kwargs)

    def get_eligible_products(self, user_id: str, products: List[schemas.Product]) -> List[schemas.Product]:
        user_data = self.get_user(id=user_id)
        if user_data is None:
            return products
        # Create a set for faster lookups
        eligible_ids = {nft.product_id for nft in user_data.promote_nfts}
        for p in products:
            p.eligible_for_user = p.id in eligible_ids
        return products


def get_user_service(
    repo: UserRepoDep,
    community_repo: CommunityRepoDep):
    return User(repo, community_repo)


UserServiceDep = Annotated[User, Depends(get_user_service)]
