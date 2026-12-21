import asyncio
from unittest.mock import AsyncMock, patch

from app.services import lark


def test_send_message_skips_when_webhook_unset():
    async def run_check():
        with patch.object(lark, "LARK_WEBHOOK_URL", ""):
            sent = await lark.send_message("hello")
        assert sent is False

    asyncio.run(run_check())


def test_send_price_alert_skips_when_webhook_unset():
    async def run_check():
        with patch.object(lark, "is_configured", return_value=False):
            sent = await lark.send_price_alert(
                ticker="AAPL",
                current_price=100.0,
                change_pct=1.2,
                direction="above",
                target_price=99.0,
            )
        assert sent is False

    asyncio.run(run_check())


def test_send_message_posts_when_configured():
    class _Resp:
        status_code = 200
        content = b'{"code":0}'

        def json(self):
            return {"code": 0}

    async def run_check():
        client = AsyncMock()
        client.post = AsyncMock(return_value=_Resp())
        with patch.object(lark, "LARK_WEBHOOK_URL", "https://open.feishu.cn/open-apis/bot/v2/hook/test"), \
             patch.object(lark, "LARK_WEBHOOK_SECRET", ""), \
             patch("app.services.lark.get_http_client", return_value=client):
            sent = await lark.send_message("hello")
        assert sent is True
        client.post.assert_awaited()

    asyncio.run(run_check())
