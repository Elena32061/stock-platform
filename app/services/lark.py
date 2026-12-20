from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import time
from urllib.parse import urlparse

from app.config import LARK_WEBHOOK_SECRET, LARK_WEBHOOK_URL
from app.services.http import get_http_client

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(LARK_WEBHOOK_URL)


def _webhook_allowed(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return False
    host = parsed.netloc.lower()
    return host.endswith(".feishu.cn") or host.endswith(".larksuite.com") or host in {
        "open.feishu.cn",
        "open.larksuite.com",
    }


def _sign(secret: str, timestamp: str) -> str:
    string_to_sign = f"{timestamp}\n{secret}"
    digest = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


async def send_message(text: str) -> bool:
    """Send a text message via Lark/Feishu custom bot webhook.

    Returns False and skips silently when the webhook is unset.
    """
    if not LARK_WEBHOOK_URL:
        return False
    if not _webhook_allowed(LARK_WEBHOOK_URL):
        logger.warning("Lark webhook URL is not a supported HTTPS Feishu/Lark endpoint")
        return False

    payload: dict = {
        "msg_type": "text",
        "content": {"text": text},
    }
    if LARK_WEBHOOK_SECRET:
        timestamp = str(int(time.time()))
        payload["timestamp"] = timestamp
        payload["sign"] = _sign(LARK_WEBHOOK_SECRET, timestamp)

    try:
        resp = await get_http_client().post(LARK_WEBHOOK_URL, json=payload)
        if resp.status_code != 200:
            logger.warning("Lark webhook returned HTTP %s", resp.status_code)
            return False
        data = resp.json() if resp.content else {}
        # Feishu success: {"StatusCode":0} or {"code":0}
        if isinstance(data, dict):
            code = data.get("code", data.get("StatusCode", 0))
            if code not in (0, "0", None):
                logger.warning("Lark webhook rejected the message")
                return False
        return True
    except Exception:
        logger.warning("Lark webhook request failed")
        return False


async def send_price_alert(
    ticker: str,
    current_price: float,
    change_pct: float | None,
    direction: str,
    target_price: float,
    message: str = "",
) -> bool:
    """Send a formatted price alert. Skips when Lark is not configured."""
    if not is_configured():
        return False

    arrow = "\u2b06\ufe0f" if direction == "above" else "\u2b07\ufe0f"
    action = "\u89e6\u53ca\u51cf\u4ed3\u4ef7\u4f4d" if direction == "above" else "\u89e6\u53ca\u52a0\u4ed3\u4ef7\u4f4d"
    change_str = f"{change_pct:+.1f}%" if change_pct is not None else "--"

    text = (
        f"{arrow} {ticker} {action}\n"
        f"\u5f53\u524d\u4ef7: ${current_price:.2f} | \u65e5\u6da8\u8dcc: {change_str}\n"
        f"\u76ee\u6807\u4ef7: ${target_price:.2f}"
    )
    if message:
        text += f"\n\u5907\u6ce8: {message}"

    return await send_message(text)
