from typing import Optional, List
from sqlalchemy.orm import Session

from app.models.order import Product, Order, Payment
from app.schemas.order import (
    ProductCreate, 
    OrderCreate,
    PaymentCreate,
    PaymentStatus
)
from app.db.err import EntityDoesNotExist

def create_product(db: Session, product: ProductCreate) -> Product:
    db_product = Product(
        name=product.name,
        price=product.price,
        description=product.description
    )
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product

def get_product(db: Session, product_id: int) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise EntityDoesNotExist(f"Product with id {product_id} does not exist")
    return product

def get_products(db: Session, skip: int = 0, limit: int = 100) -> List[Product]:
    return db.query(Product).offset(skip).limit(limit).all()

def create_order(db: Session, order: OrderCreate) -> Order:
    db_order = Order(
        product_id=order.product_id,
        user_id=order.user_id
    )
    db.add(db_order)
    db.commit()
    db.refresh(db_order)
    return db_order

def get_order(db: Session, order_id: int) -> Order:
    order = db.query(Order).filter(Order.order_id == order_id).first()
    if not order:
        raise EntityDoesNotExist(f"Order with id {order_id} does not exist")
    return order

def get_orders_by_user(db: Session, user_id: int, skip: int = 0, limit: int = 100) -> List[Order]:
    return db.query(Order)\
        .filter(Order.user_id == user_id)\
        .offset(skip)\
        .limit(limit)\
        .all()

def create_payment(db: Session, payment: PaymentCreate) -> Payment:
    db_payment = Payment(
        user_id=payment.user_id,
        order_id=payment.order_id,
        transaction_id=payment.transaction_id,
        amount=payment.amount,
        status=payment.status
    )
    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)
    return db_payment

def update_payment_status(
    db: Session, 
    payment_id: int, 
    status: PaymentStatus
) -> Payment:
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise EntityDoesNotExist(f"Payment with id {payment_id} does not exist")
    
    payment.status = status
    db.commit()
    db.refresh(payment)
    return payment

def get_payment_by_transaction(db: Session, transaction_id: str) -> Payment:
    payment = db.query(Payment)\
        .filter(Payment.transaction_id == transaction_id)\
        .first()
    if not payment:
        raise EntityDoesNotExist(
            f"Payment with transaction id {transaction_id} does not exist"
        )
    return payment
