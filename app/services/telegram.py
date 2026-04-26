from __future__ import annotations
import httpx
from app.config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


async def send_message(text: str, parse_mode: str = "HTML") -> bool:
    """Send a message via Telegram Bot API."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload)
            return resp.status_code == 200
    except Exception:
        return False


async def send_price_alert(
    ticker: str,
    current_price: float,
    change_pct: float | None,
    direction: str,
    target_price: float,
    message: str = "",
) -> bool:
    """Send a formatted price alert."""
    arrow = "\u2b06\ufe0f" if direction == "above" else "\u2b07\ufe0f"
    action = "\u89e6\u53ca\u51cf\u4ed3\u4ef7\u4f4d" if direction == "above" else "\u89e6\u53ca\u52a0\u4ed3\u4ef7\u4f4d"
    change_str = f"{change_pct:+.1f}%" if change_pct is not None else "--"

    text = (
        f"{arrow} <b>{ticker} {action}</b>\n"
        f"\u5f53\u524d\u4ef7: ${current_price:.2f} | \u65e5\u6da8\u8dcc: {change_str}\n"
        f"\u76ee\u6807\u4ef7: ${target_price:.2f}"
    )
    if message:
        text += f"\n\u5907\u6ce8: {message}"

    return await send_message(text)
