import logging 
from typing import Optional, List

from typing_extensions import Annotated
from fastapi import Depends

from app.db.wallet import Wallet as WalletRepo, WalletRepoDep
from app.db.community import Community as CommunityRepo, CommunityRepoDep
import app.schemas as schemas


logger = logging.getLogger(__name__)


class Wallet:

    def __init__(self, 
        repo: WalletRepo,
        community_repo: CommunityRepo):
        self.repo = repo
        self.community_repo = community_repo

    def create_or_get_wallet(self, address: str) -> Optional[schemas.Wallet]:
        wallet_db = self.repo.create_or_get_wallet(address)
        if wallet_db is None:
            return None
        return schemas.Wallet.model_validate(wallet_db)
    
    def get_wallet(self, **kwargs) -> Optional[schemas.Wallet]:
        wallet_db = self.repo.get_wallet(**kwargs)
        if wallet_db is None:
            return None
        return schemas.Wallet.model_validate(wallet_db)

    def update_wallet(self, wallet_id: str, **kwargs):
        self.repo.update_wallet(wallet_id=wallet_id, **kwargs)

    def get_community_nfts(self, wallet_id: str) -> List[schemas.CommunityNft]:
        nfts = self.repo.get_community_nfts(wallet_id)
        print("abc %s", nfts[0])
        for i in nfts:
            logger.info(i)
        return [schemas.CommunityNft.model_validate(nft) for nft in nfts]

    def save_community_nft(self, wallet_id: str, nft: schemas.CommunityNft):
        nft.wallet_id = wallet_id
        nft_db = models.CommunityNft(**nft.dict())
        self.repo.save_community_nft(nft_db)

    def save_community_nfts(self, wallet_id: str, nfts: List[schemas.CommunityNft]):
        communities = self.community_repo.get_communities()
        db_nfts = self.repo.get_community_nfts(wallet_id)
        db_nft_addresses = [i.nft_address for i in db_nfts]
        collections = [i.collection_address for i in communities]
        for nft in nfts:
            # only save those 1, not in current wallet, 2, in community list
            if nft.nft_address in db_nft_addresses:
                logger.debug("nft already saved %s", nft.nft_address)
                continue
            if nft.collection_address not in collections:
                logger.debug("nft not in community list %s", nft.collection_address)
                continue
            logger.info("saving nft %s", nft.nft_address)
            self.save_community_nft(wallet_id, nft)


def get_wallet_service(
    repo: WalletRepoDep,
    community_repo: CommunityRepoDep):
    return Wallet(repo, community_repo)


WalletServiceDep = Annotated[Wallet, Depends(get_wallet_service)]

