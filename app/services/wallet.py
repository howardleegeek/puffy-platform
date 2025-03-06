import logging 
from typing import Optional, List

from typing_extensions import Annotated
from fastapi import Depends

from app.db.wallet import Wallet as WalletRepo, get_wallet_repo
import app.schemas as schemas


logger = logging.getLogger()


class Wallet:

    def __init__(self, repo: WalletRepo = Depends(get_wallet_repo)):
        self.repo = repo

    def create_or_get_wallet(self, address: str) -> Optional[schemas.Wallet]:
        wallet_db = self.repo.create_or_get_wallet(address)
        if wallet_db is None:
            return None
        return schemas.Wallet.model_validate(wallet_db)
    
    def get_wallet(self, address: str) -> Optional[schemas.Wallet]:
        wallet_db = self.repo.get_wallet(address)
        if wallet_db is None:
            return None
        return schemas.Wallet.model_validate(wallet_db)

    def update_wallet(self, wallet_id: str, **kwargs):
        self.repo.update_wallet(wallet_id=wallet_id, **kwargs)

    def get_community_nfts(self, wallet_id: str) -> List[schemas.CommunityNft]:
        nfts = self.repo.get_community_nfts(wallet_id)
        return [schemas.CommunityNft.model_validate(nft) for nft in nfts]

    def save_community_nft(self, wallet_id: str, nft: schemas.CommunityNft):
        nft.wallet_id = wallet_id
        nft_db = models.CommunityNft[**nft.dict()]
        self.repo.save_community_nft(nft_db)
 
def get_wallet_service(repo: WalletRepo = Depends(get_wallet_repo)):
    return Wallet(repo)


WalletServiceDep = Annotated[Wallet, Depends(get_wallet_service)]

       
