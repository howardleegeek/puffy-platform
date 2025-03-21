import logging 
from typing import List, Optional
from typing_extensions import Annotated

from sqlalchemy.orm import Session
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import app.models as models
import app.schemas as schemas 
from app.db.err import *
from app.db.base import get_db


logger = logging.getLogger(__name__)



class Order:

    def __init__(self, db: Session):
        self.db = db

    def get_orders(self, **kwargs) -> List[models.Order]:
        logger.info("get order by condition %s", kwargs)
        return self.db.scalars(
            select(models.Order)
                .options(joinedload(models.Order.items, innerjoin=True))
                .options(joinedload(models.Order.shipping_address, innerjoin=True))
                .options(joinedload(models.Order.payment, innerjoin=False)) # might be no ton payment
                .options(joinedload(models.Order.shipping_track, innerjoin=False)) # might be no shipping
                .filter_by(**kwargs)
            ).unique().all()
            
    def get_order(self, **kwargs) -> Optional[models.Order]:
        result = self.get_orders(**kwargs)
        if result:
            return result[0]
        return None

    def create_order(self, order: models.Order) -> models.Order:
        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)
        return order

    def create_payment(self, order_id: str, payment: models.Payment) -> models.Payment:
        payment.order_id = order_id
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def get_community_nft(self, **kwargs) -> Optional[models.CommunityNft]:
        
        logger.info("get community nft by condition %s", kwargs)
        return self.db.scalars(
            select(models.CommunityNft)
                .filter_by(**kwargs)
            ).unique().one_or_none
    
    def update_order_shipping_address(self, order_id: str, address: schemas.ShippingAddress):
        order_db = self.get_order(id=order_id)
        address_db = order_db.shipping_address
        if order_db is None:
            raise RecordNotFoundError(f"order {order_id} not found")
        for k, v in address.dict().items():
            if k == "id":
                continue
            setattr(address_db, k, v)
        self.db.commit()


def get_order_repo(db: Session = Depends(get_db)):
    return Order(db)


OrderRepoDep = Annotated[Order, Depends(get_order_repo)]


