"""
Adapter router -- translates frontend-expected API paths/shapes into
calls to the existing backend services.

Covers ~35 endpoints the Next.js frontend expects but the core backend
does not yet expose under the same paths or payload shapes.
"""
from typing import List, Optional, Any, Dict
from decimal import Decimal
import logging

from fastapi import APIRouter, HTTPException, Query, Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from app.error import UserError, ServerError
from app.rate_limit import limiter
from app.utils import SuccessResp, SettingsDep, SolDep
from app.services import UserServiceDep, ProductServiceDep, OrderServiceDep, TokenServiceDep
import app.schemas as schemas
from app.db import CacheDbDep
from app.dependencies import UserAuthDep
from app.enums import ProductType

router = APIRouter(tags=["Adapter"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Request / Response models used only by the adapter layer
# ---------------------------------------------------------------------------

class VerifyNestedData(BaseModel):
    signature: str
    address: str


class VerifyNestedReq(BaseModel):
    session_id: str
    data: VerifyNestedData


class DeviceQuoteReq(BaseModel):
    """Frontend DeviceQuoteRequest shape."""
    device_pass_code: Optional[str] = None
    pay_device_with: str = "usdt"
    pay_shipping_with: str = "usdt"
    referral_code: Optional[str] = None
    variant: Optional[str] = "vape"
    colorway: Optional[str] = None


class DeviceQuoteResponse(BaseModel):
    """Frontend DeviceQuoteResponse shape."""
    device_price_usdt: float = 0
    device_price_points: int = 0
    shipping_usdt: float = 0
    shipping_points: int = 0
    total_usdt: float = 0
    total_points: int = 0
    currency: str = "USDT"


class DeviceOrderLineItem(BaseModel):
    variant: str = "vape"
    colorway: str = ""
    quantity: int = 1


class DeviceOrderReq(BaseModel):
    """Frontend CreateDeviceOrderRequest shape."""
    shipping_address: Dict[str, Any]
    device_pass_code: Optional[str] = None
    pay_device_with: str = "usdt"
    pay_shipping_with: str = "usdt"
    referral_code: Optional[str] = None
    variant: Optional[str] = "vape"
    colorway: Optional[str] = None
    line_items: Optional[List[DeviceOrderLineItem]] = None


class CreateOrderResponse(BaseModel):
    """Frontend CreateDeviceOrderResponse / CreatePodsOrderResponse shape."""
    order_id: str
    status: str = "created"
    payment_url: Optional[str] = None


class PodsLineItem(BaseModel):
    flavor: str
    nicotine: str
    quantity: int = 1


class PodsOrderReq(BaseModel):
    """Frontend CreatePodsOrderRequest shape."""
    line_items: List[PodsLineItem]
    shipping_address: Dict[str, Any]
    referral_code: Optional[str] = None


class UpdateEmailReq(BaseModel):
    email: str


class EmailCodeReq(BaseModel):
    email: str
    code: Optional[str] = None


class UpdateWalletReq(BaseModel):
    address: str


class ValidateCodeReq(BaseModel):
    code: str


class PromoteCompleteResp(BaseModel):
    nft_address: Optional[str] = None
    status: Optional[str] = None


class EligibleFirstReq(BaseModel):
    address: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VARIANT_PRODUCT_MAP = {"vape": "phantom-vape", "fresh": "phantom-fresh"}


async def _resolve_product_id(variant: str, product_service: ProductServiceDep) -> str:
    """Map a frontend variant name to an actual product_id."""
    # Direct map first
    product_id = VARIANT_PRODUCT_MAP.get(variant.lower())
    if product_id:
        product = product_service.get_product(product_id)
        if product:
            return product_id

    # Fallback: search all products for a match
    products = product_service.get_products(limit=100)
    for p in products:
        if variant.lower() in p.id.lower() or variant.lower() in p.name.lower():
            return p.id

    # Last resort: return the variant as-is (will fail at order creation if invalid)
    return variant


def _map_shipping_address(addr: Dict[str, Any]) -> schemas.ShippingAddress:
    """Map frontend address fields to backend ShippingAddress schema."""
    return schemas.ShippingAddress(
        name=addr.get("name"),
        email=addr.get("email"),
        phone_number=addr.get("phone") or addr.get("phone_number"),
        address_line_1=addr.get("line1") or addr.get("address_line_1"),
        address_line_2=addr.get("line2") or addr.get("address_line_2"),
        city=addr.get("city"),
        state=addr.get("state"),
        postal_code=addr.get("postal_code"),
        country=addr.get("country"),
    )


async def _resolve_pods_product_id(
    flavor: str, nicotine: str, product_service: ProductServiceDep
) -> str:
    """Search products for a pods product matching flavor + nicotine."""
    candidates = [
        f"pods-{flavor}-{nicotine}",
        f"{flavor}-{nicotine}",
        f"pods-{flavor.lower()}-{nicotine.lower()}",
        f"{flavor.lower()}-{nicotine.lower()}",
    ]
    for candidate in candidates:
        product = product_service.get_product(candidate)
        if product:
            return candidate

    # Fallback: search all products
    products = product_service.get_products(limit=100)
    flavor_l = flavor.lower()
    nicotine_l = nicotine.lower()
    for p in products:
        pid = p.id.lower()
        pname = p.name.lower()
        if flavor_l in pid and nicotine_l in pid:
            return p.id
        if flavor_l in pname and nicotine_l in pname:
            return p.id

    # Return best-guess id (will fail at order service if invalid)
    return f"pods-{flavor.lower()}-{nicotine.lower()}"


def _map_user_to_frontend(user: schemas.User) -> Dict[str, Any]:
    """Map backend User schema to the shape the frontend expects."""
    return {
        "user_id": user.id,
        "wallet_address": user.address,
        "wallet_address_hex": user.address_hex or "",
        "eth_wallet_address": "",
        "ton_wallet_address": "",
        "chain": "SOL",
        "points": user.balance.points if user.balance else 0,
        "referral_code": user.referral_code.referral_code if user.referral_code else None,
        "twitter_id": user.twitter_id,
        "twitter_name": user.twitter_name,
        "twitter_icon_url": None,
        "twitter_locked": False,
        "email": None,
        "nfts": [],
        "eligibles": [],
        "user_activities": [],
        "products": [],
    }


# =========================================================================
#  P0 -- Auth adapters
# =========================================================================

@router.get("/sign-in")
@limiter.limit("10/minute")
def adapter_sign_in(request: Request, cache_db: CacheDbDep) -> schemas.SessionInfo:
    """Alias for /user/sign-in -- frontend calls GET /sign-in directly."""
    from app.api.user import sign_in_user
    return sign_in_user(request=request, cache_db=cache_db)


@router.post("/verify")
@limiter.limit("10/minute")
def adapter_verify(
    request: Request,
    req: VerifyNestedReq,
    cache_db: CacheDbDep,
    sol: SolDep,
    user_service: UserServiceDep,
    token_service: TokenServiceDep,
):
    """
    Frontend sends nested { session_id, data: { signature, address } }.
    Backend expects flat { session_id, address, signature }.
    """
    from app.api.user import UserVerify, verify_user

    flat = UserVerify(
        session_id=req.session_id,
        address=req.data.address,
        signature=req.data.signature,
    )
    return verify_user(
        request=request,
        req=flat,
        cache_db=cache_db,
        sol=sol,
        user_service=user_service,
        token_service=token_service,
    )


# =========================================================================
#  P0 -- User info adapter
# =========================================================================

@router.get("/user/info")
def adapter_user_info(
    user: UserAuthDep,
    user_service: UserServiceDep,
):
    """Map backend User to the shape the frontend /user/info expects."""
    user_obj = user_service.get_user(id=user.id)
    if user_obj is None:
        raise UserError.USER_NOT_FOUND.http()
    return _map_user_to_frontend(user_obj)


# =========================================================================
#  P0 -- User profile adapters
# =========================================================================

@router.post("/user/email")
def adapter_update_email(
    req: UpdateEmailReq,
    user: UserAuthDep,
    user_service: UserServiceDep,
) -> SuccessResp:
    """Update user email."""
    try:
        user_service.update_user(user_id=user.id, email=req.email)
        return SuccessResp()
    except Exception as err:
        logger.error("adapter update email failed: %s", err)
        raise ServerError.DB_ERROR.http()


@router.post("/user/email/send-code")
def adapter_email_send_code(req: UpdateEmailReq, user: UserAuthDep):
    """Stub -- email verification code sending."""
    return {"success": True, "message": "Code sent (stub)"}


@router.post("/user/email/verify-code")
def adapter_email_verify_code(req: EmailCodeReq, user: UserAuthDep):
    """Stub -- email verification code validation."""
    return {"success": True, "message": "Verified (stub)"}


@router.post("/user/update-eth-wallet")
def adapter_update_eth_wallet(
    req: UpdateWalletReq,
    user: UserAuthDep,
) -> SuccessResp:
    """Stub -- ETH wallet update."""
    return SuccessResp()


@router.post("/user/update-ton-wallet")
def adapter_update_ton_wallet(
    req: UpdateWalletReq,
    user: UserAuthDep,
) -> SuccessResp:
    """Stub -- TON wallet update."""
    return SuccessResp()


@router.get("/user/twitter-lock")
def adapter_twitter_lock(user: UserAuthDep):
    """Stub -- Twitter lock status."""
    return {"locked": False}


# =========================================================================
#  P1 -- Device purchase adapters
# =========================================================================

@router.get("/device-pass/summary")
def adapter_device_pass_summary(
    user: UserAuthDep,
    user_service: UserServiceDep,
):
    """Check user's pass-code availability. Frontend expects { available: number }."""
    user_obj = user_service.get_user(id=user.id)
    available = 0
    if user_obj and user_obj.pass_code:
        available = max(0, user_obj.pass_code.max_uses - user_obj.pass_code.current_uses)
    return {"available": available}


@router.post("/device-pass")
def adapter_create_device_pass(user: UserAuthDep):
    """Stub -- create a device pass code."""
    return {"code": "STUB-PASS-CODE"}


@router.post("/device-pass/validate")
def adapter_validate_device_pass(
    req: ValidateCodeReq,
    user: UserAuthDep,
    order_service: OrderServiceDep,
):
    """Translate { code } to order_service.validate_passcode(code)."""
    valid = order_service.validate_passcode(req.code)
    return {"valid": valid}


@router.post("/device/quote")
async def adapter_device_quote(
    req: DeviceQuoteReq,
    user: UserAuthDep,
    product_service: ProductServiceDep,
    order_service: OrderServiceDep,
) -> DeviceQuoteResponse:
    """Build a dry-run order from variant. Returns frontend-expected quote shape."""
    product_id = await _resolve_product_id(req.variant or "vape", product_service)

    # Use a dummy shipping address for quote calculation
    dummy_shipping = schemas.ShippingAddress(
        name="Quote", email="quote@example.com",
        address_line_1="N/A", city="N/A", country="US", postal_code="00000",
    )

    order_create = schemas.OrderCreate(
        shipping_address=dummy_shipping,
        order_items=[schemas.OrderItemCreate(product_id=product_id, qty=1)],
        referral_code=req.referral_code,
        pass_code=req.device_pass_code,
    )

    try:
        order = order_service.dry_run_create_order(user, order_create)
        device_price = float(order.price or 0)
        shipping = float(order.shipping_fee or 0)
        return DeviceQuoteResponse(
            device_price_usdt=device_price,
            device_price_points=0,
            shipping_usdt=shipping,
            shipping_points=0,
            total_usdt=float(order.total_amount or 0),
            total_points=0,
            currency="USDT",
        )
    except Exception as err:
        logger.error("device quote failed: %s", err)
        raise HTTPException(status_code=400, detail=str(err))


@router.post("/device/orders")
async def adapter_device_orders(
    req: DeviceOrderReq,
    user: UserAuthDep,
    product_service: ProductServiceDep,
    order_service: OrderServiceDep,
) -> CreateOrderResponse:
    """Translate variant/colorway/line_items to OrderCreate with product_ids."""
    shipping = _map_shipping_address(req.shipping_address)

    order_items = []
    if req.line_items:
        for li in req.line_items:
            product_id = await _resolve_product_id(li.variant, product_service)
            order_items.append(schemas.OrderItemCreate(product_id=product_id, qty=li.quantity))
    else:
        # Single item from top-level variant
        product_id = await _resolve_product_id(req.variant or "vape", product_service)
        order_items.append(schemas.OrderItemCreate(product_id=product_id, qty=1))

    order_create = schemas.OrderCreate(
        shipping_address=shipping,
        order_items=order_items,
        referral_code=req.referral_code,
        pass_code=req.device_pass_code,
    )

    try:
        order = order_service.create_order(user, order_create)
        return CreateOrderResponse(
            order_id=order.id,
            status=order.status.value.lower() if order.status else "created",
        )
    except Exception as err:
        logger.error("device order failed: %s", err)
        raise HTTPException(status_code=400, detail=str(err))


# =========================================================================
#  P1 -- Pods purchase adapter
# =========================================================================

@router.post("/pods/orders")
async def adapter_pods_orders(
    req: PodsOrderReq,
    user: UserAuthDep,
    product_service: ProductServiceDep,
    order_service: OrderServiceDep,
) -> CreateOrderResponse:
    """Translate line_items (flavor+nicotine+quantity) to OrderCreate."""
    shipping = _map_shipping_address(req.shipping_address)

    order_items = []
    for li in req.line_items:
        product_id = await _resolve_pods_product_id(li.flavor, li.nicotine, product_service)
        order_items.append(schemas.OrderItemCreate(product_id=product_id, qty=li.quantity))

    order_create = schemas.OrderCreate(
        shipping_address=shipping,
        order_items=order_items,
        referral_code=req.referral_code,
    )

    try:
        order = order_service.create_order(user, order_create)
        return CreateOrderResponse(
            order_id=order.id,
            status=order.status.value.lower() if order.status else "created",
        )
    except Exception as err:
        logger.error("pods order failed: %s", err)
        raise HTTPException(status_code=400, detail=str(err))


# =========================================================================
#  P2 -- Campaign stubs (18 endpoints)
# =========================================================================

@router.get("/campaigns")
def adapter_campaigns():
    """Stub -- list campaigns."""
    return []


@router.get("/campaigns/{campaign}")
def adapter_campaign_detail(campaign: str):
    """Stub -- single campaign info. Returns shape frontend expects."""
    return {
        "campaign_id": 0,
        "name": campaign,
        "description": "Campaign not available",
        "collection_address": "",
        "is_ready": False,
        "is_active": False,
        "eligible_methods": [],
        "campaign_activities": [],
        "campaign_promotions": [],
        "start_date": None,
        "end_date": None,
    }


@router.get("/campaigns/{campaign}/check-eligible")
def adapter_campaign_check_eligible(campaign: str, wallet: Optional[str] = None):
    """Stub -- campaign eligibility check. Frontend sends wallet as query param."""
    return {"is_eligible": False, "msg": "Campaign system not yet available"}


@router.get("/campaigns/{campaign}/check-eligible-dryrun")
def adapter_campaign_check_eligible_dryrun(campaign: str, wallet: Optional[str] = None):
    """Stub -- campaign eligibility dry-run."""
    return {"is_eligible": False, "msg": "Campaign system not yet available"}


@router.get("/campaigns/{campaign}/info")
def adapter_campaign_info(
    campaign: str,
    user: UserAuthDep,
    user_service: UserServiceDep,
):
    """Stub -- campaign user info (reuse _map_user_to_frontend)."""
    user_obj = user_service.get_user(id=user.id)
    if user_obj is None:
        raise UserError.USER_NOT_FOUND.http()
    return _map_user_to_frontend(user_obj)


@router.get("/campaigns/{campaign}/p")
def adapter_campaign_products(campaign: str):
    """Stub -- campaign products."""
    return []


@router.get("/campaigns/{campaign}/referral-relation")
def adapter_campaign_referral_relation(campaign: str, user: UserAuthDep):
    """Stub -- campaign referral relations."""
    return []


@router.post("/campaigns/{campaign}/referral")
def adapter_campaign_referral(campaign: str, user: UserAuthDep) -> SuccessResp:
    """Stub -- submit campaign referral."""
    return SuccessResp()


@router.get("/campaigns/{campaign}/referral-dryrun")
def adapter_campaign_referral_dryrun(campaign: str, user: UserAuthDep) -> SuccessResp:
    """Stub -- campaign referral dry-run."""
    return SuccessResp()


@router.get("/campaigns/{campaign}/promotion/{promotion_id}/promote-complete")
def adapter_promote_complete(
    campaign: str, promotion_id: str, user: UserAuthDep
) -> PromoteCompleteResp:
    """Stub -- promote complete status."""
    return PromoteCompleteResp()


@router.post("/campaigns/{campaign}/promotion/{promotion_id}/promote-mint-gas")
def adapter_promote_mint_gas(
    campaign: str, promotion_id: str, user: UserAuthDep
) -> SuccessResp:
    """Stub -- promote mint gas."""
    return SuccessResp()


@router.get("/campaigns/{campaign}/promotion/{promotion_id}/already-paid")
def adapter_already_paid(campaign: str, promotion_id: str, user: UserAuthDep):
    """Stub -- already paid check."""
    return {"already_paid": False}


@router.get("/campaigns/{campaign_id}/eligible-sign-in")
@limiter.limit("10/minute")
def adapter_eligible_sign_in(
    campaign_id: str,
    request: Request,
    cache_db: CacheDbDep,
) -> schemas.SessionInfo:
    """Reuse sign_in_user for campaign-scoped sign-in."""
    from app.api.user import sign_in_user
    return sign_in_user(request=request, cache_db=cache_db)


@router.post("/campaigns/{campaign_id}/eligible-verify")
@limiter.limit("10/minute")
def adapter_eligible_verify(
    campaign_id: str,
    request: Request,
    req: VerifyNestedReq,
    cache_db: CacheDbDep,
    sol: SolDep,
    user_service: UserServiceDep,
    token_service: TokenServiceDep,
):
    """Reuse verify flow with nested->flat translation for campaign scope."""
    from app.api.user import UserVerify, verify_user

    flat = UserVerify(
        session_id=req.session_id,
        address=req.data.address,
        signature=req.data.signature,
    )
    return verify_user(
        request=request,
        req=flat,
        cache_db=cache_db,
        sol=sol,
        user_service=user_service,
        token_service=token_service,
    )


@router.get("/campaigns/{campaign}/discord-auth-code")
def adapter_discord_auth_code(campaign: str, user: UserAuthDep):
    """Stub -- Discord auth code."""
    return {"code": ""}


@router.post("/campaigns/{campaign}/discord-auth")
def adapter_discord_auth(campaign: str, user: UserAuthDep) -> SuccessResp:
    """Stub -- Discord auth."""
    return SuccessResp()


@router.post("/campaigns/{campaign}/discord-auth-dryrun")
def adapter_discord_auth_dryrun(campaign: str, user: UserAuthDep) -> SuccessResp:
    """Stub -- Discord auth dry-run."""
    return SuccessResp()


@router.get("/group-campaigns/{group_id}")
def adapter_group_campaigns(group_id: str):
    """Stub -- list campaigns in a group."""
    return []


# =========================================================================
#  P2 -- Global stubs
# =========================================================================

@router.get("/referral-relation")
def adapter_referral_relation(user: UserAuthDep):
    """Stub -- global referral relations."""
    return []


@router.post("/eligible-first")
def adapter_eligible_first(req: EligibleFirstReq):
    """Stub -- first-time eligibility check."""
    return {"req": req.model_dump(), "campaigns": [], "token": None}
