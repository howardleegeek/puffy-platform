from typing import Optional, List
from fastapi import Depends
from sqlalchemy.orm import Session

from app.db import *
from app.db.cache import CacheDb
from app.db.order import Order as OrderRepo
from app.db.product import Product as ProductRepo
from app.db.wallet import Wallet as WalletRepo
from app.db.community import Community as CommunityRepo
import app.schemas as schemas 
import app.models as models
from app.services.error import *
from app.enums import OrderStatus


logger = logging.getLogger(__name__)


class OrderService:
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db

    def __init__(self, 
        repo: OrderRepo, 
        product_db: ProductRepo,
        cache_db: CacheDb
    ):
        self.repository = repo
        self.product_db = product_db
        self.wallet_db = wallet_db
        self.cache_db = cache_db

    def get_product(self, product_id: int) -> dict:
        try:
            product = get_product(self.db, product_id)
            return {
                "id": product.id,
                "name": product.name,
                "price": float(product.price),
                "description": product.description
            }
        except Exception as e:
            raise NotFoundError(f"Product not found: {str(e)}")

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
        # Check if sum of all items' limit_per_order exceeds 1
        total_limit = 0
        for item in order.items:
            product_db = self.product_db.get_product(item.product_id)
            if product_db:
                total_limit += product_db.limit_per_order
        return total_limit <= 1

    def verify_ownership(self, user_id: str, order_id: str) -> bool:
        order = self.get_order(id=order_id)
        if order is None:
            return False
        return order.user_id == user_id

    def create_payment(self, payment: PaymentCreate) -> dict:
        try:
            # Verify order exists
            get_order(self.db, payment.order_id)
            
            db_payment = create_payment(self.db, payment)
            return {
                "id": db_payment.id,
                "order_id": db_payment.order_id,
                "user_id": db_payment.user_id,
                "transaction_id": db_payment.transaction_id,
                "amount": float(db_payment.amount),
                "status": db_payment.status,
                "created_at": db_payment.created_at
            }
        except Exception as e:
            raise BadRequestError(f"Failed to create payment: {str(e)}")

    def create_payment(self, 
        user_id: str,
        order_id: str, 
        transaction_id: str):
        if not self.verify_ownership(user_id, order_id):
            logger.info("user %s is not the owner of order %s", user_id, order_id)
            raise UnauthorizedError(f"user {user_id} is not the owner of order {order_id}")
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
    w_repo: WalletRepoDep,
    cache_db: CacheDbDep
):
    return OrderService(o_repo, p_repo, w_repo, cache_db)


OrderServiceDep = Annotated[
    OrderService, Depends(get_order_service)]
