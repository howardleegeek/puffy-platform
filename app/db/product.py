from typing import List, Optional, Annotated
from sqlalchemy.orm import Session
from fastapi import Depends

from app.models.product import Product, RestrictedArea
from app.schemas.order import ProductCreate
from app.db.err import EntityDoesNotExist
from app.db.base import get_db
from app.enums import ProductType


class Product:
    def __init__(self, db: Session):
        self.db = db

    def create_product(self, product: ProductCreate) -> Product:
        db_product = Product(
            name=product.name,
            price=product.price,
            description=product.description
        )
        self.db.add(db_product)
        self.db.commit()
        self.db.refresh(db_product)
        return db_product

    def get_product(self, product_id: str) -> Product:
        product = self.db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise EntityDoesNotExist(f"Product with id {product_id} does not exist")
        return product

    def get_products(self, skip: int = 0, limit: int = 100) -> List[Product]:
        return self.db.query(Product).offset(skip).limit(limit).all()

    def get_price(self, product_id: str):
        product = self.get_product(product_id)
        return product.price
    
    def get_restricted_area(self, product_type: ProductType, country_code: str) -> Optional[RestrictedArea]:
        return self.db.query(
            RestrictedArea).filter(
                RestrictedArea.product_type == product_type, RestrictedArea.country_code == country_code).first()


def get_product_repo(db: Session = Depends(get_db)):
    return ProductRepo(db)


ProductRepoDep = Annotated[ProductRepo, Depends(get_product_repo)]
