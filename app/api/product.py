from enum import Enum
from typing import Union, Optional, List
import logging
import json
import asyncio

from typing_extensions import Annotated
from contextlib import contextmanager
from fastapi import APIRouter
from fastapi import FastAPI, Depends, Request, HTTPException, WebSocket
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.error import UserError, ServerError
from app.utils import SuccessResp, SettingsDep, TgServiceDep, SolDep, TonDep
from app.plib import *
from app.ext_service import *
from app.services import * 
import app.schemas as schemas
from app.db import *


router = APIRouter(
    prefix="/product",
    tags=["Product"]
)


logger = logging.getLogger(__name__)


@router.get("/products")
def get_products(product_service: ProductServiceDep) -> List[schemas.Product]:
    try:
        return product_service.get_products()
    except Exception as err:
        print(err)
        raise ServerError.DB_ERROR.http()

    
