from __future__ import annotations

import asyncio
import random
from collections.abc import Mapping
from typing import Any

from dcap.collection.models import AntiBotConfig, BrowserConfig, CallConfig, ProxyMode


class CollectionHttpClient:
    def __init__(self) -> None:
        self._proxy_index = 0

    async def fetch_http(
        self,
        call: CallConfig,
        anti_bot: AntiBotConfig,
        *,
        url: str,
    ) -> dict[str, Any]:
        retries = anti_bot.request_retry_count
        last_error: Exception | None = None

        for retry_idx in range(retries + 1):
            try:
                await self._apply_random_delay(anti_bot)
                request_headers = self._build_headers(call, anti_bot)
                proxy = self._pick_proxy(anti_bot)
                timeout = call.timeout_seconds
                client = self._build_client(proxy=proxy, verify_tls=call.verify_tls, timeout=timeout)
                async with client:
                    response = await client.request(
                        method=call.method,
                        url=url,
                        headers=request_headers,
                        params=call.params,
                        json=call.body if isinstance(call.body, (dict, list)) else None,
                        content=None if isinstance(call.body, (dict, list)) else call.body,
                        cookies=call.cookies,
                    )
                return self._normalize_response(response)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if retry_idx >= retries:
                    raise
                await asyncio.sleep(anti_bot.request_retry_backoff_seconds * (retry_idx + 1))

        raise RuntimeError(str(last_error) if last_error else "request failed")

    async def fetch_dynamic_html(
        self,
        call: CallConfig,
        anti_bot: AntiBotConfig,
        browser: BrowserConfig,
        *,
        url: str,
    ) -> dict[str, Any]:
        try:
            from playwright.async_api import async_playwright
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("dynamic mode requires playwright package") from exc

        await self._apply_random_delay(anti_bot)
        request_headers = self._build_headers(call, anti_bot)

        async with async_playwright() as playwright:
            browser_instance = await playwright.chromium.launch(headless=browser.headless)
            context = await browser_instance.new_context(extra_http_headers=request_headers)
            page = await context.new_page()
            await page.goto(url, wait_until=browser.wait_until, timeout=browser.wait_timeout_ms)
            if browser.wait_after_load_ms > 0:
                await asyncio.sleep(browser.wait_after_load_ms / 1000)
            content = await page.content()
            await context.close()
            await browser_instance.close()

        return {
            "url": url,
            "status_code": 200,
            "headers": {},
            "content_type": "text/html",
            "text": content,
            "json": None,
        }

    async def _apply_random_delay(self, anti_bot: AntiBotConfig) -> None:
        low = anti_bot.random_delay_min_ms
        high = anti_bot.random_delay_max_ms
        if high <= 0 and low <= 0:
            return
        if high < low:
            low, high = high, low
        delay_ms = random.randint(low, high)
        if delay_ms > 0:
            await asyncio.sleep(delay_ms / 1000)

    def _pick_proxy(self, anti_bot: AntiBotConfig) -> str | None:
        if not anti_bot.proxy_pool:
            return None
        if anti_bot.proxy_mode == ProxyMode.RANDOM:
            return random.choice(anti_bot.proxy_pool)

        proxy = anti_bot.proxy_pool[self._proxy_index % len(anti_bot.proxy_pool)]
        self._proxy_index += 1
        return proxy

    def _build_headers(self, call: CallConfig, anti_bot: AntiBotConfig) -> dict[str, str]:
        headers: dict[str, str] = {}
        headers.update(call.headers)
        headers.update(anti_bot.spoof_headers)
        if anti_bot.user_agent_pool and "User-Agent" not in headers:
            headers["User-Agent"] = random.choice(anti_bot.user_agent_pool)
        return headers

    def _build_client(self, proxy: str | None, verify_tls: bool, timeout: float):
        try:
            import httpx
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("http mode requires httpx package") from exc

        kwargs: dict[str, Any] = {
            "follow_redirects": True,
            "verify": verify_tls,
            "timeout": timeout,
        }
        if proxy:
            kwargs["proxy"] = proxy
        return httpx.AsyncClient(**kwargs)

    def _normalize_response(self, response: Any) -> dict[str, Any]:
        content_type = response.headers.get("content-type", "")
        payload_json = None
        if "json" in content_type:
            try:
                payload_json = response.json()
            except Exception:  # noqa: BLE001
                payload_json = None

        return {
            "url": str(response.url),
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "content_type": content_type,
            "text": response.text,
            "json": payload_json,
        }


def merge_anti_bot(base: AntiBotConfig, override: AntiBotConfig) -> AntiBotConfig:
    data = base.model_dump()
    overlay = override.model_dump()

    if overlay.get("proxy_pool"):
        data["proxy_pool"] = overlay["proxy_pool"]
    data["proxy_mode"] = overlay.get("proxy_mode", data["proxy_mode"])
    data["request_retry_count"] = overlay.get("request_retry_count", data["request_retry_count"])
    data["request_retry_backoff_seconds"] = overlay.get(
        "request_retry_backoff_seconds", data["request_retry_backoff_seconds"]
    )
    data["random_delay_min_ms"] = overlay.get("random_delay_min_ms", data["random_delay_min_ms"])
    data["random_delay_max_ms"] = overlay.get("random_delay_max_ms", data["random_delay_max_ms"])

    if overlay.get("user_agent_pool"):
        data["user_agent_pool"] = overlay["user_agent_pool"]

    headers = dict(data.get("spoof_headers", {}))
    headers.update(overlay.get("spoof_headers", {}))
    data["spoof_headers"] = headers

    return AntiBotConfig.model_validate(data)


def normalize_headers(raw: Mapping[str, Any] | None) -> dict[str, str]:
    if not raw:
        return {}
    return {str(k): str(v) for k, v in raw.items()}
