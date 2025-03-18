from app.schemas.base import BaseModel
from enum import Enum
from pydantic import Field
from typing import List, Optional
import decimal
from datetime import datetime


class Community(BaseModel):
    id: Optional[int] = Field(max_length=255, default=0)
    name: Optional[str] = Field(max_length=255, default=None)
    collection_address: Optional[str] = Field(max_length=255, default=None)
    chain: Optional[str] = Field(max_length=255, default=None)
    
    class Config:
        from_attributes = True
