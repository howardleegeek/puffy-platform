from typing import Optional, List
from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.order import (
    create_product,
    get_product,
    get_products,
    create_order,
    get_order,
    get_orders_by_user,
    create_payment,
    update_payment_status,
    get_payment_by_transaction
)
from app.schemas.order import (
    ProductCreate,
    OrderCreate,
    PaymentCreate,
    PaymentStatus
)
from app.db.database import get_db
from app.services.error import (
    NotFoundError,
    BadRequestError,
    ConflictError
)

class OrderService:
    def __init__(self, db: Session = Depends(get_db)):
        self.db = db

    def create_product(self, product: ProductCreate) -> dict:
        try:
            db_product = create_product(self.db, product)
            return {
                "id": db_product.id,
                "name": db_product.name,
                "price": float(db_product.price),
                "description": db_product.description
            }
        except Exception as e:
            raise BadRequestError(f"Failed to create product: {str(e)}")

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

    def list_products(self, skip: int = 0, limit: int = 100) -> List[dict]:
        products = get_products(self.db, skip, limit)
        return [{
            "id": p.id,
            "name": p.name,
            "price": float(p.price),
            "description": p.description
        } for p in products]

    def create_order(self, order: OrderCreate) -> dict:
        try:
            # Verify product exists
            get_product(self.db, order.product_id)
            
            db_order = create_order(self.db, order)
            return {
                "order_id": db_order.order_id,
                "product_id": db_order.product_id,
                "user_id": db_order.user_id,
                "created_at": db_order.created_at
            }
        except Exception as e:
            raise BadRequestError(f"Failed to create order: {str(e)}")

    def get_order(self, order_id: int) -> dict:
        try:
            order = get_order(self.db, order_id)
            return {
                "order_id": order.order_id,
                "product_id": order.product_id,
                "user_id": order.user_id,
                "created_at": order.created_at,
                "product": {
                    "id": order.product.id,
                    "name": order.product.name,
                    "price": float(order.product.price)
                }
            }
        except Exception as e:
            raise NotFoundError(f"Order not found: {str(e)}")

    def list_user_orders(self, user_id: int, skip: int = 0, limit: int = 100) -> List[dict]:
        orders = get_orders_by_user(self.db, user_id, skip, limit)
        return [{
            "order_id": o.order_id,
            "product_id": o.product_id,
            "user_id": o.user_id,
            "created_at": o.created_at
        } for o in orders]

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

    def update_payment_status(
        self,
        payment_id: int,
        status: PaymentStatus
    ) -> dict:
        try:
            payment = update_payment_status(self.db, payment_id, status)
            return {
                "id": payment.id,
                "status": payment.status,
                "updated_at": payment.updated_at
            }
        except Exception as e:
            raise BadRequestError(f"Failed to update payment status: {str(e)}")

    def get_payment_by_transaction(self, transaction_id: str) -> dict:
        try:
            payment = get_payment_by_transaction(self.db, transaction_id)
            return {
                "id": payment.id,
                "order_id": payment.order_id,
                "user_id": payment.user_id,
                "transaction_id": payment.transaction_id,
                "amount": float(payment.amount),
                "status": payment.status,
                "created_at": payment.created_at,
                "updated_at": payment.updated_at
            }
        except Exception as e:
            raise NotFoundError(f"Payment not found: {str(e)}")
