import datetime
import logging 
import os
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
from app.plib.utils import sha256



logger = logging.getLogger(__name__)


class NftService:

    def __init__(self, nft_repo: NftRepoDep):
        self.nft_repo = nft_repo

    def get_nft(self, **kwargs) -> Optional[schemas.RewardNft]:
        db_nft = self.nft_repo.get_nft(**kwargs)
        if not db_nft:
            return None
        return schemas.RewardNft.from_orm(db_nft)

    def create_nft(self, nft: schemas.RewardNft) -> Optional[schemas.RewardNft]:
        db_nft = self.nft_repo.create_nft(nft)
        if not db_nft:
            return None
        return schemas.RewardNft.from_orm(db_nft)

    def get_campaign(self, campaign: str) -> schemas.Campaign:
        return self.nft_repo.get_campaign(campaign)

    def gen_meta_file(self, user_id: str,
                      name: str, 
                      campaign_data: schemas.Campaign,
                      meta_dir: str
        ) -> str:
        content = f"""{{
        "name": "{name}",
        "symbol": "{campaign_data.nft_symbol}",
        "description": "{campaign_data.nft_description}",
        "image": "{campaign_data.nft_on_chain_image_url}",
        "attributes": [
            {{
                "trait_type": "Edition",
                "value": "{campaign_data.edition}"
            }}
        ]
        }}"""
        fname = sha256(f"{user_id}.{name}")
        try:
            if os.path.exists(meta_dir + fname):
                return campaign_data.nft_meta_url + fname
            with open(meta_dir + fname, "w", encoding="utf-8") as f:
                f.write(content)
            return campaign_data.nft_meta_url + fname
        except Exception as err:
            logger.error("gen nft meta failed: %s", err)
            return None


def get_nft_service(
    repo: NftRepoDep,
):
    return NftService(repo)


NftServiceDep = Annotated[NftService, Depends(get_nft_service)]

   
