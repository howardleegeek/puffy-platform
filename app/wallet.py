from .config import Settings, get_settings
from .error import UserError, ServerError
from .utils import DbDep, SuccessResp, SettingsDep, security, sessions, TgServiceDep, SolVerifierDep
from fastapi import FastAPI, Depends, Request, HTTPException, WebSocket
from pydantic import BaseModel, TypeAdapter
from app.lib import *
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
    sol_verifier: SolVerifierDep,
    db: DbDep
) -> TokenResp:
    session_data = sessions.get_session(verify.session_id)
    if not session_data:
        logger.info("session id not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    message = session_data.message
    if not message:
        logger.info("session data not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    result = sol_verifier.verify(
        bytes(message, "utf-8"),
        req.signature,
        req.address
        )
    if result is False:
        logger.info("invalid signature %s", verify.proof)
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
    if wallet_db is None or wallet_db.twitter is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address_b64)
        raise UserError.INVALID_REQUEST.http()
    # if referral code not found, create it
    if wallet_db.referral is None:
        logger.info("referral code not found, create it: %s", wallet_db.id)
        referral = models.Referral(
            owner = wallet_db.id,
            referral_code = str(uuid.uuid4()))
        wallet_db.referral = referral
        db.commit()
    return schemas.Referral.model_validate(referral)


class UsePromoteReferral(BaseModel):
    referral_code: str


@router.post("/promote-referral")
def set_promote_referral(
    req: UsePromoteReferral,
    wallet: WalletAuthDep,
    db: DbDep
) -> SuccessResp:
    # TODO: generate referral for distributor
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address_b64)
        raise UserError.INVALID_REQUEST.http()
    # if referral code not found, create it
    referral_db = crud.get_referral(
        db=db, referral_code=req.referral_code)
    if referral_db is None or referral_db.owner == wallet_db.id:
        logger.info("referral code not found or user own it: %s", req.referral_code)
        raise UserError.INVALID_REF_CODE.http()
    create_promote_referral(
        db, wallet_db.id, referral_db.owner
    )
    return SuccessResp()


@router.get("/referral")
def get_referral(
    wallet: WalletAuthDep,
    db: DbDep
) -> schemas.Referral:
    # TODO: generate referral for distributor
    wallet_db = crud.get_wallet(
        db=db, address=wallet.address)
    if wallet_db is None or wallet_db.twitter is None:
        logger.info("wallet not found or twitter not found %s",
                    wallet.address_b64)
        raise UserError.INVALID_REQUEST.http()
    # if referral code not found, create it
    if wallet_db.referral is None:
        logger.info("referral code not found, create it: %s", wallet_db.id)
        referral = models.Referral(
            owner = wallet_db.id,
            referral_code = str(uuid.uuid4()))
        wallet_db.referral = referral
        db.commit()
    logger.info("level %d", wallet_db.balance.referrals)
    rewards = crud.get_tiered_rewards(
        db=db, 
        user_level=wallet_db.get_level())
    products = crud.get_products(db=db)
    logger.info("rewards %s", rewards[0])
    rewards_resp = []
    for r in rewards:
        reward = schemas.TieredReward.model_validate(r)
        prices =  [r.usd_pct * p.price / 100 for p in products if p.id == r.item]
        if prices:
            reward.usd = prices[0]
        else:
            reward.usd = 0
        rewards_resp.append(reward)
    response.rewards = rewards_resp
    return response

@router.get("/info")
def get_wallet_info(
    wallet: WalletAuthDep,
    db: DbDep
) -> schemas.Wallet:
    logger.info("get wallet balance %s", wallet.id)
    wallet_db = crud.get_wallet_by_address_b64(
        db=db, address_b64=wallet.address_b64)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.id)
        raise UserError.WALLET_NOT_FOUND.http()
    fo_tokens = crud.get_founder_token(
        db=db, address_b64=wallet.address_b64)
    unclaimed_fo_tokens = [t for t in fo_tokens if t.claimed is False]
    claimed_fo_token_count = len(fo_tokens) - len(unclaimed_fo_tokens)
    if wallet_db.balance.founder_token == 0:
        wallet_db.balance.founder_token = claimed_fo_token_count
        db.commit()
    wallet_data = schemas.Wallet.model_validate(wallet_db)
    wallet_data.balance.unclaimed_founder_token = len(unclaimed_fo_tokens)
    wallet_data.balance.ranking = crud.get_ranking(db=db, wallet_id=wallet.id)
    wallet_data.latest_daily_reward = crud.get_latest_daily_reward(db=db, wallet_id=wallet.id)
    items = crud.get_nft_items(db=db, owner=wallet.address_b64)
    wallet_data.items = [schemas.NftItem.model_validate(i) for i in items]
    return wallet_data


class CashBackReq(BaseModel):
    amount: int 
    address_b64: str

@router.post("/cash-back")
def get_cash_back(
    req: CashBackReq,
    wallet: WalletAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("request cash back %s", wallet.id)
    wallet_db = crud.get_wallet_by_address_b64(
        db=db, 
        address_b64=wallet.address_b64)
    if wallet_db is None:
        logger.error("wallet not found %s", wallet.address_b64)
        raise UserError.WALLET_NOT_FOUND.http()
    if wallet_db.balance.usd < req.amount:
        logger.error("wallet has not enough balance %s %s", 
                     req.amount, wallet.address_b64)
        raise UserError.WALLET_BALANCE_NOT_ENOUGH.http()
    wallet_db.balance -= req.amount
    db.commit()
    return SuccessResp()

@router.get("/records")
def get_records(
    wallet: WalletAuthDep,
    db: DbDep
) -> List[schemas.RewardRecord]:
    logger.info("get wallet records %s", wallet.id)
    records_db = crud.get_records(db=db, wallet_id=wallet.id)
    if not records_db:
        logger.info("wallet not found %s", wallet.id)
        raise UserError.WALLET_NOT_FOUND.http()
    records = []
    for r in records_db:
        record = schemas.RewardRecord.model_validate(r) 
        record.timestamp = int(record.created_at.timestamp())
        records.append(record)
    return records

@router.get("/claim-founder-token")
def claim_founder(
    wallet: WalletAuthDep,
    db: DbDep
) -> SuccessResp:
    tokens = crud.get_founder_token(
        db=db, address_b64=wallet.address_b64)
    wallet_db = crud.get_wallet_by_address_b64(
        db=db, address_b64=wallet.address_b64)
    if not tokens:
        raise UserError.USER_NOT_FOUNDER.http()
    unclaimed = [t for t in tokens if t.claimed is False]
    if len(unclaimed) == 0:
        raise UserError.USER_FOUNDER_CLAIMED.http()
    result = crud.claim_founder_token(
        db=db, tokens=unclaimed, wallet=wallet_db)
    if result is None:
        raise ServerError.DB_ERROR.http()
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
class NewOrder(BaseModel):
    item: str
    currency: Currency = Currency.TON

class NewOrderResp(BaseModel):
    order_id: str
    amount: str
    status: str

@router.post("/nft-order")
def create_nft_order(
    req: NewOrder,
    wallet: WalletAuthDep,
    db: DbDep,
    settings: SettingsDep
) -> Optional[NewOrderResp]:
    logger.info("create order %s as user %s", req, wallet.id)
    formatted_price = "{:.4f}".format(settings.nft_fee)
    wallet_db = crud.get_wallet_by_address_b64(db, wallet.address_b64)
    if wallet_db is None:
        logger.info("wallet not found %s", wallet.address_b64)
        raise UserError.WALLET_NOT_FOUND.http()
    if (wallet_db.balance.founder_token == 0 and
        wallet_db.balance.friend_token == 0):
        logger.info("wallet balance not enough %s", wallet.address_b64)
        raise UserError.WALLET_BALANCE_NOT_ENOUGH.http()
    order_db = crud.get_nft_order(db=db, wallet_id=wallet.id, item=req.item)
    if order_db:
        logger.info("wallet already has ordered %s", req.item)
        return NewOrderResp(
            order_id=order_db[0].id, 
            amount=formatted_price, 
            status=order_db[0].status)
    # check already purchased or not
    order_id = crud.create_nft_order(
        db=db,
        wallet_id=wallet.id,
        address_b64=wallet.address_b64,
        price=formatted_price,
        currency=req.currency.value,
        item=req.item)
    if order_id:
        return NewOrderResp(
            order_id=order_id, 
            amount=formatted_price, 
            status=schemas.OrderStatus.NEW.value)
    raise ServerError.DB_ERROR.http()

class Payment(BaseModel):
    order_id: str
    boc: str


@router.post("/payment")
def update_order(
    req: Payment,
    wallet: WalletAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("wallet finish payment on order %s", req.order_id)
    if len(req.boc) < 100:
        logger.info("boc too short for order %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    # if boc looks like real, setup order as paid
    order = crud.get_nft_order(db=db, order_id=req.order_id)
    if order is None or order.wallet_id != wallet.id:
        logger.info("user %s is paying wrong order %s", wallet.id, order)
        raise UserError.INVALID_REQUEST.http()
    if order.status != schemas.OrderStatus.NEW.value:
        logger.info("order status not new, skip paid %s %s",
                    req.order_id, order.status)
        return SuccessResp()
    try:
        order.status = schemas.OrderStatus.PAID.value
        db.commit()
    except Exception as err:
        logger.info("updating order status failed %s", err)
    return SuccessResp()


@router.get("/top500")
def get_top500(
    db: DbDep
) -> List[schemas.WalletBrief]:
    return crud.get_top500_wallet(db=db, n=250)

@router.get("/swap_token")
def swap_token(
    settings: SettingsDep,
    wallet: WalletAuthDep,
    db: DbDep
) -> TokenResp:
    if wallet.id != "":
        logger.info("swap token wallet is must be empty %s", wallet.id)
        raise UserError.INVALID_REQUEST.http()
    hex_addr = addr_b64_to_hex(wallet.address_b64)
    if hex_addr == wallet.address_b64:
        logger.info("wallet address format failed, hex:%s, b64:%s", hex_addr, wallet.address_b64)
    wallet_db = crud.get_wallet_by_address_b64(db, wallet.address_b64)
    new_flag = False
    # if wallet_db is None or wallet_db.balance.founder_token + wallet_db.balance.friend_token == 0: 
    #     raise UserError.WALLET_TOKEN_MISSING.http()
    if wallet_db is None:
        wallet_db = crud.create_wallet(db, hex_addr, wallet.address_b64)
        new_flag = True
    if wallet_db is None:
        logger.info("wallet creation failed %s", wallet.address_b64)
        raise ServerError.DB_ERROR.http()
    token = gen_token_wallet(
        wallet_db, settings.secret, 3650 * 24 * 3600)
    logger.debug("mobile token generated %s", token)
    return TokenResp(token=token, new=new_flag)


class TcWallet(BaseModel):
    name: str
    image: str 
    app_name: str 
    about_url: str 
    bridge_url: str 
    universal_url: Optional[str] = None 

class WsInStr(BaseModel):
    data: str

class WsInInt(BaseModel):
    data: int

class WsOut(BaseModel):
    data: Union[str, List[TcWallet]]
    otype: int

@router.websocket("/wallet-connect")
async def wallet_connect(
    websocket: WebSocket,
    settings: SettingsDep
):
    await websocket.accept()
    tc_wallets = _get_wallets()
    wallets = [TcWallet.model_validate(w) for w in tc_wallets]
    connector = None
    try:
        data = await websocket.receive_text()
        tcd = WsInStr.model_validate_json(data)
        if tcd is None or tcd.data != "connect":
            logger.info("failed to parse received msg %s", data)
            return
        await websocket.send_text(
            WsOut(data=wallets, otype=1).model_dump_json())
        data = await websocket.receive_text()
        tcd = WsInInt.model_validate_json(data)
        if tcd is None or tcd.data < 0:
            logger.info("failed to parse receive msg %s", data)
            return 
        if tcd.data not in range(0, len(tc_wallets)):
            logger.info("wallet id not in range")
            return 
        connector = TonConnect(manifest_url=settings.manifest_url)
        generated_url = await connector.connect(tc_wallets[tcd.data])
        await websocket.send_text(WsOut(data=generated_url, otype=2).model_dump_json())
        class StatusRecorder():
            def __init__(self):
                self.wallet = None
            def __call__(self, wallet_info):
                self.wallet = wallet_info
                unsubscribe()
        status_changed = StatusRecorder()
        def status_error(e):
            logger.error('connect_error: %s', e)
        unsubscribe = connector.on_status_change(status_changed, status_error)
        for i in range(20):
            await asyncio.sleep(10)
            if status_changed.wallet is None:
                logger.info("wallet is None %d", i)
            else:
                logger.info("wallet is not None %d", i)
                address_b64 = addr_hex_to_b64(
                    status_changed.wallet.account.address, 
                    settings.test_net)
                await websocket.send_text(
                    WsOut(otype=3,
                        data=gen_token_wallet(
                        wallet=models.Wallet(id="", address_b64=address_b64), 
                        secret=settings.secret,
                        exp=600)).model_dump_json())
                break
    except Exception as err:
        logger.error("websocket or tonconnect failed %s", err)
    finally:
        logger.info("close websocket")
        logger.info("Waiting 2 minutes to disconnect...")
        if connector:
            if not connector.connected:
                return
            asyncio.create_task(connector.disconnect())
            for _ in range(120):
                await asyncio.sleep(1)
                if not connector.connected:
                    logger.info("Disconnected")
                    break
        logger.info("App is closed")

@router.websocket("/wallet-connect-u")
async def wallet_connect_u(
    websocket: WebSocket,
    settings: SettingsDep
):
    await websocket.accept()
    tg_wallet = {
            'name': 'Wallet', 
            'image': 'https://wallet.tg/images/logo-288.png', 
            'about_url': 'https://wallet.tg/', 
            'app_name': 'telegram-wallet', 
            'bridge_url': 'https://bridge.ton.space/bridge',
            "universal_url": "https://t.me/wallet?attach=wallet&mode=compact"}
    connector = None
    try:
        data = await websocket.receive_text()
        tcd = WsInStr.model_validate_json(data)
        if tcd is None or tcd.data != "connect":
            logger.info("failed to parse received msg %s", data)
            return
        class StatusRecorder():
            def __init__(self):
                self.wallet = None
            def __call__(self, wallet_info):
                self.wallet = wallet_info
                unsubscribe()
        status_changed = StatusRecorder()
        def status_error(e):
            logger.error('connect_error: %s', e)
        connector = TonConnect(manifest_url=settings.manifest_url)
        generated_url = await connector.connect(tg_wallet)
        tc_url = _extract_deep_link(generated_url)
        await websocket.send_text(WsOut(data=tc_url, otype=2).model_dump_json())
        class StatusRecorder():
            def __init__(self):
                self.wallet = None
            def __call__(self, wallet_info):
                self.wallet = wallet_info
                unsubscribe()
        status_changed = StatusRecorder()
        def status_error(e):
            logger.error('connect_error: %s', e)
        unsubscribe = connector.on_status_change(status_changed, status_error)
        for i in range(20):
            await asyncio.sleep(10)
            if status_changed.wallet is None:
                logger.info("wallet is None %d", i)
            else:
                logger.info("wallet is not None %d", i)
                address_b64 = addr_hex_to_b64(
                    status_changed.wallet.account.address, 
                    settings.test_net)
                await websocket.send_text(
                    WsOut(otype=3,
                        data=gen_token_wallet(
                        wallet=models.Wallet(id="", address_b64=address_b64), 
                        secret=settings.secret,
                        exp=600)).model_dump_json())
                break
    except Exception as err:
        logger.error("websocket or tonconnect failed %s", err)
    finally:
        logger.info("close websocket")
        logger.info("Waiting 2 minutes to disconnect...")
        if connector:
            if not connector.connected:
                return
            asyncio.create_task(connector.disconnect())
            for _ in range(120):
                await asyncio.sleep(1)
                if not connector.connected:
                    logger.info("Disconnected")
                    break
        logger.info("App is closed")

 
@lru_cache(maxsize=1)
def _get_wallets():
    wallets = TonConnect.get_wallets()
    for i, w in enumerate(wallets):
        if w['name'] == 'Tonkeeper':
            wallets.insert(0, wallets.pop(i))
            break
    return wallets

