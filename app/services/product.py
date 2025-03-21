import logging 
import decimal
from typing import List, Optional
from typing_extensions import Annotated
from fastapi import Depends

from app.db import *
from app.db.product import Product as ProductRepo
import app.schemas as schemas 
import app.models as models
from app.services.error import *


logger = logging.getLogger(__name__)


class ProductService:

    def __init__(self, 
        repo: ProductRepo, 
    ):
        self.repository = repo

    def get_products(self) -> List[schemas.Product]:
        products_db = self.repository.get_products()
        for p in products_db:
            print("product ", p)
            print(type(p))
        return [schemas.Product.from_orm(p) for p in products_db]


def get_product_service(
    repo: ProductRepoDep, 
):
    return ProductService(repo)


ProductServiceDep = Annotated[
    ProductService, Depends(get_product_service)]

   
