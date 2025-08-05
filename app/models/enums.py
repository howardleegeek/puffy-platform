from enum import StrEnum


class UserType(StrEnum):
    CITIZEN = "citizen"
    NOMAD = "nomad"


class NftStatus(strEnum):
    NEW = "new"
    PAID = "paid"
    PAYMENT_CONFIRMED = "payment_confirmed"
    MINTED = "minted"
    MINT_FAILED = "mint_failed"
    PAYMENT_EXPIRED = "payment_expired"


class OrderType(strEnum):
    NEW_ID = "new_id"
    MIGRATE_ID = "migrate_id"


class Currency(strEnum):
    USDT = "usdt"
    SOL = "sol"