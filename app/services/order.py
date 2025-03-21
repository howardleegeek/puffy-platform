import datetime
import logging 
import decimal
from typing import List, Optional
from typing_extensions import Annotated
from fastapi import Depends

from app.db import *
from app.db.cache import CacheDb
from app.db.order import Order as OrderRepo
from app.db.product import Product as ProductRepo
from app.db.wallet import Wallet as WalletRepo
from app.db.community import Community as CommunityRepo
import app.schemas as schemas 
import app.models as models
from app.services.error import *


logger = logging.getLogger(__name__)


class OrderService:

    def __init__(self, 
        repo: OrderRepo, 
        product_db: ProductRepo,
        wallet_db: WalletRepo,
        cache_db: CacheDb
    ):
        self.repository = repo
        self.product_db = product_db
        self.wallet_db = wallet_db
        self.cache_db = cache_db

    def get_orders(self, **kwargs) -> List[schemas.Order]:
        order_db = self.repository.get_orders(**kwargs)
        return [schemas.Order.model_validate(o) for o in order_db]

    def get_order(self, **kwargs) -> Optional[schemas.Order]:
        result = self.get_orders(**kwargs)
        if result:
            return result[0]
        return None 

    def create_order(self, order: schemas.Order) -> Optional[schemas.Order]:
        logger.info("create order %s", order)
        if not self.validate_order(order):
            logger.info("invalid order")
            raise InvalidOrder(f"{order} has invalid product")
        # verify community and nft
        if order.order_type == "community":
            if order.nft_id is None:
                raise InvalidNFTError(f"community nft {order.nft_id} not found")
            community_nft = self.wallet_db.get_community_nft(id=order.nft_id)
            if community_nft is None:
                raise InvalidNFTError(f"community nft {order.nft_id} not found")
            if community_nft.used:
                raise InvalidNFTError(f"community nft {order.nft_id} has been used")
            community = self.get_community(order)
            if community_nft.community.name != community:
                raise InvalidNFTError(f"community nft {order.nft_id} not in community {community}")
        order.price = self._get_order_price(order)
        order_db = self.repository.create_order(order)
        return schemas.Order.model_validate(order_db)

    def validate_order(self, order: schemas.Order) -> bool:
        # 1 order include only 1 vape or none vape + multiple pod
        return True

    def verify_ownership(self, wallet_id: str, order_id: str) -> bool:
        order = self.get_order(id=order_id)
        if order is None:
            return False
        return order.wallet_id == wallet_id

    def get_community(self, order: schemas.Order) -> Optional[str]:
        for item in order.items:
            product_db = self.product_db.get_product(item.product_id)
            if product_db and product_db.community:
                return product_db.community
        return None 

    def create_payment(self, 
        wallet_id: str,
        order_id: str, 
        transaction_id: str):
        if not self.verify_ownership(wallet_id, order_id):
            logger.info("wallet %s is not the owner of order %s", wallet_id, order_id)
            raise UnauthorizedError(f"wallet {wallet_id} is not the owner of order {order_id}")
        self.repository.create_payment(models.Payment(
            id=transaction_id,
            order_id = order_id,
            status="new",
            created_at=datetime.datetime.now(),
            success=0))

    def _get_order_price(self, order: schemas.Order) -> decimal.Decimal:
        total_price = 0
        for item in order.items:
            item.price = self._get_item_price(item.product_id)
            total_price += item.price
        shipping_fee = self._get_shipping_fee(order)
        return total_price + shipping_fee

    def _get_item_price(self, product_id: str) -> decimal.Decimal:
        price = self.cache_db.get_data(f"product:{product_id}")
        if price is None:
            price = self.product_db.get_price(product_id)
            self.cache_db.set_data(f"product:{product_id}", str(price))
        return decimal.Decimal(price)

    def _get_shipping_fee(self, order: schemas.Order):
        if order.shipping_address.country in ["CN", "US"]:
            return 50
        return 40
    
    def update_order_shipping_address(
        self, 
        wallet_id: str,
        order_id: str, 
        address: schemas.ShippingAddress):
        if not self.verify_ownership(wallet_id, order_id):
            logger.info("wallet %s is not the owner of order %s", wallet_id, order_id)
            raise UnauthorizedError(f"wallet {wallet_id} is not the owner of order {order_id}")
        self.repository.update_order_shipping_address(
            order_id = order_id,
            address = address)


def get_order_service(
    o_repo: OrderRepoDep, 
    p_repo: ProductRepoDep, 
    w_repo: WalletRepoDep,
    cache_db: CacheDbDep
):
    return OrderService(o_repo, p_repo, w_repo, cache_db)


OrderServiceDep = Annotated[
    OrderService, Depends(get_order_service)]

   
