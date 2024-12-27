import requests
import logging
import time
from functools import lru_cache
from typing import Optional
from app.db import schemas

logger = logging.getLogger("up")


def get_ton_price(gecko_key: str) -> schemas.CoinPrice:
    prices = get_all_prices(gecko_key)
    if prices is None:
        return None
    return prices.ton
    

def get_all_prices(gecko_key: str) -> Optional[schemas.CoinPrices]:
    ttl = round(time.time() / 60)
    coins = {
        "the-open-network": "ton",
        "bitcoin": "btc",
        "ethereum": "eth"
    }
    coin_lst = ",".join(coins.keys())
    result = get_coin_price_ttl(coin_lst, gecko_key, ttl)
    try:
        #logger.info("result %s", result)
        ton_price = _parse_coin_price(result.get("the-open-network"))
        btc_price = _parse_coin_price(result.get("bitcoin"))
        eth_price = _parse_coin_price(result.get("ethereum"))
        if ton_price and btc_price and eth_price:
            return schemas.CoinPrices(
                ton=ton_price,
                btc=btc_price,
                eth=eth_price
            )
        return None
    except Exception as err:
        logger.error("parsing price api result failed %s", err)
        return None

def _parse_coin_price(result: dict) -> Optional[schemas.CoinPrice]:
    try:
        return schemas.CoinPrice(
            price=result.get("usd"),
            change_in_last24=result.get("usd_24h_change")
        )
    except Exception as err:
        logger.error("parsing price api result failed %s", err)
        return None



@lru_cache(maxsize=128)
def get_coin_price_ttl(coin_id: str, gecko_key: str, ttl: int) -> float:
    url = "https://pro-api.coingecko.com/api/v3/simple/price"
    params = {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_24hr_change": "true" 
    }
    headers = {
        "x-cg-pro-api-key": gecko_key
    }
    response = requests.get(url, params=params, headers=headers)
    logger.info("get_current_coin_price %s", response)
    if response.status_code != 200:
        return {}
    try:
        return response.json()
    except Exception as err:
        logger.error("getting ton price failed %s", err)
        return {}

