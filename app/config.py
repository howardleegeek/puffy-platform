from functools import lru_cache
from typing import Optional
import datetime

from typing_extensions import Annotated
from pydantic_settings import BaseSettings, SettingsConfigDict
from fastapi import Depends


class Settings(BaseSettings):
    env: str = "DEV"
    db_host: str
    db_user: str
    db_passwd: str
    db_name: str
    db_pool_size: int
    redis_host: str
    redis_port: int
    redis_db: int
    # # jwt secret
    secret: str
    id_exp: int
    ton_api_key: str
    ton_api_url: str
    sender_account: str
    sender_key: str
    twitter_id: str
    twitter_secret: str
    twitter_redirect_url: str
    twitter_api_token: str
    sol_key: str
    mixpay_id: str
    mixpay_settle_asset: str
    mint_url: str
    mint_key: str
    sol_api_url: str
    nft_api_url: str
    nft_api_token: str 

    model_config = SettingsConfigDict(env_file=".env")


@lru_cache
def get_settings() -> Settings:
    print("#########settings", Settings())
    s = Settings()
    return s


SettingsDep = Annotated[Settings, Depends(get_settings)]
