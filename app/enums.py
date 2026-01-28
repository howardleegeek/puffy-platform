from enum import Enum


class OrderStatus(str, Enum):
    """Order status enumeration"""
    NEW = "new"
    PAID = "paid"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"


class ShippingStatus(str, Enum):
    """Shipping status enumeration"""
    NEW = "new"
    RENEW = "renew"
    REQUESTED = "requested"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    DENIED = "denied"
    USER_REJECTED = "user_rejected"
    PROCESSING = "processing"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"


class PaymentStatus(str, Enum):
    """Payment status enumeration"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class Currency(str, Enum):
    """Currency enumeration"""
    USDT = "USDT"
    TON = "TON"
    USD = "USD"
    USDC = "USDC"
    SOL = "SOL"


class OrderType(str, Enum):
    """Order type enumeration"""
    NORMAL = "normal"
    NFT = "nft"
    REFERRED = "referred"


class PaymentType(str, Enum):
    """Payment type enumeration"""
    CURRENCY = "currency"
    PASSCODE = "passcode"
    NFT_ELIGIBLE = "nft_eligible"


# Additional enums that might be useful
class ShippingCarrier(str, Enum):
    """Shipping carrier enumeration"""
    UPS = "ups"
    FEDEX = "fedex"
    DHL = "dhl"
    USPS = "usps"
    OTHER = "other"


class Chain(str, Enum):
    TON = "ton"
    SOL = "sol"
    ETH = "eth"
    SOON = "soon"
    BERACHAIN = "berachain"


class VmType(str, Enum):
    SVM = "svm"
    EVM = "evm"
    TVM = "tvm"
    