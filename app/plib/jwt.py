import jwt
import time
import logging
from app.db import schemas, models
from typing import Optional

logger = logging.getLogger("up")


def gen_token_wallet(wallet: models.Wallet, secret: str, exp: int = 86400) -> str:
    payload = {
        "id": wallet.id,
        "address": wallet.address,
        "exp": int(time.time() + exp),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def gen_token_user(user: models.User, secret: str, exp: int = 86400) -> str:
    payload = {
        "id": user.id,
        "email": user.email,
        "exp": int(time.time() + exp),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def parse_token_wallet(token: Optional[str], secret: str) -> Optional[schemas.Wallet]:
    if token is None:
        logger.info("wallet token is None, skip parsing")
        return None
    try:
        # in case token is "Bearer token"
        if " " in token:
            token = token.split(" ")[1]
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        return schemas.Wallet(
            id=payload.get("id"),
            address_b64=payload.get("address")
        )
    except jwt.ExpiredSignatureError:
        logger.info("expired token %s", token)
        return None
    except jwt.InvalidTokenError:
        logger.info("invalid token %s", token)
        return None
    except Exception as err:
        logger.error("parse token error %s %s", token, err)
        return None


def parse_token_user(token: str, secret: str) -> Optional[schemas.User]:
    try:
        # in case token is "Bearer token"
        if " " in token:
            token = token.split(" ")[1]
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        return schemas.User(
            id=payload.get("id"),
            email=payload.get("email")
        )
    except jwt.ExpiredSignatureError:
        logger.info("expired token %s", token)
        return None
    except jwt.InvalidTokenError:
        logger.info("invalid token %s", token)
        return None
    except Exception as err:
        logger.error("parse token error %s %s", token, err)
        return None


