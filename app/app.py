from .config import Settings, get_settings
from .error import UserError, ServerError
from .utils import SettingsDep
from .user import router as user_router
from .wallet import router as wallet_router
from fastapi import FastAPI, Depends, Request, HTTPException
from pydantic import BaseModel
from app.nflib import *
from app.db import crud, models, schemas, engine, SessionLocal
import logging
import logging.handlers
from contextlib import contextmanager
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from fastapi import APIRouter
import os


def start_app():
    app = FastAPI(swagger_ui_parameters={"syntaxHighlight": False}, openapi_url="/np1doc/openapi.json")
    app.mount("/videos", StaticFiles(directory="videos"), name="static")
    app.include_router(user_router)
    app.include_router(wallet_router)
    settings = get_settings()
    if settings.env == "DEV":
        origins = ["*"]  # Replace "*" with specific origins if needed
        app.add_middleware(
            CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"]
        )
    models.Base.metadata.create_all(bind=engine)
    return app


app = start_app()
load_dotenv()


def get_logger(n):
    pid = os.getpid()
    alogger = logging.getLogger(n)
    alogger.setLevel(logging.DEBUG)
    fhandler = logging.handlers.RotatingFileHandler(
        f'logs/{n}-{pid}.log', mode='a', encoding='utf-8', maxBytes=6000000, backupCount=2)
    fmt = logging.Formatter(
        '{asctime} {process} {filename}:{lineno} {name} {levelname:8s} {message}', style='{')
    fhandler.setFormatter(fmt)
    alogger.addHandler(fhandler)
    shandler = logging.StreamHandler()
    shandler.setFormatter(fmt)
    alogger.addHandler(shandler)
    return alogger


logger = get_logger(__name__)
