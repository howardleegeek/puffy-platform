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
from app.plib.utils import sha256, gen_random_id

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
        logger.info("get referrals with conditions %s", kwargs)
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


def get_promote_referrals(
    db: Session,
    **kwargs
) -> List[models.PromoteReferral]:
    try:
        logger.info("get promote referrals with conditions %s", kwargs)
        return db.scalars(
            select(models.PromoteReferral)
            .filter_by(**kwargs)
        ).all()
    except Exception as err:
        logger.error("getting promote referral for %s failed %s", kwargs, err)
        return []


def get_promote_referral(
    db: Session,
    **kwargs
) -> Optional[models.PromoteReferral]:
    result = get_promote_referrals(db, **kwargs)
    if len(result) > 0:
        return result[0]
    return None


def get_products(db: Session, **kwargs) -> List[models.Product]:
    try:
        logger.info("get products by condition %s", kwargs)
        return db.scalars(
            select(models.Product)
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error("get products failed %s", err)
        return []


def get_product(db: Session, **kwargs) -> Optional[models.Product]:
    result = get_products(db, **kwargs)
    if len(result) == 0:
        return None
    return result[0]


def create_order(
    db: Session,
    wallet_id: str,
    shipping_addr: schemas.ShippingAddress,
    items: List[schemas.OrderItem],
    referral_code: Optional[str] = None,
    nft_token_id: Optional[str] = None
) -> Optional[str]:
    try:
        shipping_address = models.ShippingAddress(
            **shipping_addr.model_dump()
        )
        order_items = [
            models.OrderItem(**item.model_dump())
            for item in items
        ]
        order_id = str(uuid.uuid4())
        order = models.Order(
            id=order_id,
            wallet_id=wallet_id,
            price=calculate_price(),
            currency=currency,
            status=schemas.OrderStatus.NEW.value,
            created_at=datetime.now(),
            shipping_address=shipping_address,
            referral_code=referral_code,
            nft_id=nft_token_id,
            items=order_items,
            addr_locked=False)
        db.add(order)
        db.commit()
        return order_id
    except Exception as err:
        logger.error("create order failed %s %s", order_id, err)
        return None
    

def get_orders(db: Session, **kwargs) -> List[models.Order]:
    try:
        logger.info("get order by condition %s", kwargs)
        return db.scalars(
            select(models.Order)
            .options(joinedload(models.Order.product, innerjoin=True))
            .options(joinedload(models.Order.shipping_address, innerjoin=True))
            .options(joinedload(models.Order.ton_payment, innerjoin=False)) # might be no ton payment
            .options(joinedload(models.Order.shipping_track, innerjoin=False)) # might be no shipping
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error("get orders failed %s %s", user_id, err)
        return []

def get_order(db: Session, **kwargs) -> Optional[models.Order]:
    result = get_orders(db, **kwargs)
    if len(result) > 0:
        return result[0]
    return None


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
    except Exception as err:
        logger.error("update shipping address %s failed %s",
                     shipping_addr.id, err)


def get_records(db: Session, **kwargs) -> List[models.RewardRecord]:
    try:
        logger.info("get reward %s", kwargs)
        return db.scalars(
            select(models.RewardRecord)
            .filter_by(**kwargs)
        ).unique().all()
    except Exception as err:
        logger.error("get records failed %s %s", kwargs, err)
        return []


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
        return [schemas.WalletBrief(twitter=shadow_name(r[1]), upoints=r[0]) for r in results]
    except Exception as err:
        logger.error("get top500 wallets failed %s", err)
        return []


def shadow_name(astr: str) -> str:
    # shadow twitter name, e.g. hello to h***o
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

    
def get_shipping_track(db: Session, st_id: str) -> models.ShippingTrack:
    try:
        return db.get(models.ShippingTrack, st_id)
    except Exception as err:
        logger.error("get shipping track failed %s, %s", st_id, err)
        return None
    
def get_shipping_address(db: Session, s_id: str) -> models.ShippingAddress:
    try:
        return db.get(models.ShippingAddress, s_id)
    except Exception as err:
        logger.error("get shipping addr failed %s, %s", s_id, err)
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


def create_promote_referral_relation(db: Session, referee: str, referrer: str):
    try:
        db.add(models.PromoteReferralRelation(referee=referee, referrer=referrer))
        db.commit()
    except Exception as err:
        logger.error("create tiered reward failed %s %s %s", referee, referrer, err)
        db.rollback()


def get_promote_referral_relation(db: Session, **kwargs) -> Optional[models.PromoteReferralRelation]:
    try:
        results = db.scalars(
                select(models.PromoteReferralRelation)
                .filter_by(**kwargs)).unique().all()
        if len(results) > 0:
            return results[0]
        return None
    except Exception as err:
        logger.error("query promote referral failed %s, %s", kwargs, err)
        return None


def create_reward_record(db: Session, event: schemas.Event, wallet: str):
    try:
        event_time = datetime.now() 
        record = models.RewardRecord(
            wallet_id=wallet,
            item="puffy-promote",
            created_at=event_time,
            points=0,
            usd=0,
            event=event.value)
        db.add(record)
        db.commit()
    except Exception as err:
        logger.error("create reward record failed %s", err)
        db.rollback()


