from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Optional
import datetime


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
    domain: str
    network: int
    ton_key: str
    ton_api: str
    ton_taker_address: str
    ton_jetton_address: str
    sender_account: str
    sender_key: str
    id_exp: int
    nft_fee: float
    gecko_key: str
    test_net: bool
    twitter_id: str
    twitter_secret: str
    twitter_redirect_url: str
    twitter_api_token: str
    tweet: int
    snap_date: datetime.datetime
    mixpay_id: str
    mixpay_settle_asset: str
    da_url: str
    manifest_url: str
    doc_api_key: str
    doc_id: str
    mint_url: str
    mint_key: str
    sol_key: str

    model_config = SettingsConfigDict(env_file=".env")


@lru_cache
def get_settings() -> Settings:
    print("#########settings", Settings())
    s = Settings()
    return s
