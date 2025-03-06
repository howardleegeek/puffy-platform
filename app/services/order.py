import logging 
import decimal
from typing import List, Optional
from typing_extensions import Annotated
from fastapi import Depends

from app.db import *
import app.schemas as schemas 
import app.models as models

logger = logging.getLogger()



class OrderService:

    def __init__(self, 
        repo: OrderRepoDep, 
        price_db: ProductRepoDep, 
        cache_db: CacheDbDep
    ):
        self.repository = repo
        self.price_db = price_db
        self.cache_db = cache_db

    def get_orders(self, **kwargs) -> List[schemas.Order]:
        order_db = self.repository.get_orders(**kwargs)
        return [schemas.Order.model_validate(o) for o in order_db]

    def get_order(self, **kwargs) -> Optional[schemas.Order]:
        result = self.get_orders(**kwargs)
        if result:
            return result[0]
        return None 

    def create_order(self, order: schemas.Order) -> schemas.Order:
        logger.info("create order %s", order)
        order.price = self._get_order_price(order)
        order_db = models.Order(**order.dict())
        order_db_new = self.repository.create_order(order_db)
        return schemas.Order.model_validate(order_db_new)

    def create_payment(self, order_id: str, payment: schemas.Payment):
        payment_db = models.Payment(**payment.dict())
        return self.repository.create_payment(order_id, payment_db)

    def _get_order_price(self, order: schemas.Order) -> decimal.Decimal:
        total_price = 0
        for item in order.items:
            if order.order_type == "community" and item.id == "vape":
                # for NFT owners
                price = 0
            else:
                price = self._get_item_price(item.id)
            item.price = price
            total_price += item.price
        shipping_fee = self._get_shipping_fee(order.shipping_address.country)
        return total_price + shipping_fee

    def _get_item_price(self, item_id: str):
        price = self.cache_db.get_data(f"item:{item_id}")
        if price is None:
            price = self.price_db.get_item_price(item_id)
            self.cache_db.set_data(f"item:{item_id}", price)
        return price

    def _get_shipping_fee(self, country):
        if country in ["CN", "US"]:
            return 50
        return 40
    
    def update_order_shipping_address(
        self, 
        order_id: str, 
        address: schemas.ShippingAddress):
        address_db = models.ShippingAddress(**address.dict())
        self.repository.update_order_shipping_address(
            order_id = order_id,
            address = address_db
            )

def get_order_service(
    o_repo: OrderRepoDep, 
    p_repo: ProductRepoDep, 
    cache_db: CacheDbDep
):
    return OrderService(o_repo, p_repo, cache_db)


OrderServiceDep = Annotated[
    OrderService, Depends(get_order_service)]

   
