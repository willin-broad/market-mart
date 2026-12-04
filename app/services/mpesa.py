import base64
import logging
from datetime import datetime
from typing import Any, Dict

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


def _make_password(shortcode: str, passkey: str) -> tuple[str, str]:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    raw = shortcode + passkey + timestamp
    password = base64.b64encode(raw.encode()).decode()
    return password, timestamp


async def generate_access_token() -> str:
    cfg = get_settings()
    url = f"{cfg.MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, auth=(cfg.MPESA_CONSUMER_KEY, cfg.MPESA_CONSUMER_SECRET))
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise ValueError("M-Pesa did not return an access token")
    logger.debug("M-Pesa access token acquired")
    return token


async def initiate_stk_push(
    phone: str,
    amount: str,
    transaction_db_id: int,
    callback_url: str,
) -> Dict[str, Any]:
    cfg = get_settings()
    access_token = await generate_access_token()
    password, timestamp = _make_password(cfg.MPESA_SHORTCODE, cfg.MPESA_PASSKEY)

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "BusinessShortCode": cfg.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone,
        "PartyB": cfg.MPESA_SHORTCODE,
        "PhoneNumber": phone,
        "CallBackURL": callback_url,
        "AccountReference": f"Transaction_{transaction_db_id}",
        "TransactionDesc": "Payment for services",
    }

    url = f"{cfg.MPESA_BASE_URL}/mpesa/stkpush/v1/processrequest"
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        logger.error("STK push failed: %s %s", resp.status_code, resp.text)
        raise httpx.HTTPStatusError(
            f"STK push error {resp.status_code}", request=resp.request, response=resp
        )

    logger.info("STK push initiated for transaction %s", transaction_db_id)
    return resp.json()
