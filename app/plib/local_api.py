import logging
import decimal
import requests
from app.schemas.nft import NftCollectionMeta


logger = logging.getLogger(__name__)


def get_payment_on_chain(user, transaction_hash):
    try:
        logger.info("get payment on chain for %s", transaction_hash)
        # call blockchain api to get payment status
        # return payment status
        return True
    except Exception as err:
        logger.error("get payment on chain failed %s", err)
        return None


def get_proxy_price(url) -> float:
    try:
        # call proxy api to get price
        # return price
        return 5.4
    except Exception as err:
        logger.error("get proxy price failed %s", err)
        return 0


def get_collection_meta(url, token, collection_meta_id) -> NftCollectionMeta:
    try:
        resp = requests.get(f"{url}/{collection_meta_id}", headers={"Authorization": token})
        if resp.status_code not in [200, 201]:
            return None 
        result = resp.json()
        return NftCollectionMeta.model_validate(result)
    except Exception as err:
        logger.error("get collection metadata failed %s", err)
        return None 