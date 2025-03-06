import logging 
from typing import List, Optional
import decimal 

from sqlalchemy.orm import Session

import app.models as models
import app.schemas as schemas 
from app.db.base import get_db


def get_product_repo(db: Session = Depends(get_db)):
    return Product(db)

class Product:

    def __init__(self, db: Session = Depends(get_db)):
        self.db = db

    def get_product(self, product_id: str) -> models.Product:
        return self.db.get(models.Product, product_id)
    
    def get_price(self, product_id: str) -> decimal.Decimal:
        return self.db.get(models.Product, product_id).price

    def get_products(self) -> List[models.Product]:
        return self.db.scalars(select(models.Product)).unique().all()

    def create_product(self, product: schemas.Product) -> models.Product:
        db_product = models.Product(**product.dict())
        self.db.add(db_product)
        self.db.commit()
        self.db.refresh(db_product)
        return db_product

    