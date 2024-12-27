from .config import Settings, get_settings
from .error import UserError, ServerError
from .utils import DbDep, SuccessResp, SettingsDep, sessions, security
from fastapi import FastAPI, Depends, Request, HTTPException, Header
from pydantic import BaseModel
from app.nflib import *
from typing_extensions import Annotated
from app.db import crud, models, schemas, engine, SessionLocal
from sqlalchemy.orm import Session
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Union, Optional, List
import logging
import logging.handlers
from contextlib import contextmanager
from fastapi import APIRouter
from enum import Enum


router = APIRouter(
    prefix="/user",
    tags=["User"]
)

logger = logging.getLogger("up")


class TokenResp(BaseModel):
    token: str
    new: bool


class UserSignIn(BaseModel):
    email: str


class UserVerify(BaseModel):
    session_id: str
    message: str


class ReferralVerify(BaseModel):
    referral_code: str

class RedeemVerify(BaseModel):
    redeem_code: str

class Assignment(BaseModel):
    count: int
    owner: str


class AssignFounderToken(BaseModel):
    payment_id: str
    assignments: List[Assignment]


class AllOrders(BaseModel):
    founder_orders: List[schemas.StripePayment]
    orders: List[schemas.Order]


class SessionInfo(BaseModel):
    session_id: str
    message: Optional[str] = None

    class Config:
        exclude_none = True


def get_user(
    token: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    settings: SettingsDep
) -> str:
    user = parse_token_user(token.credentials, settings.secret)
    if user is None:
        raise HTTPException(
            status_code=401, detail="Missing authentication credentials")
    return user

UserAuthDep = Annotated[schemas.User, Depends(get_user)]


@router.post("/verify_referral")
def verify_referral(
    db: DbDep,
    req: ReferralVerify
) -> schemas.Referral:
    ref_db = crud.get_referral(db=db, referral_code=req.referral_code)
    if ref_db is None:
        raise UserError.INVALID_REF_CODE.http()
    return schemas.Referral.model_validate(ref_db)


@router.post("/sign-in")
def sign_in_user(
    req: UserSignIn,
    settings: SettingsDep
) -> SessionInfo:
    message = gen_random_otp()
    session_data = SessionDbData(message=message, email=req.email)
    session_id = sessions.new_session(session_data)
    logger.info("sign in user generates code: %s, session: %s",
                message, session_id)
    send_mail(settings.sender_account, req.email, message, settings.sender_key)
    return SessionInfo(session_id=session_id)


@router.post("/verify")
def verify_user(
    verify: UserVerify,
    db: DbDep,
    settings: SettingsDep
) -> TokenResp:
    session_data = sessions.get_session(verify.session_id)
    if not session_data:
        logger.info("session id not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    message = session_data.message
    if not message:
        logger.info("session data not found %s", verify.session_id)
        raise UserError.INVALID_SESSION.http()

    if message != verify.message:
        logger.info("invalid otp_code %s", verify.message)
        raise UserError.INVALID_OTP_CODE.http()

    # when messages match, close session
    email = session_data.email
    # if new user, create it, then generate token
    user = crud.get_user_by_email(db, email)
    new_flag = False
    if user is None:
        user = crud.create_user(db, email)
        new_flag = True
    if user is None:
        logger.info("user creation failed %s", email)
        raise ServerError.DB_ERROR.http()
    token = gen_token_user(
        user, settings.secret, settings.id_exp)
    logger.debug("token generated %s", token)
    return TokenResp(token=token, new=new_flag)


@router.get("/info")
def get_user_info(
    user: UserAuthDep,
    db: DbDep,
    settings: SettingsDep
) -> List[schemas.Order]:
    logger.info("get user info %s", user.email)
    orders = crud.get_orders(db=db, user_id=user.id)
    display_orders = []
    stripe_payments = crud.get_stripe_payment_by_email(db=db, email=user.email)
    for o in orders:
        # orders created in uphone website
        d_o = schemas.Order.model_validate(o)
        sp = find_stripe_payment(stripe_payments, d_o.id)
        if sp:
            d_o.stripe_payment = schemas.StripePayment.model_validate(sp)
            d_o.ton_payment = None
            d_o.list_price = sp.paid_amount / 100
        else:
            d_o.list_price = o.product.price
        display_orders.append(d_o)
    return display_orders


def find_stripe_payment(
    stripe_payments: List[models.StripePayment], 
    order_id: str
) -> Optional[models.StripePayment]:
    if stripe_payments is None:
        return None
    for p in stripe_payments:
        if p.order_id == order_id:
            return p
    return None


@router.post("/assign-founder-token")
def assign_founder_token(
    req: AssignFounderToken,
    user: UserAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("assign founder token %s", req)
    payment = crud.get_stripe_payment(db=db, payment_id=req.payment_id)
    if (
        payment is None or
        payment.email is None or
        user.email is None or
        payment.email.lower() != user.email.lower()
    ):
        logger.info(
            "payment id %s not exists or not belong to user %s",
            req.payment_id, user.id)
        raise UserError.INVALID_REQUEST.http()
    unclaimed_tokens = [
        t for t in payment.founder_tokens if t.claimed is False]
    logger.info("unclaimed token %s", len(unclaimed_tokens))
    token_no = 0
    try:
        for t in unclaimed_tokens:
            t.owner = None
        for assignment in req.assignments:
            for _ in range(assignment.count):
                unclaimed_token = unclaimed_tokens[token_no]
                unclaimed_token.owner = assignment.owner
                token_no += 1
        db.commit()
        return SuccessResp()
    except Exception as err:
        logger.error("update founder token owner failed %s", err)
        raise UserError.INVALID_REQUEST.http()


class Currency(Enum):
    USDT = "USDT"
    TON = "TON"
    USD = "USD"


class NewOrder(BaseModel):
    shipping_address: schemas.ShippingAddress
    referral_code: Optional[str] = None
    currency: Currency = Currency.TON
    item: str


class NewOrderResp(BaseModel):
    order_id: str
    amount: str
    mpay: Optional[str] = None


@router.post("/order")
def create_order(
    req: NewOrder,
    user: UserAuthDep,
    db: DbDep,
    settings: SettingsDep,
    wallet_token: Annotated[str | None, Header()] = None
) -> Optional[NewOrderResp]:
    logger.info("create order %s as user %s", req, user.email)
    wallet = parse_token_wallet(wallet_token, settings.secret)
    if wallet is None:
        logger.info(
            "create order with USD requires wallet_token in header %s", wallet_token)
        raise UserError.WALLET_TOKEN_MISSING.http(406)
    product_db = crud.get_product(db=db, id=req.item)
    if product_db is None:
        logger.info("product not found %s", req.item)
        raise UserError.INVALID_REQUEST.http()
    if req.currency == Currency.USDT:
        formatted_price = "{:.2f}".format(product_db.price / 100)
    # elif req.currency == Currency.TON:
    #     ton_price = get_ton_price(settings.gecko_key)
    #     if ton_price is None:
    #         raise ServerErro.SERVER_BUSY.http()
    #     price_in_ton = (1 / ton_price.price) * settings.price / 100
    #     formatted_price = "{:.9f}".format(price_in_ton)
    elif req.currency == Currency.USD:
        formatted_price = "{:.2f}".format(product_db.price / 100)
    else:
        raise UserError.INVALID_REQUEST.http()
    if req.referral_code is not None and len(req.referral_code) != 0:
        logger.info("new order with ref code %s", req.referral_code)
        referral = crud.get_referral(db=db, referral_code=req.referral_code)
        if referral is None:
            raise UserError.INVALID_REF_CODE.http()
    order_id = str(uuid.uuid4())
    if req.currency == Currency.USD and wallet.address_b64 is not None:
        mpay_code = create_mixpay(
            order_id=order_id,
            payee_id=settings.mixpay_id,
            settle_asset=settings.mixpay_settle_asset,
            quote_amount=formatted_price,
            domain=settings.domain
        )
    else:
        mpay_code = None
    status = crud.create_order(
        db=db,
        order_id=order_id,
        user_id=user.id,
        wallet_addr=wallet.address_b64,
        shipping_addr=req.shipping_address,
        item=req.item,
        price=formatted_price,
        currency=req.currency.value,
        referral=req.referral_code,
    )
    if status:
        return NewOrderResp(order_id=order_id, amount=formatted_price, mpay=mpay_code)
    raise ServerError.DB_ERROR.http()


def create_mixpay(
    payee_id: str,
    order_id: str,
    settle_asset: str,
    quote_amount: str,
    domain: str
) -> Optional[str]:
    params = {
        "payeeId": payee_id,
        "settlementAssetId": settle_asset,
        "quoteAssetId": "usd",
        "quoteAmount": quote_amount,
        "isTemp": "1",
        "orderId": order_id,
        "returnTo": f"https://{domain}/preorder/success/{order_id}"
    }
    logger.info("create mixpay %s", order_id)
    try:
        resp = requests.post(
            "https://api.mixpay.me/v1/one_time_payment", params=params)
        if resp.status_code != 200:
            logger.error("calling mixpay failed %s", resp)
            return None
        return resp.json()['data']['code']
    except Exception as err:
        logger.error("calling mixpay failed %s", err)
        return None



class Payment(BaseModel):
    order_id: str
    boc: str


@router.post("/payment")
def update_order(
    req: Payment,
    user: UserAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("user finish payment on order %s", req.order_id)
    if len(req.boc) < 100:
        logger.info("boc too short for order %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    # if boc looks like real, setup order as paid
    order = crud.get_order(db=db, order_id=req.order_id)
    if order is None or order.user_id != user.id:
        logger.info("user %s is paying wrong order %s", user.id, order)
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


@router.post("/order/shipping_address")
def update_shipping_address(
    req: schemas.ShippingAddress,
    user: UserAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("update shipping address %s as user %s", req, user.email)
    # verify user and order ownership
    order = crud.get_order(db, req.id)
    if order is None or order.user_id != user.id:
        logger.info("user %s is updating wrong order %s", user.id, order)
        raise UserError.INVALID_REQUEST.http()
    if order.addr_locked:
        # when shipped or new, return failure; if denied, allow
        if (
            order.shipping_track is None or 
            schemas.ShippingStatus.DENIED.value not in [i.status for i in order.shipping_track]
        ):
            logger.info("user  %s has locked addr %s", user.id, order)
            raise UserError.INVALID_REQUEST.http()
    stripe_payment = crud.get_stripe_payment_by_order(db=db, order_id=req.id)
    if stripe_payment is not None and stripe_payment.refund is True:
        logger.info("upgrade shipping address is not available for refund orders %s", req.id)
        raise UserError.INVALID_REQUEST.http()
    result = crud.update_shipping_address(db, req)
    if result == "not found":
        raise UserError.INVALID_REQUEST.http()
    elif result == "success":
        return SuccessResp()
    else:
        raise ServerError.DB_ERROR.http()


class OrderUpdateReq(BaseModel):
    order_id: str 
    
    
@router.post("/order/phone_upgrade")
def update_upgrade_status(
    req: OrderUpdateReq,
    user: UserAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("request for order %s as user %s", req.order_id, user.email)
    order = crud.get_order(db, req.order_id)
    if order is None or order.user_id != user.id :
        logger.info("user %s is updating wrong order %s", user.id, order)
        raise UserError.INVALID_REQUEST.http()
    if order.status != schemas.OrderStatus.CONFIRMED.value:
        logger.info("phone upgrade can only apply for confirmed order %s", order)
        raise UserError.INVALID_REQUEST.http()
    if order.upgrade_status is not None:
        logger.info("once set, upgrade status can not be changed %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    stripe_payment = crud.get_stripe_payment_by_order(db=db, order_id=req.order_id)
    if stripe_payment is not None and stripe_payment.refund is True:
        logger.info("upgrade phone is not available for refund orders %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    no_upgrade_count = sessions.get_data("no_upgrade_count")
    if no_upgrade_count is not int:
        no_upgrade_count = crud.get_no_upgrade_count(db)
        sessions.cache_data("no_upgrade_count", no_upgrade_count, 1)
    if no_upgrade_count <= 2000:
        logger.info("upgrade stops when left 2000 users, %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    try:
        order.upgrade_status = schemas.UpgradeStatus.CONFIRMED.value
        db.commit()
        return SuccessResp()
    except Exception as err:
        logger.error("save order upgrade status failed %s", err)
        raise ServerError.DB_ERROR.http()


@router.get("/cnu")
def get_no_upgrade_count(
    user: UserAuthDep,
    db: DbDep
) -> int:
    no_upgrade_count = sessions.get_data("no_upgrade_count")
    try:
        if no_upgrade_count is None:
            no_upgrade_count = crud.get_no_upgrade_count(db)
            sessions.cache_data("no_upgrade_count", no_upgrade_count, 1)
        logger.info("no_upgrade_count : %s", no_upgrade_count)
        return no_upgrade_count
    except Exception as err:
        logger.error("to int error %s", err)
        return 0


@router.post("/order/lock_addr")
def lock_addr(
    req: OrderUpdateReq,
    user: UserAuthDep,
    db: DbDep
) -> SuccessResp:
    logger.info("request for lock addr %s as user %s", req.order_id, user.email)
    order = crud.get_order(db, req.order_id)
    if order is None or order.user_id != user.id :
        logger.info("user %s is updating wrong order %s", user.id, order)
        raise UserError.INVALID_REQUEST.http()
    if order.status != schemas.OrderStatus.CONFIRMED.value:
        logger.info("lock addr can only apply for confirmed order %s", order)
        raise UserError.INVALID_REQUEST.http()
    stripe_payment = crud.get_stripe_payment_by_order(db=db, order_id=req.order_id)
    if stripe_payment is not None and stripe_payment.refund is True:
        logger.info("lock addr is not available for refund orders %s", req.order_id)
        raise UserError.INVALID_REQUEST.http()
    if order.addr_locked == True:
        logger.info("order addr already locked %s", req.order_id)
    try:
        order.addr_locked = True
        if order.shipping_track:
            for st in order.shipping_track:
                if st.status == schemas.ShippingStatus.DENIED.value:
                    logger.info("update shipping status denied to new %s", st)
                    st.status = schemas.ShippingStatus.RENEW.value
                    st.comments = None
        db.commit()
        return SuccessResp()
    except Exception as err:
        logger.error("save order upgrade status failed %s", err)
        raise ServerError.DB_ERROR.http()

@router.get("/price")
def get_price(settings: SettingsDep) -> schemas.CoinPrice:
    price = get_ton_price(settings.gecko_key)
    if price is None:
        raise ServerError.SERVER_BUSY.http()
    return price


class Prices(BaseModel):
    ton: float
    eth: float
    btc: float 


@router.get("/prices")
def get_price(settings: SettingsDep) -> schemas.CoinPrices:
    prices = get_all_prices(settings.gecko_key)
    if prices is None:
        raise ServerError.SERVER_BUSY.http()
    return prices


@router.get("/health")
async def health(request: Request):
    return "api is up and running"
