from .config import Settings, get_settings
from .error import UserError, ServerError
from fastapi import FastAPI, Depends, Request, HTTPException
from pydantic import BaseModel
from app.lib import *
from app.ext_service import *
from typing_extensions import Annotated
from app.db import crud, models, schemas, engine, SessionLocal
from sqlalchemy.orm import Session
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Union, Optional, List
import decimal
import logging
import logging.handlers
from contextlib import contextmanager
from fastapi.middleware.cors import CORSMiddleware
import time
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from enum import Enum


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_tg_service():
    settings = get_settings()
    return TgService(settings.tg_bot_token)


def get_sol_sign():
    return SolSignatureVerifier()

SettingsDep = Annotated[Settings, Depends(get_settings)]
TgServiceDep = Annotated[TgService, Depends(get_tg_service)]
SolVerifierDep = Annotated[SolSignatureVerifier, Depends(get_sol_sign)]
DbDep = Annotated[Session, Depends(get_db)]
security = HTTPBearer()
settings = get_settings()
sessions = SessionDb(
    settings.redis_host, settings.redis_port, settings.redis_db)


class SuccessResp(BaseModel):
    status: str = "success"


class SessionInfo(BaseModel):
    session_id: str
    message: Optional[str] = None

    class Config:
        exclude_none = True
