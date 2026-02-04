from typing import Optional, List, Annotated
from fastapi import Depends
import logging
import decimal

from app.db import *
from app.db.cache import CacheDb
from app.db.order import OrderRepo
from app.db.product import ProductRepo
from app.db.user import User as UserRepo
import app.schemas as schemas
import app.models as models
from app.services.error import *
from app.enums import OrderStatus, ProductType


logger = logging.getLogger(__name__)


class OrderService:
    def __init__(self,
        repo: OrderRepo,
        product_db: ProductRepo,
        user_db: UserRepo
    ):
        self.repository = repo
        self.product_db = product_db
        self.user_db = user_db

    def get_orders(self, **kwargs) -> List[schemas.Order]:
        orders = self.repository.get_orders(**kwargs)
        return [schemas.Order.model_validate(o) for o in orders]

    def get_order(self, **kwargs) -> Optional[schemas.Order]:
        result = self.get_orders(**kwargs)
        if result:
            return result[0]
        return None

    def create_order(self, order: schemas.Order) -> Optional[schemas.Order]:
        logger.info("create order %s", order)
        if not self.validate_order(order):
            logger.info("invalid order")
            raise InvalidOrderError(f"{order} has invalid product")

        # Get user and check eligible products
        user = self.user_db.get_user(id=order.user_id)
        if not user:
            logger.info("user not found %s", order.user_id)
            raise InvalidOrderError(f"User not found: {order.user_id}")

        # Get all products first
        all_products = []
        for item in order.items:
            product_db = self.product_db.get_product(item.product_id)
            if product_db:
                all_products.append(schemas.Product.model_validate(product_db))

        # Get eligible products for this user
        eligible_products = self.user_db.get_eligible_products(
            user_id=order.user_id,
            products=all_products
        )
        eligible_product_ids = {p.id for p in eligible_products}

        # Set price to 0 for eligible products
        for item in order.items:
            if item.product_id in eligible_product_ids:
                item.price = decimal.Decimal(0)

        order.price = self._get_order_price(order)
        order_db = self.repository.create_order(order, pass_code_usage_incremented=False)
        return schemas.Order.model_validate(order_db)



    def validate_order(self, order: schemas.Order) -> bool:
        # Step 1: Check if sum of all items' limit_per_order exceeds 1
        total_limit = 0
        for item in order.items:
            product_db = self.product_db.get_product(item.product_id)
            if product_db:
                total_limit += product_db.limit_per_order

        if total_limit > 1:
            return False

        # Step 2: Check if any product is VAPE type
        for item in order.items:
            product_db = self.product_db.get_product(item.product_id)
            if product_db and product_db.product_type == ProductType.VAPE:
                # Step 3: If VAPE, check if shipping_address.country is in restricted areas
                if not order.shipping_address:
                    logger.warning("VAPE product requires shipping address")
                    return False

                country = order.shipping_address.country
                restricted_area = self.product_db.get_restricted_area(product_db.product_type, country)
                if restricted_area:
                    logger.warning(f"VAPE product cannot be shipped to restricted country: {country}")
                    return False

        return True

    def verify_ownership(self, user_id: str, order_id: str) -> bool:
        order = self.get_order(id=order_id)
        if order is None:
            return False
        return order.user_id == user_id

    def create_payment(self,
        user_id: str,
        order_id: str,
        transaction_id: str):
        if not self.verify_ownership(user_id, order_id):
            logger.info("user %s is not the owner of order %s", user_id, order_id)
            raise UnauthorizedError(f"user {user_id} is not the owner of order {order_id}")
        payment_create = schemas.PaymentCreate(
            user_id=int(user_id),
            order_id=order_id,
            transaction_id=transaction_id,
            amount=0,
            status="pending"
        )
        self.repository.create_payment(payment_create)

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
        user_id: str,
        order_id: str, 
        address: schemas.ShippingAddress):
        if not self.verify_ownership(user_id, order_id):
            logger.info("user %s is not the owner of order %s", user_id, order_id)
            raise UnauthorizedError(f"user {user_id} is not the owner of order {order_id}")
        self.repository.update_order_shipping_address(
            order_id = order_id,
            address = address)

    def update_order(self, order_id: str, user_id: str, **kwargs):
        """Update order with given fields"""
        if not self.verify_ownership(user_id, order_id):
            logger.info("user %s is not the owner of order %s", user_id, order_id)
            raise UnauthorizedError(f"user {user_id} is not the owner of order {order_id}")
        self.repository.update_order(order_id, **kwargs)

    def cancel_order(self, order_id: str, user_id: str):
        """Cancel order by setting status to CANCELLED"""
        if not self.verify_ownership(user_id, order_id):
            logger.info("user %s is not the owner of order %s", user_id, order_id)
            raise UnauthorizedError(f"user {user_id} is not the owner of order {order_id}")
        self.update_order(order_id, user_id, status=OrderStatus.CANCELLED)

    def validate_pass_code(self, pass_code: str) -> bool:
        pass_code = self.repository.get_pass_code(pass_code)
        if pass_code is None:
            return False
        return pass_code.current_uses < pass_code.max_uses


    def validate_referral_code(self, referral_code: str, user_id: str) -> bool:
        referral_code_db = self.repository.get_referral_code(referral_code)
        if referral_code_db is None:
            return False
        if referral_code_db.max_uses == -1:
            # set -1 for unlimited access
            return True
        return referral_code_db.current_uses < referral_code_db.max_uses



def get_order_service(
    o_repo: OrderRepoDep, 
    p_repo: ProductRepoDep, 
    u_repo: UserRepoDep,
    cache_db: CacheDbDep
):
    return OrderService(o_repo, p_repo, u_repo, cache_db)


OrderServiceDep = Annotated[
    OrderService, Depends(get_order_service)]
