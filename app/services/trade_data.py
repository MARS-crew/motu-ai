import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.services.upstream import decode_api_response


def get_trade_api_base_url() -> str:
    return os.getenv("TRADE_API_BASE_URL", "https://nginx-production-3e28.up.railway.app").rstrip("/")


async def get_filled_orders(token: str, from_date: str | None, to_date: str | None) -> tuple[list[dict[str, Any]], str]:
    base_url = get_trade_api_base_url()
    # MOTU date filters use Korea Standard Time (UTC+09:00). A fixed offset
    # avoids the Windows zoneinfo database dependency for this KST-only API.
    today = datetime.now(timezone(timedelta(hours=9))).date()
    start = date.fromisoformat(from_date) if from_date else today.replace(day=1)
    end = date.fromisoformat(to_date) if to_date else today
    if start > end:
        raise ValueError("조회 시작일은 종료일보다 늦을 수 없습니다.")

    headers = {"Authorization": f"Bearer {token}"}
    items: list[dict[str, Any]] = []
    total_count = 0
    async with httpx.AsyncClient(timeout=20.0) as client:
        for page in range(1, 11):
            response = await client.get(
                f"{base_url}/api/trade-histories/filled-orders",
                headers=headers,
                params={"from": start.isoformat(), "to": end.isoformat(), "page": page, "size": 50, "sort": "LATEST"},
            )
            payload = decode_api_response(response)
            page_items = payload.get("items", []) if isinstance(payload, dict) else []
            if not isinstance(page_items, list):
                raise RuntimeError("체결 내역 API의 items 응답 형식이 올바르지 않습니다.")
            items.extend(item for item in page_items if isinstance(item, dict))
            total_count = int(payload.get("totalCount", len(items)))
            if len(items) >= total_count or not page_items:
                break

    period = f"{start.isoformat()} ~ {end.isoformat()}"
    return items, period
