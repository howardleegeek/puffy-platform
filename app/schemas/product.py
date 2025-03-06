from app.schemas.base import BaseModel
from enum import Enum
from pydantic import Field
from typing import List, Optional
import decimal


class Product(BaseModel):
    id: str = Field(max_length=255, 
        description="Unique product ID", example="ubs1")
    name: str = Field(max_length=255, 
        description="Product name", example="Fluffy Teddy Bear")
    description: str = Field(max_length=512, 
        description="Product description", example="A soft and cuddly teddy bear.")
    price: decimal.Decimal     
    sm_icon_url: Optional[str] = None
    md_icon_url: Optional[str] = None
    lg_icon_url: Optional[str] = None
    image_url: Optional[str] = None
    reward_points: int = 0
    reward_referee_points: int = 0
