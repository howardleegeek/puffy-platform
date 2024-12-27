from sqlalchemy.orm import Session, aliased
from datetime import datetime
from . import models
from . import schemas
from typing import List, Optional
import logging
import uuid
from sqlalchemy import select, insert, update, delete, or_, desc, asc
from sqlalchemy.orm import joinedload
import decimal
from functools import lru_cache
from app.nflib.utils import sha256, gen_random_id

logger = logging.getLogger("up")


def get_wallets(
    db: Session,
    **kwargs
) -> List[models.Wallet]:
    try:
        logger.info("get wallets by condition %s", kwargs)
        return db.scalars(
            select(models.Wallet)
            .options(joinedload(models.Wallet.balance, innerjoin=True))
            .options(joinedload(models.Wallet.referral))
            .options(joinedload(models.Wallet.records))
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error("get wallets by condition failed %s", err)
        return []

def get_wallet(
    db: Session,
    **kwargs
) -> Optional[models.Wallet]:
    result = get_wallets(db, **kwargs)
    if len(result) > 0:
        return result[0]
    return None


def create_or_get_wallet(
    db: Session,
    address: str,
    address_hex: Optional[str] = None
) -> Optional[models.Wallet]:
    try:
        wallet = get_wallet(db=db, address=address)
        if wallet is not None:
            return wallet
        logger.info("create wallet with address %s %s",
                    address_hex, address)
        wallet_id = str(uuid.uuid4())
        wallet = models.Wallet(
            id=wallet_id,
            address=address,
            address_hex=address_hex,
            created_at=datetime.now())
        balance = models.Balance(
            id=wallet_id,
            points=0,
            referrals=0,
            indirect_referrals=0,
            usd=0,
            total_usd=0,
        )
        wallet.balance = balance
        db.add(wallet)
        db.commit()
        return wallet
    except Exception as err:
        db.rollback()
        logger.error("create user with wallet_address failed %s %s",
                     address, err)
        return None

def get_referrals(
    db: Session,
    **kwargs
) -> List[models.Referral]:
    try:
        logger.info("get referrals for owner %s", kwargs)
        return db.scalars(
            select(models.Referral)
            .filter_by(**kwargs)
        ).all()
    except Exception as err:
        logger.error("getting referral for %s failed %s", kwargs, err)
        return []

def get_referral(
    db: Session,
    **kwargs
) -> Optional[models.Referral]:
    result = get_referrals(db, **kwargs)
    if len(result) > 0:
        return result[0]
    return None



def get_user_by_email(
    db: Session,
    email: str
) -> Optional[models.User]:
    try:
        logger.info("get user by email %s", email)
        return db.scalars(
            select(models.User)
            .filter_by(email=email)
            .limit(1)
        ).first()
    except Exception as err:
        logger.error("get user by email failed %s %s", email, err)
        return None


def get_user(
    db: Session,
    id: str
) -> Optional[models.User]:
    try:
        logger.info("get user by id %s", id)
        return db.get(models.User, id)
    except Exception as err:
        logger.error("get user by id failed %s %s", id, err)
        return None


def create_user(db: Session, email: str) -> Optional[models.User]:
    try:
        user_id = str(uuid.uuid4())
        user = models.User(
            id=user_id, email=email, created_at=datetime.now())
        db.add(user)
        db.commit()
        return user
    except Exception as err:
        logger.error("create user failed %s %s", email, err)
        return None

def get_product(db: Session, **kwargs) -> Optional[models.Product]:
    try:
        logger.info("get product %s", kwargs)
        return db.scalars(
            select(models.Product)
            .filter_by(**kwargs)
            .limit(1)
        ).first()
    except Exception as err:
        logger.error("get product failed %s %s", kwargs, err)
        return None

def get_products(db: Session) -> List[models.Product]:
    try:
        logger.info("get products")
        return db.scalars(
            select(models.Product)
        ).unique().all()
    except Exception as err:
        logger.error("get products failed %s", err)
        return []


def create_order(
    db: Session,
    order_id: str,
    user_id: str,
    wallet_addr: str,
    shipping_addr: schemas.ShippingAddress,
    item: str,
    price: str,
    currency: str,
    referral: Optional[str] = None,
) -> Optional[str]:
    try:
        item_type = schemas.ItemType.FOUNDER if redeem else schemas.ItemType.FRIEND
        shipping_address = models.ShippingAddress(
            name=shipping_addr.name,
            phone_number=shipping_addr.phone_number,
            address_line_1=shipping_addr.address_line_1,
            address_line_2=shipping_addr.address_line_2,
            city=shipping_addr.city,
            state=shipping_addr.state,
            country=shipping_addr.country,
            postal_code=shipping_addr.postal_code,
            pcc=shipping_addr.pcc
        )
        order = models.Order(
            id=order_id,
            user_id=user_id,
            address_b64=wallet_addr,
            qty=1,
            charge_price=decimal.Decimal(price),
            charge_currency=currency,
            status=schemas.OrderStatus.NEW.value,
            created_at=datetime.now(),
            shipping_address=shipping_address,
            referral=referral,
            item=item,
            upgrade_status=schemas.UpgradeStatus.CONFIRMED.value,
            addr_locked=False)
        db.add(order)
        db.commit()
        return "success"
    except Exception as err:
        logger.error("create order failed %s %s", order_id, err)
        return None

def create_nft_order(
    db: Session,
    wallet_id: str,
    address_b64: str,
    price: str,
    currency: str,
    item: str
) -> Optional[str]:
    order_id = "nft-" + str(uuid.uuid4())
    try:
        order = models.NftOrder(
            id=order_id,
            wallet_id=wallet_id,
            wallet_address=address_b64,
            qty=1,
            amount=decimal.Decimal(price),
            status=schemas.OrderStatus.NEW.value,
            created_at=datetime.now(),
            currency=currency,
            item=item)
        db.add(order)
        db.commit()
        return order_id
    except Exception as err:
        logger.error("create nft order failed %s %s", order_id, err)
        return None


def get_stripe_payment_by_email(
        db: Session,
        email: str
) -> List[models.StripePayment]:
    try:
        return db.scalars(
            select(models.StripePayment)
            .options(joinedload(models.StripePayment.founder_tokens, innerjoin=True))
            .where(models.StripePayment.email == email)
        ).unique().all()
    except Exception as err:
        logger.error("get payments failed %s %s", email, err)
        return []


def get_nft_items(
        db: Session,
        **kwargs
) -> List[models.NftItem]:
    try:
        return db.scalars(
            select(models.NftItem)
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error(f"get nft failed {kwargs} {err}")
        return []
    

def get_stripe_payment(
        db: Session,
        payment_id: str
) -> Optional[models.StripePayment]:
    try:
        return db.scalars(
            select(models.StripePayment)
            .join(models.FounderToken)
            .where(models.StripePayment.id == payment_id)
            .limit(1)
        ).first()
    except Exception as err:
        logger.error("get payments failed %s %s", email, err)
        return None

def get_stripe_payment_by_order(
        db: Session,
        order_id: str
) -> Optional[models.StripePayment]:
    try:
        return db.scalars(
            select(models.StripePayment)
            .where(models.StripePayment.order_id == order_id)
            .limit(1)
        ).first()
    except Exception as err:
        logger.error("get payment with order_id failed %s %s", order_id, err)
        return None

def claim_founder_token(
        db: Session,
        tokens: List[models.FounderToken],
        wallet: models.Wallet):
    # claim founder changes founder table and balance table.
    try:
        for t in tokens:
            t.claimed = True
            record = wallet.add_founder_token()
            db.add(record)
        db.commit()
        return "success"
    except Exception as err:
        logger.error("claim founder token failed %s", err)
        return None


def get_order(db: Session, order_id: str) -> Optional[models.Order]:
    try:
        logger.info("get order by order id %s", order_id)
        return db.scalars(
            select(models.Order)
            .options(joinedload(models.Order.shipping_track, innerjoin=False))
            .where(models.Order.id == order_id)
            .limit(1)
        ).first()
    except Exception as err:
        logger.error("get order id failed %s %s", order_id, err)
        return None

def get_nft_order(db: Session, **kwargs) -> List[models.Order]:
    try:
        logger.info(f"get nft order by wallet id {kwargs}")
        return db.scalars(
            select(models.NftOrder)
            .options(joinedload(models.NftOrder.ton_payment, innerjoin=False)) # might be no ton payment
            .options(joinedload(models.NftOrder.nft_item, innerjoin=False))  # might be no nft
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error(f"get nft order failed {kwargs} {err}")
        return []

def get_orders(db: Session, user_id: str) -> List[models.Order]:
    try:
        logger.info("get order by user id %s", user_id)
        return db.scalars(
            select(models.Order)
            .options(joinedload(models.Order.product, innerjoin=True))
            .options(joinedload(models.Order.shipping_address, innerjoin=True))
            .options(joinedload(models.Order.ton_payment, innerjoin=False)) # might be no ton payment
            .options(joinedload(models.Order.shipping_track, innerjoin=False)) # might be no shipping
            .where(models.Order.user_id == user_id)
        ).unique().all()
    except Exception as err:
        logger.error("get orders failed %s %s", user_id, err)
        return []

def update_shipping_address(
    db: Session,
    shipping_addr: schemas.ShippingAddress
):
    try:
        logger.info("update shipping address")
        addr_db = db.get(models.ShippingAddress, shipping_addr.id)
        if addr_db is None:
            logger.info("addr is not found %s", shipping_addr.id)
            return "not found"
        addr_db.name = shipping_addr.name
        addr_db.address_line_1 = shipping_addr.address_line_1
        addr_db.address_line_2 = shipping_addr.address_line_2
        addr_db.phone_number = shipping_addr.phone_number
        addr_db.city = shipping_addr.city
        addr_db.state = shipping_addr.state
        addr_db.country = shipping_addr.country
        addr_db.postal_code = shipping_addr.postal_code
        addr_db.pcc = shipping_addr.pcc
        db.commit()
        return "success"
    except Exception as err:
        logger.error("update shipping address %s failed %s",
                     shipping_addr.id, err)
        return None


def get_records(db: Session, wallet_id: str) -> List[models.RewardRecord]:
    try:
        logger.info("get reward %s", wallet_id)
        return db.scalars(
            select(models.RewardRecord)
            .filter_by(wallet_id=wallet_id)
        ).all()
    except Exception as err:
        logger.error("get records failed %s %s", wallet_id, err)
        return []

def get_latest_daily_reward(db: Session, wallet_id: str) -> Optional[int]:
    try:
        logger.info("get latest daily reward %s", wallet_id)
        record = db.scalars(
            select(models.RewardRecord)
            .filter_by(wallet_id=wallet_id)
            .filter_by(event=schemas.Event.DAILY_REWARD.value)
            .order_by(models.RewardRecord.created_at.desc())
        ).first()
        if record:
            return record.upoints
        return 0
    except Exception as err:
        logger.error("get records failed %s %s", wallet_id, err)
        return 0

def get_top500_wallet(db: Session, n: int = 500) -> List[schemas.WalletBrief]:
    try:
        logger.info("get top500 wallets")
        wallet_1 = aliased(models.Wallet)
        results = db.execute(
            select(models.Ranking.upoints,
                   wallet_1.twitter)
            .join(wallet_1, models.Ranking.wallet_id == wallet_1.id)
            .where(wallet_1.twitter.isnot(None))
            .order_by(asc(models.Ranking.ranking))
            .limit(n)).all()
        return [schemas.WalletBrief(twitter=shadow(r[1]), upoints=r[0]) for r in results]
    except Exception as err:
        logger.error("get top500 wallets failed %s", err)
        return []


def shadow(astr: str) -> str:
    if len(astr) <= 2:
        return astr
    return astr[0] + '*' * (len(astr) - 2) + astr[-1]


def get_ranking(db: Session, wallet_id: str) -> int:
    try:
        logger.info("get ranking for %s", wallet_id)
        ranking = db.get(models.Ranking, wallet_id)
        if ranking is None:
            logger.info("ranking not found")
            return -1
        return ranking.ranking
    except Exception as err:
        logger.error("get ranking failed %s %s", wallet_id, err)
        return -1


def get_no_upgrade_count(db: Session) -> int:
    try:
        logger.info("get no upgrade user count")
        no_upgrade_orders = db.scalars(
            select(models.Order.id)
            .filter_by(status="confirmed")
            # TODO: item is old phone
            .filter_by(upgrade_status=None)
        ).all()
        refund_orders = db.scalars(
            select(models.StripePayment.order_id)
            .filter_by(refund=True)
        ).all()
        return len(set(no_upgrade_orders) - set(refund_orders))
    except Exception as err:
        logger.error("get no upgrade count failed %s", err)
        return 0
    
def get_shipping_track(db: Session, st_id: str) -> models.ShippingTrack:
    try:
        return db.get(models.ShippingTrack, st_id)
    except Exception as err:
        logger.error("get shipping track failed %s, %s", st_id, err)
        return None
    
def get_shipping_address(db: Session, st_id: str) -> models.ShippingAddress:
    try:
        return db.get(models.ShippingAddress, st_id)
    except Exception as err:
        logger.error("get shipping addr failed %s, %s", st_id, err)
        return None

def get_tiered_rewards(db: Session, **kwargs) -> List[models.TieredReward]:
    try:
        return db.scalars(
            select(models.TieredReward)
            .filter_by(**kwargs)).unique().all()
    except Exception as err:
        logger.error("get tiered reward failed %s %s", kwargs, err)
        return []
    
def get_referral_parent(db: Session, address_b64: str) -> Optional[models.Referral]:
    try:
        return db.scalars(
            select(models.Referral)
            .filter_by(child=address_b64)
        ).first()
    except Exception as err:
        logger.error("get tiered reward failed %s %s", address_b64, err)
        return None
    
def create_referral_relation(db: Session, child: str, parent: str):
    try:
        db.add(models.ReferralRelation(child=child, parent=parent))
        db.commit()
    except Exception as err:
        logger.error("create tiered reward failed %s %s", child, err)
        db.rollback()


def create_promote_referral(db: Session, child: str, parent: str):
    try:
        exists = db.scalars(
            select(models.PromoteReferral)
            .filter_by(child=child)
            .filter_by(parent=parent)
        ).first()
        if exists is not None:
            return
        db.add(models.PromoteReferral(child=child, parent=parent))
        db.commit()
    except Exception as err:
        logger.error("create tiered reward failed %s %s", child, err)
        db.rollback()