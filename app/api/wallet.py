from enum import Enum
from typing import Union, Optional, List
import logging
import json
import asyncio

from typing_extensions import Annotated
from contextlib import contextmanager
from fastapi import APIRouter
from fastapi import FastAPI, Depends, Request, HTTPException, WebSocket
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.error import UserError, ServerError
from app.utils import SuccessResp, SettingsDep, TgServiceDep, SolDep, TonDep
from app.plib import *
from app.ext_service import *
from app.services import * 
import app.schemas as schemas
from app.db import *


router = APIRouter(
    prefix="/wallet",
    tags=["Wallet"]
)


logger = logging.getLogger(__name__)


security = HTTPBearer()


def get_wallet(
    token: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    token_service: TokenServiceDep
) -> schemas.Wallet:
    wallet_info = token_service.parse_token(token.credentials)
    if wallet_info is None:
        raise HTTPException(
            status_code=401, detail="Missing authentication credentials")
    return wallet_info


WalletAuthDep = Annotated[schemas.Wallet, Depends(get_wallet)]


@router.get("/sign-in")
def sign_in_wallet(cache_db: CacheDbDep) -> schemas.SessionInfo:
    # Generate a random message
    message = gen_random_hex_str(20)
    # Store the message and wallet address for later verification
    session_data = schemas.SessionData(message=message)
    session_id = cache_db.new_session(session_data)
    logger.info("sign in wallet returns msg: %s, session: %s",
                message, session_id)
    return schemas.SessionInfo(session_id=session_id, message=message)


class WalletVerify(BaseModel):
    session_id: str
    address: str
    signature: str


class TokenResp(BaseModel):
    token: str


@router.post("/verify")
def verify_wallet(
    req: WalletVerify,
    cache_db: CacheDbDep,
    sol: SolDep,
    wallet_service: WalletServiceDep,
    token_service: TokenServiceDep
) -> TokenResp:
    session_data = cache_db.get_session(req.session_id)
    if not session_data:
        logger.info("session id not found %s", req.session_id)
        raise UserError.INVALID_SESSION.http()

    message = session_data.message
    if not message:
        logger.info("session data not found %s", req.session_id)
        raise UserError.INVALID_SESSION.http()

    result = sol.verify(
        bytes(message, "utf-8"),
        req.signature,
        req.address
        )
    if not result:
        logger.info("invalid signature %s", req.address)
        raise UserError.INVALID_SIGNATURE.http()

    wallet = wallet_service.create_or_get_wallet(req.address)
    token = token_service.gen_token(wallet)
    logger.debug("token generated %s", token)
    return TokenResp(token=token)


@router.get("/ton-sign-in")
def sign_in_ton_wallet(
    wallet: WalletAuthDep,
    cachd_db: CacheDbDep
) -> schemas.SessionInfo:
    # Generate a random message
    message = gen_payload(600)
    session_data = schemas.SessionData(message=message)
    session_id = cache_db.new_session(session_data)
    logger.info("sign in wallet returns msg: %s, session: %s",
                message, session_id)
    return schemas.SessionInfo(session_id=session_id, message=message)


class TonWalletVerify(BaseModel):
    session_id: str
    proof: Proof


@router.post("/ton-verify")
def verify_ton_wallet(
    wallet: WalletAuthDep,
    verify: TonWalletVerify,
    wallet_service: WalletServiceDep,
    cache_db: CacheDbDep,
    ton: TonDep
) -> SuccessResp:
    # if ton-verify success, update my wallet with ton wallet address
    session_data = cache_db.get_session(verify.session_id)
    if not session_data:
        logger.info("session id not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    message = session_data.message
    if not message:
        logger.info("session data not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    result = ton.verify_proof(verify.proof, message,
                          settings.domain, settings.network)
    if result is False:
        logger.info("invalid signature %s", verify.proof)
        raise UserError.INVALID_SIGNATURE.http()

    ton_address = verify.proof.wallet_address_base64
    try:
        wallet_info = wallet_service.get_wallet(id=wallet.id)
        if wallet_info is None:
            logger.info("wallet authorization failed %s", wallet.id)
            raise UserError.INVALID_REQUEST.http()
        wallet_service.update_wallet(
            wallet_id=wallet.id,
            ton_address=ton_address)
        return SuccessResp()
    except Exception as err:
        logger.error("update wallet failed %s %s", wallet.id, err)
        raise ServerError.DB_ERROR.http()


class UpdateWalletInfo(BaseModel):
    email: str

@router.put("/info")
def update_wallet_info(
    req: UpdateWalletInfo,
    wallet: WalletAuthDep,
    wallet_service: WalletServiceDep,
) -> SuccessResp:
    wallet_db = wallet_repo.get_wallet(id=wallet.id)
    if wallet_db is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address)
        raise UserError.INVALID_REQUEST.http()
    wallet_service.update_wallet(
        wallet_id=wallet.id,
        email=req.email
    )
    return SuccessResp()


@router.get("/info")
def get_wallet_info(
    wallet: WalletAuthDep,
    wallet_service: WalletServiceDep
) -> schemas.Wallet:
    wallet_info = wallet_service.get_wallet(id=wallet.id)
    if wallet_info is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address)
        raise UserError.INVALID_REQUEST.http()
    return wallet_info


@router.get("/nfts")
def get_community_nfts(
    wallet: WalletAuthDep,
    wallet_service: WalletServiceDep,
    refresh: Optional[str] = None
) -> List[schemas.CommunityNft]:
    # when refresh, crawls nft from wallet and save to db
    if refresh:
        nfts = sol_service.crawl_nft(wallet_id=wallet.address)
        for nft in nfts:
            if nft.community not in [""]:
                continue
            nft.chain = "sol"
            wallet_service.save_community_nft(wallet_id=wallet.id, nft=nft)
    return wallet_service.get_community_nfts(wallet_id=wallet.id)


@router.get("/ton-nfts")
def get_community_ton_nfts(
    wallet: WalletAuthDep,
    wallet_service: WalletServiceDep,
    refresh: Optional[str] = None
) -> List[schemas.CommunityNft]:
    # when refresh, crawls nft from wallet and save to db
    if refresh:
        nfts = ton_service.crawl_nft(wallet_id=wallet.ton_address)
        for nft in nfts:
            if nft.community not in [""]:
                continue
            nft.chain = "ton"
            wallet_service.save_community_nft(wallet_id=wallet.id, nft=nft)
    return wallet_service.get_community_nfts(wallet_id=wallet.id)


@router.get("/orders")
def get_orders(
    wallet: WalletAuthDep,
    order_service: OrderServiceDep
) -> List[schemas.Order]:
    return order_service.get_orders(wallet_id=wallet.id)
    

@router.post("/orders")
def create_order(
    req: schemas.Order,
    wallet: WalletAuthDep,
    order_service: OrderServiceDep
) -> List[schemas.Order]:
    logger.info("create order %s", req)
    req.wallet_id = wallet.id
    return order_service.create_order(req)


@router.put("/orders/{order_id}")
def update_order_shipping_address(
    order_id: str,
    req: schemas.ShippingAddress,
    wallet: WalletAuthDep,
    order_service: OrderServiceDep
) -> SuccessResp:
    order_service.update_order_shipping_address(
        order_id=order_id,
        address=req
    )
    return SuccessResp()

"""
@router.get("/promote/referral")
def get_promote_referral(
    wallet: WalletAuthDep,
    db: DbDep
) -> schemas.Referral:
    # TODO: generate referral for distributor
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address)
        raise UserError.INVALID_REQUEST.http()
    # if referral code not found, create it
    if wallet_db.referral is None:
        logger.info("referral code not found, create it: %s", wallet_db.id)
        referral = models.Referral(
            owner = wallet_db.id,
            referral_code = str(uuid.uuid4()))
        wallet_db.referral = referral
        db.commit()
    else:
        referral = wallet_db.referral
    return schemas.Referral.model_validate(referral)


class UsePromoteReferral(BaseModel):
    referral_code: str


@router.post("/promote/referral")
def set_promote_referral(
    req: UsePromoteReferral,
    wallet: WalletAuthDep,
    db: DbDep
) -> SuccessResp:
    # check if wallet address is valid 
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address)
        raise UserError.INVALID_REQUEST.http()
    # check if referral code is valid
    referral_db = crud.get_referral(
        db=db, referral_code=req.referral_code)
    if referral_db is None:
        logger.info("referral code not found: %s", req.referral_code)
        raise UserError.INVALID_REF_CODE.http()
    if referral_db.owner == wallet_db.id:
        logger.info("can not use your own referral %s", req.referral_code)
        raise UserError.INVALID_REF_CODE.http()
    p_ref_db = crud.get_promote_referral_relation(db=db, referee=wallet_db.id)
    if p_ref_db is not None:
        logger.info("already used refferal code %s", wallet.id)
        raise UserError.DOUBLE_REF.http()
    crud.create_promote_referral_relation(
        db, wallet_db.id, referral_db.owner
    )
    crud.create_reward_record(
        db=db, event=schemas.Event.PROMOTE_REFERRAL, wallet=referral_db.owner)
    return SuccessResp()


class TwitterOauth(BaseModel):
    auth_code: str


@router.post("/twitter-oauth")
def twitter_oauth(
    req: TwitterOauth,
    wallet: WalletAuthDep,
    db: DbDep,
    settings: SettingsDep
) -> SuccessResp:
    twitter_id = oauth.twitter_oauth(
        settings.twitter_id,
        settings.twitter_secret,
        req.auth_code,
        settings.twitter_redirect_url
    )
    if twitter_id is None:
        logger.info("oauth failed")
        raise UserError.INVALID_REQUEST.http()
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address)
        raise UserError.WALLET_NOT_FOUND.http()
    try:
        wallet_db.twitter = twitter_id
        crud.create_reward_record(db=db, event=schemas.Event.TWITTER_AUTH, wallet=wallet_db.id)
        db.commit()
        return SuccessResp()
    except Exception as err:
        logger.error("update twitter for wallet %s failed", wallet_db.id)
        raise ServerError.DB_ERROR.http()


class PromoteReq(BaseModel):
    event: str

@router.post("/promote-action")
def promote_action(
    req: PromoteReq,
    wallet: WalletAuthDep,
    db: DbDep,
) -> SuccessResp:
    logger.info("promote action complete %s %s", wallet.id, req.event) 
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address)
        raise UserError.WALLET_NOT_FOUND.http()
    try:
        e = schemas.Event(req.event)
    except Exception as err:
        logger.error("invalid request %s", req.event)
        raise UserError.INVALID_REQUEST.http()
    if e not in [
        schemas.Event.TWITTER_FOLLOW_PUFFY,
        schemas.Event.TWITTER_FOLLOW_SOON,
        schemas.Event.TWITTER_RETWEET,
        schemas.Event.DISCORD_JOIN_PUFFY,
        schemas.Event.DISCORD_JOIN_SOON,
    ]:
        logger.error("invalid request %s", req.event)
        raise UserError.INVALID_REQUEST.http()
    record = crud.get_records(db=db, wallet_id=wallet_db.id, event=e.value)
    if record:
        logger.info("user has already done this %s %s", e.value, wallet_db.id)
        return SuccessResp()
    crud.create_reward_record(db=db, event=e, wallet=wallet_db.id)
    return SuccessResp()


@router.get("/promote-referrer")
def get_promote_referrer(
    wallet: WalletAuthDep,
    db: DbDep
) -> schemas.PromoteInfo:
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address)
        raise UserError.WALLET_NOT_FOUND.http()
    relation = crud.get_promote_referral_relation(db=db, referee=wallet_db.id)
    if relation is None:
        referrer = None
    else:
        referrer_wallet_db = crud.get_wallet(db=db, id=relation.referrer)
        referrer = referrer_wallet_db.address
    return schemas.PromoteInfo(
        referrer=referrer
    )

class PromoteCompleteReq(BaseModel):
    message: str

class PromoteCompleteResp(BaseModel):
    signature: str 

@router.post("/promote-complete")
def complete_promote(
    req: PromoteCompleteReq,
    wallet: WalletAuthDep,
    sol: SolDep,
    db: DbDep
) -> PromoteCompleteResp:
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address)
        raise UserError.WALLET_NOT_FOUND.http()
    all_events = [r.event for r in wallet_db.records]
    if not complete_check(all_events):
        logger.info("promote not complete %s", wallet.address)
        raise UserError.INVALID_REQUEST.http()
    signature = sol.sign(req.message)
    if signature is None:
        logger.info("sign failed %s", wallet.address)
        raise ServerError.SERVER_BUSY.http()
    return PromoteCompleteResp(signature=signature)

def complete_check(events: List[str]) -> bool:
    return True
    completed_events = [
        schemas.Event.TWITTER_FOLLOW_PUFFY,
        schemas.Event.TWITTER_FOLLOW_SOON,
        schemas.Event.TWITTER_RETWEET,
        schemas.Event.DISCORD_JOIN_PUFFY,
        schemas.Event.DISCORD_JOIN_SOON,
        schemas.Event.TWITTER_AUTH,
    ]
    completed_e = [e.value for e in completed_events]
    if not all(e in events for e in completed_e):
        return False 
    if events.count(schemas.Event.PROMOTE_REFERRAL.value) < 2:
        return False
    return True


@router.post("/tg-oauth")
def tg_oauth(
    req: TgOauth,
    wallet: WalletAuthDep,
    db: DbDep,
    tg_service: TgServiceDep
) -> SuccessResp:
    twitter_id = oauth.twitter_oauth(
        settings.twitter_id,
        twitter_secret,
        req.auth_code,
        settings.twitter_redirect_url
    )
    if twitter_id is None:
        logger.info("oauth failed")
        raise UserError.INVALID_REQUEST.http()
    wallet_db = crud.get_wallet_by_address_b64(
        db=db, address_b64=wallet.address_b64)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address_b64)
        raise UserError.WALLET_NOT_FOUND.http()
    try:
        wallet_db.twitter = twitter_id
        db.commit()
        return SuccessResp()
    except Exception as err:
        logger.error("update twitter for wallet %s failed", wallet_db.id)
        raise ServerError.DB_ERROR.http()

"""
