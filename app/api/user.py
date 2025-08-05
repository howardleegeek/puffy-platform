from typing import Union, Optional, List
import logging

from typing_extensions import Annotated
from fastapi import APIRouter
from fastapi import FastAPI, Depends, Request, HTTPException, WebSocket
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.error import UserError, ServerError
from app.utils import SuccessResp, SettingsDep
from app.plib import oauth
from app.ext_service import *
from app.services import * 
import app.schemas as schemas
from app.db import *


router = APIRouter(
    prefix="/user",
    tags=["user"]
)


logger = logging.getLogger(__name__)


security = HTTPBearer()


def get_user(
    token: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    token_service: TokenServiceDep
) -> schemas.User:
    user_data = token_service.parse_token(token.credentials)
    if user_data is None:
        raise HTTPException(
            status_code=401, detail="Missing authentication credentials")
    return user_data


UserAuthDep = Annotated[schemas.User, Depends(get_user)]


class TwitterOauth(BaseModel):
    auth_code: str
    redirect_url: str

class TokenResp(BaseModel):
    token: str


@router.post("/user/twitter-oauth")
def user_twitter_oauth(
    req: TwitterOauth,
    user_service: UserServiceDep,
    token_service: TokenServiceDep,
    settings: SettingsDep
) -> TokenResp:
    oauth_result = oauth.twitter_oauth(
        settings.twitter_id,
        settings.twitter_secret,
        req.auth_code,
        req.redirect_url
    )
    if oauth_result is None:
        logger.info("oauth failed")
        raise UserError.OAUTH_FAILED.http()
    user = user_service.get_user(twitter_id=oauth_result.user_id)
    if user:
        return TokenResp(
            token=token_service.gen_token(schemas.User(id=user.id)))
    user = user_service.create_user(schemas.User(
        twitter_id=oauth_result.user_id,
        twitter_name=oauth_result.user_name,
        twitter_icon_url=oauth_result.user_icon_url))
    return TokenResp(
            token=token_service.gen_token(schemas.User(id=user.id)))


@router.get("/user/info")
def get_user_info(
    user: UserAuthDep,
    user_service: UserServiceDep
) -> schemas.User:
    user_data = user_service.get_user(id=user.id)
    if user_data is None:
        logger.info("user not found %s", user.id)
        raise UserError.USER_NOT_FOUND.http()
    return user_data


class UpdateWallet(BaseModel):
    wallet_address: str


@router.post("/user/update-ton-wallet")
def update_ton_wallet(
    req: UpdateWallet,
    user: UserAuthDep,
    user_service: UserServiceDep
) -> SuccessResp:
    try:
        user_service.update_user(user.id, ton_wallet_address=req.wallet_address)
    except Exception as err:
        logger.error("update wallet failed %s", err)
        raise ServerError.DB_ERROR.http()
    

@router.post("/user/update-sol-wallet")
def update_sol_wallet(
    req: UpdateWallet,
    user: UserAuthDep,
    user_service: UserServiceDep
) -> SuccessResp:
    try:
        user_service.update_user(user.id, sol_wallet_address=req.wallet_address)
    except Exception as err:
        logger.error("update wallet failed %s", err)
        raise ServerError.DB_ERROR.http()


@router.get("/campaigns/{campaign_id}")
def get_campaign(
    campaign_id: int,
    nft_service: NftServiceDep
) -> schemas.Campaign:
    try:
        campaign_data = nft_service.get_campaign(campaign_id)
        collection_meta = get_collection_meta(campaign_data.collection_meta_id)
        campaign_data.nft_name = collection_meta.name
        campaign_data.nft_symbol = collection_meta.symbol
        campaign_data.nft_description = collection_meta.description
        campaign_data.nft_collection_id = collection_meta.collection_id
        campaign_data.nft_merkletree_id = collection_meta.merkletree_id
        campaign_data.nft_image_url = collection_meta.image_url
        campaign_data.nft_collection_image_url = collection_meta.collection_image_url
        campaign_data.nft_video_url = collection_meta.video_url
        campaign_data.nft_on_chain_image_url = collection_meta.on_chain_image_url
        campaign_data.nft_gas_fee = collection_meta.gas_fee
        return campaign_data
    except Exception:
        raise UserError.INVALID_CAMPAIGN.http()


@router.get("/nfts/{campaign}/{nft_name}")
def create_nft_order(
    campaign_id: int,
    nft_name: str,
    user: UserAuthDep,
    nft_service: NftServiceDep,
    user_service: UserServiceDep
) -> schemas.RewardNft:
    if not user_service.is_eligible(user, campaign_id):
        logger.info("user is not eligible to create mint order %s", user)
        raise UserError.USER_NOT_ELIGIBLE.http()
    nft_data = nft_service.get_nft(user_id=user.id, campaign_id=campaign_id)
    try:
        return order_service.create_order(user.id, "id")
    except Exception as err:
        logger.error("create order failed %s", err)
        raise UserError.INVALID_REQUEST.http()

class EligibleResp(BaseModel):
    is_eligible: bool


@router.get("/campaigns/{campaign}/check-eligible")
def check_eligible(
    user: UserAuthDep,
    campaign: str,
    user_service: UserServiceDep
) -> EligibleResp:
    is_eligible = user_service.is_eligible(user=user.id, campaign_id=campaign_id)
class PayReq(BaseModel):
    transaction_id: str


@router.post("/users/{nft_id}")
def pay_order(
    order_id: str,
    req: PayReq,
    wallet: WalletAuthDep,
    order_service: OrderServiceDep
) -> SuccessResp:
    # for sol payment with usdc, pay order creates a payment record with transaction_id
    # later will be updated by background job
    try:
        order_service.create_payment(
            wallet_id=wallet.id,
            order_id=order_id,
            transaction_id=req.transaction_id
        )
        return SuccessResp()
    except Exception as err:
        logger.error("create payment failed %s", err)
        raise UserError.INVALID_REQUEST.http()


def get_collection_meta(collection_meta_id: int,
                        settings: SettingsDep) -> schemas.NftCollectionMeta:
    return local_api.get_collection_meta(
        settings.nft_api_token,
        settings.nft_api_url,
        collection_meta_id
    )
