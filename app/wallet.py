from .config import Settings, get_settings
from .error import UserError, ServerError
from .utils import DbDep, SuccessResp, SettingsDep, security, sessions, TgServiceDep, SolVerifierDep
from fastapi import FastAPI, Depends, Request, HTTPException, WebSocket
from pydantic import BaseModel, TypeAdapter
from app.plib import *
from app.ext_service import *
from typing_extensions import Annotated
from app.db import crud, models, schemas, engine, SessionLocal
from sqlalchemy.orm import Session
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Union, Optional, List
import logging
import logging.handlers
from contextlib import contextmanager
from fastapi import APIRouter
from pytonconnect import TonConnect
import json
import asyncio


from enum import Enum

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet"]
)

logger = logging.getLogger(__name__)


def get_wallet(
    token: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    settings: SettingsDep
) -> schemas.Wallet:
    wallet_user = parse_token_wallet(token.credentials, settings.secret)
    if wallet_user is None:
        raise HTTPException(
            status_code=401, detail="Missing authentication credentials")
    return wallet_user

WalletAuthDep = Annotated[schemas.Wallet, Depends(get_wallet)]

class Currency(Enum):
    USDT = "USDT"
    TON = "TON"
    USD = "USD"


class SessionInfo(BaseModel):
    session_id: str
    message: Optional[str] = None

    class Config:
        exclude_none = True


@router.get("/sign-in")
def sign_in_wallet() -> SessionInfo:
    # Generate a random message
    message = gen_random_hex_str(20)
    # Store the message and wallet address for later verification
    session_data = SessionDbData(message=message)
    session_id = sessions.new_session(session_data)
    logger.info("sign in wallet returns msg: %s, session: %s",
                message, session_id)
    return SessionInfo(session_id=session_id, message=message)


class WalletVerify(BaseModel):
    session_id: str
    address: str
    signature: str

class TokenResp(BaseModel):
    token: str


@router.post("/verify")
def verify(
    req: WalletVerify,
    settings: SettingsDep,
    sol: SolDep,
    db: DbDep
) -> TokenResp:
    session_data = sessions.get_session(req.session_id)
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
    if result is False:
        logger.info("invalid signature %s", req.address)
        raise UserError.INVALID_SIGNATURE.http()

    wallet = crud.create_or_get_wallet(db, req.address)
    token = gen_token_wallet(
        wallet, settings.secret, settings.id_exp)
    logger.debug("token generated %s", token)
    return TokenResp(token=token)


@router.get("/promote-referral")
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


@router.post("/promote-referral")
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
        raise UserError.INVALID_REF_CODE.http()
    if referral_db.owner == wallet_db.id:
        logger.info("can not use your own referral %s", req.referral_code)
        raise UserError.INVALID_REQUEST.http()
    crud.create_promote_referral_relation(
        db, wallet_db.id, referral_db.owner
    )
    crud.create_reward_record(
        db=db, event=schemas.Event.PROMOTE_REFERRAL, wallet=referral_db.owner)
    return SuccessResp()


@router.get("/records")
def get_records(
    wallet: WalletAuthDep,
    db: DbDep
) -> List[schemas.RewardRecord]:
    logger.info("get wallet records %s", wallet.id)
    records_db = crud.get_records(db=db, wallet_id=wallet.id)
    records = []
    for r in records_db:
        record = schemas.RewardRecord.model_validate(r) 
        record.timestamp = int(record.created_at.timestamp())
        records.append(record)
    return records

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

@router.get("promote-referrer")
def get_promote_referer(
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

@router.post("promote-complete")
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
    all_events = [r.event for r in wallet.records]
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
        settings.twitter_secret,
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
