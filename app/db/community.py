import logging 
from typing import List, Optional
from typing_extensions import Annotated

from sqlalchemy.orm import Session
from fastapi import Depends
from sqlalchemy import select

import app.models as models
import app.schemas as schemas 
from app.db.err import *
from app.db.base import get_db


logger = logging.getLogger(__name__)


class Community:

    def __init__(self, db: Session = Depends(get_db)):
        self.db = db

    def get_communities(self) -> List[models.Community]:
        return self.db.scalars(select(models.Community)).unique().all()


def get_community_repo(db: Session = Depends(get_db)):
    return Community(db)


CommunityRepoDep = Annotated[Community, Depends(get_community_repo)]


