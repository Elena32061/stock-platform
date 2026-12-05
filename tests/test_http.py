import asyncio

from app.services.http import close_http_client, get_http_client


def test_http_client_is_reused_until_closed():
    async def run_check():
        first = get_http_client()
        second = get_http_client()

        assert first is second

        await close_http_client()
        replacement = get_http_client()

        assert replacement is not first

        await close_http_client()

    asyncio.run(run_check())
